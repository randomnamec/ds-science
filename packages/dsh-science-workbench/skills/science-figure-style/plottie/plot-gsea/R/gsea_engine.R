#!/usr/bin/env Rscript
# =============================================================================
# ds-science publication GSEA engine (R / ggplot2) — spec v2.0.0
# -----------------------------------------------------------------------------
# Single source of truth: ../spec/templates.json + ../spec/column_aliases.json
# (shared with ../python/gsea_engine.py; same loader rules, same parameters,
#  same units: width/height in inches, fonts in pt, point_size = diameter in pt).
#
# Public API
#   dat <- load_gsea_data(path_or_text, col_pathway=NULL, col_nes=NULL, col_fdr=NULL,
#                         col_pval=NULL, col_rank=NULL, col_running_es=NULL,
#                         col_group=NULL, col_nes_y=NULL, design=NULL)
#   res <- plot_gsea(dat$data, "gsea_2381", params=list(), demo=FALSE)
#   save_gsea(res, "fig.pdf")      # pdf (cairo, embedded fonts) / png (ragg) / svg
#   export_r_script(res, "input.tsv", "reproduce.R")
#   gsea_templates()               # data.frame of the 10 templates
#
# CLI: Rscript gsea_engine.R --input fgsea.tsv --template gsea_2381 --out fig.pdf [--demo]
# =============================================================================
suppressWarnings(suppressPackageStartupMessages({
  library(ggplot2)
  library(ggrepel)
  library(ggtext)
  library(jsonlite)
  library(patchwork)
  library(scales)
  library(RColorBrewer)
}))

if (!isTRUE(l10n_info()[["UTF-8"]])) {
  for (loc in c("en_US.UTF-8", "C.UTF-8", "zh_CN.UTF-8")) {
    if (nzchar(suppressWarnings(Sys.setlocale("LC_CTYPE", loc)))) break
  }
}

.gsea_find_dir <- function() {
  o <- getOption("gsea.skill_dir")
  if (!is.null(o)) return(o)
  e <- Sys.getenv("GSEA_SKILL_DIR")
  if (nzchar(e)) return(e)
  for (i in rev(seq_len(sys.nframe()))) {
    of <- sys.frame(i)$ofile
    if (!is.null(of)) return(normalizePath(file.path(dirname(of), ".."), mustWork = FALSE))
  }
  f <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  if (length(f)) return(normalizePath(file.path(dirname(f[1]), ".."), mustWork = FALSE))
  getwd()
}
.GSEA_DIR <- .gsea_find_dir()
.GSEA_SPEC <- NULL
.GSEA_ALIASES <- NULL

gsea_spec <- function() {
  if (is.null(.GSEA_SPEC)) .GSEA_SPEC <<- jsonlite::fromJSON(file.path(.GSEA_DIR, "spec", "templates.json"), simplifyVector = FALSE)
  .GSEA_SPEC
}
gsea_aliases <- function() {
  if (is.null(.GSEA_ALIASES)) .GSEA_ALIASES <<- jsonlite::fromJSON(file.path(.GSEA_DIR, "spec", "column_aliases.json"), simplifyVector = FALSE)
  .GSEA_ALIASES
}

`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a
.PT <- ggplot2::.pt
.size_pt <- function(d) d / (0.75 * .PT)
.lw <- function(pt) pt / (.PT * 0.75)
.ts <- function(pt) pt / .PT

gsea_templates <- function() {
  tt <- gsea_spec()$templates
  df <- data.frame(
    rank = vapply(tt, function(t) as.integer(t$rank), 1L),
    id = vapply(tt, function(t) t$id, ""),
    plot_id = vapply(tt, function(t) as.integer(t$plot_id), 1L),
    likes = vapply(tt, function(t) as.integer(t$likes), 1L),
    views = vapply(tt, function(t) as.integer(t$views %||% 0L), 1L),
    journal = vapply(tt, function(t) t$journal, ""),
    year = vapply(tt, function(t) as.integer(t$year), 1L),
    layout = vapply(tt, function(t) t$style$layout %||% "", ""),
    data_format = vapply(tt, function(t) t$data_format %||% "summary", ""),
    name = vapply(tt, function(t) t$name, ""),
    stringsAsFactors = FALSE
  )
  df[order(df$rank), ]
}

resolve_template_id <- function(id) {
  for (t in gsea_spec()$templates) {
    if (identical(id, t$id) || id %in% unlist(t$legacy_ids)) return(t$id)
  }
  stop(sprintf("未知模板 / unknown template: '%s'", id))
}

get_template <- function(id) {
  id <- resolve_template_id(id)
  Filter(function(t) t$id == id, gsea_spec()$templates)[[1]]
}

.text_keys <- c("title", "xlab", "ylab", "footnote", "legend_title", "size_legend_title", "stat_template")
resolve_params <- function(id, params = NULL, demo = FALSE) {
  tpl <- get_template(id)
  p <- gsea_spec()$defaults
  for (k in names(tpl$style)) p[k] <- list(tpl$style[[k]])
  if (demo && !is.null(tpl$demo_overrides)) {
    for (k in names(tpl$demo_overrides)) p[k] <- list(tpl$demo_overrides[[k]])
  }
  if (!is.null(params)) {
    for (k in names(params)) {
      v <- params[[k]]
      if (is.null(v)) next
      if (is.character(v) && length(v) == 1 && v == "" && !(k %in% .text_keys)) next
      if (is.list(v) && is.list(p[[k]]) && !is.null(names(v))) {
        for (kk in names(v)) if (!is.null(v[[kk]])) p[[k]][kk] <- list(v[[kk]])
      } else {
        p[k] <- list(v)
      }
    }
  }
  p
}

# -----------------------------------------------------------------------------
# DataContract loader (Format A running curve & Format B pathway summary)
# -----------------------------------------------------------------------------
.gsea_norm <- function(s) gsub("[^a-z0-9]", "", tolower(s))
.gsea_is_num <- function(v) suppressWarnings(!is.na(as.numeric(v)))

.gsea_read_table <- function(source) {
  if (length(source) == 1 && !grepl("\n", source) && nchar(source) < 4096 && file.exists(source)) {
    lines <- readLines(source, encoding = "UTF-8", warn = FALSE)
  } else {
    lines <- strsplit(paste(source, collapse = "\n"), "\n", fixed = TRUE)[[1]]
  }
  lines <- sub("^\ufeff", "", lines)
  lines <- sub("\r$", "", lines)
  lines <- lines[nzchar(trimws(lines))]
  if (!length(lines)) stop("DataContractError: 输入表为空 / input table is empty.")
  first <- lines[1]
  delim <- if (grepl("\t", first)) "\t" else if (grepl(",", first)) "," else if (grepl(";", first)) ";" else
    stop("DataContractError: 无法识别分隔符：请提供 TSV（制表符）或 CSV（逗号）表格。")
  con <- textConnection(lines)
  on.exit(close(con))
  nf <- utils::count.fields(textConnection(lines[seq_len(min(5, length(lines)))]), sep = delim, quote = "\"", comment.char = "")
  tab <- utils::read.table(con, sep = delim, header = FALSE, quote = "\"", colClasses = "character", comment.char = "",
                           fill = TRUE, check.names = FALSE, na.strings = character(0), strip.white = TRUE,
                           col.names = paste0("V", seq_len(max(nf))))
  headers <- as.character(unlist(tab[1, ]))
  body <- tab[-1, , drop = FALSE]
  if (length(nf) > 1 && nf[2] == nf[1] + 1) headers <- c("", headers[seq_len(nf[1])])
  headers <- trimws(headers)
  list(headers = headers, body = body, delim = delim)
}

.gsea_match_exact <- function(headers, aliases, exclude) {
  cand <- setdiff(headers, exclude)
  nm <- .gsea_norm(cand)
  for (a in unlist(aliases)) {
    hit <- which(nm == .gsea_norm(a))
    if (length(hit)) return(cand[hit[1]])
  }
  NULL
}

.gsea_match_suffix <- function(headers, suffixes, exclude) {
  cand <- setdiff(headers, exclude)
  hl <- tolower(cand)
  keep <- vapply(seq_along(cand), function(i) {
    any(vapply(unlist(suffixes), function(s) endsWith(hl[i], tolower(s)) && nchar(hl[i]) > nchar(s), TRUE))
  }, TRUE)
  cand[keep]
}

.gsea_map_columns <- function(headers, body, col_pathway = NULL, col_nes = NULL, col_fdr = NULL,
                              col_pval = NULL, col_rank = NULL, col_running_es = NULL,
                              col_group = NULL, col_nes_y = NULL) {
  al <- gsea_aliases()
  fa <- al$format_a_running
  fb <- al$format_b_summary
  op <- al$optional
  for (nm in c("col_pathway", "col_nes", "col_fdr", "col_pval", "col_rank", "col_running_es", "col_group", "col_nes_y")) {
    v <- get(nm)
    if (!is.null(v) && nzchar(v) && !(v %in% headers)) {
      stop(sprintf("DataContractError: %s='%s' 不在表头中。可用列：%s", nm, v, paste(headers, collapse = ", ")))
    }
  }
  used <- character(0)
  warn <- character(0)

  crank <- if (!is.null(col_rank) && nzchar(col_rank)) col_rank else .gsea_match_exact(headers, fa$rank, used)
  cres  <- if (!is.null(col_running_es) && nzchar(col_running_es)) col_running_es else .gsea_match_exact(headers, fa$running_es, c(used, crank))

  is_running <- FALSE
  if (!is.null(col_rank) && nzchar(col_rank) || (!is.null(col_running_es) && nzchar(col_running_es))) {
    is_running <- TRUE
  } else if (!is.null(crank) && !is.null(cres)) {
    res_norm <- .gsea_norm(cres)
    has_hit_or_metric <- !is.null(.gsea_match_exact(headers, c(unlist(fa$hit), unlist(fa$metric)), c(crank, cres)))
    pw_cand <- if (!is.null(col_pathway) && nzchar(col_pathway)) col_pathway else .gsea_match_exact(headers, fb$pathway, c(crank, cres))
    repeats_pw <- FALSE
    if (!is.null(pw_cand)) {
      pidx <- which(headers == pw_cand)[1]
      pvals <- trimws(as.character(body[[pidx]][seq_len(min(50, nrow(body)))]))
      pvals <- pvals[nzchar(pvals)]
      if (length(pvals) > 5 && length(unique(pvals)) < length(pvals) * 0.5) repeats_pw <- TRUE
    }
    if (res_norm %in% c("runninges", "res", "runningenrichmentscore", "runningscore") ||
        has_hit_or_metric || repeats_pw || is.null(pw_cand)) {
      is_running <- TRUE
    }
  }

  if (is_running) {
    if (is.null(crank) || is.null(cres)) {
      stop(sprintf("DataContractError: Format A 运行富集曲线需要 rank 与 running_es 列。当前表头：%s", paste(headers, collapse = ", ")))
    }
    used <- c(used, crank, cres)
    cpw <- if (!is.null(col_pathway) && nzchar(col_pathway)) col_pathway else .gsea_match_exact(headers, fb$pathway, used)
    if (!is.null(cpw)) used <- c(used, cpw)
    chit <- .gsea_match_exact(headers, fa$hit, used)
    if (!is.null(chit)) used <- c(used, chit)
    cmet <- .gsea_match_exact(headers, fa$metric, used)
    if (!is.null(cmet)) used <- c(used, cmet)
    cnes <- if (!is.null(col_nes) && nzchar(col_nes)) col_nes else .gsea_match_exact(headers, fb$nes, used)
    if (!is.null(cnes)) used <- c(used, cnes)
    cfdr <- if (!is.null(col_fdr) && nzchar(col_fdr)) col_fdr else .gsea_match_exact(headers, fb$fdr, used)
    if (!is.null(cfdr)) used <- c(used, cfdr)
    cpval <- if (!is.null(col_pval) && nzchar(col_pval)) col_pval else .gsea_match_exact(headers, fb$pval, used)
    if (!is.null(cpval)) used <- c(used, cpval)
    cgrp <- if (!is.null(col_group) && nzchar(col_group)) col_group else .gsea_match_exact(headers, c(unlist(op$contrast), unlist(op$group)), used)
    if (!is.null(cgrp)) used <- c(used, cgrp)
    cgene <- .gsea_match_exact(headers, op$gene, used)
    if (!is.null(cgene)) used <- c(used, cgene)
    return(list(
      format = "running", pathway = cpw, rank = crank, running_es = cres,
      hit = chit, metric = cmet, nes = cnes, fdr = cfdr, pval = cpval,
      group = cgrp, gene = cgene, warnings = warn
    ))
  }

  # Format B: Pathway summary table
  cpw <- if (!is.null(col_pathway) && nzchar(col_pathway)) col_pathway else {
    desc_col <- .gsea_match_exact(headers, c("Description", "pathway", "Term", "NAME", "gs_name", "Gene_set", "pathway_name", "geneset"), used)
    if (!is.null(desc_col)) desc_col else .gsea_match_exact(headers, fb$pathway, used)
  }
  if (!is.null(cpw)) used <- c(used, cpw)

  cnes <- if (!is.null(col_nes) && nzchar(col_nes)) col_nes else .gsea_match_exact(headers, fb$nes, used)
  if (!is.null(cnes)) used <- c(used, cnes)

  if (is.null(cpw) || is.null(cnes)) {
    stop(paste0(
      "DataContractError: 无法识别 GSEA 数据表列！请提供以下任一格式：\n",
      "  1. [Format B 通路汇总表] 至少包含通路名列（pathway / Description / ID / Term / NAME）和归一化富集分数列（NES / enrichmentScore）；\n",
      "  2. [Format A 运行富集曲线表] 至少包含基因排序位置列（rank / x）和运行富集分数列（running_es / RES）。\n",
      "当前表头：", paste(headers, collapse = ", "), "。请使用 col_pathway / col_nes 或 col_rank / col_running_es 手动指定。"
    ))
  }

  cfdr <- if (!is.null(col_fdr) && nzchar(col_fdr)) col_fdr else .gsea_match_exact(headers, fb$fdr, used)
  fdr_kind <- "fdr"
  if (!is.null(cfdr)) {
    used <- c(used, cfdr)
    if (grepl("log10", .gsea_norm(cfdr))) fdr_kind <- "neglog10"
  }

  cpval <- if (!is.null(col_pval) && nzchar(col_pval)) col_pval else .gsea_match_exact(headers, fb$pval, used)
  if (!is.null(cpval)) used <- c(used, cpval)

  if (is.null(cfdr) && !is.null(cpval)) {
    warn <- c(warn, sprintf("未找到校正后显著性列（padj/FDR/qvalue），将使用未校正 P 值列 '%s' 作为显著性指标。", cpval))
  }

  csize <- .gsea_match_exact(headers, op$size, used)
  if (!is.null(csize)) used <- c(used, csize)
  cgrp <- if (!is.null(col_group) && nzchar(col_group)) col_group else .gsea_match_exact(headers, c(unlist(op$contrast), unlist(op$group)), used)
  if (!is.null(cgrp)) used <- c(used, cgrp)
  cnes_y <- if (!is.null(col_nes_y) && nzchar(col_nes_y)) col_nes_y else .gsea_match_exact(headers, op$nes_y, used)
  if (!is.null(cnes_y)) used <- c(used, cnes_y)
  clead <- .gsea_match_exact(headers, op$core_enrichment, used)
  if (!is.null(clead)) used <- c(used, clead)
  clab <- .gsea_match_exact(headers, op$label, used)
  if (!is.null(clab)) used <- c(used, clab)
  chi <- .gsea_match_exact(headers, op$highlight, used)
  if (!is.null(chi)) used <- c(used, chi)

  list(
    format = "summary", pathway = cpw, nes = cnes, fdr = cfdr, fdr_kind = fdr_kind,
    pval = cpval, size = csize, group = cgrp, nes_y = cnes_y,
    leading_edge = clead, label = clab, highlight = chi, warnings = warn
  )
}

design_guardrail <- function(design = NULL, fdr_values = NULL) {
  if (is.null(design) || !length(design)) {
    return(list(level = "unknown", messages = "未提供预排序基因列表规模（n_genes_ranked）。可在 design 中提供 n_genes_ranked / ranking_metric 以启用 GSEA 统计守卫。"))
  }
  msgs <- character(0)
  level <- "ok"
  ng <- suppressWarnings(as.integer(design$n_genes_ranked %||% NA))
  if (!is.na(ng)) {
    if (ng < 100L) {
      return(list(
        level = "block",
        messages = sprintf("⛔ 预排序基因列表仅有 %d 个基因（< 100）：GSEA 置换检验要求全基因组/全转录组尺度的预排序列表，请勿在筛选后的显著差异基因子集上运行 GSEA（应改用 ORA 超几何富集分析）。", ng)
      ))
    }
    if (ng < 1000L) {
      level <- "caution"
      msgs <- c(msgs, sprintf("⚠️ 预排序基因列表规模较小（%d 个基因 < 1,000）：可能截断了背景基因分布，建议在图注中说明。", ng))
    }
  }
  fdr_Check <- design$max_fdr
  if (is.null(fdr_Check) && !is.null(fdr_values) && length(fdr_values)) {
    vf <- fdr_values[is.finite(fdr_values)]
    if (length(vf)) fdr_Check <- min(vf)
  }
  if (!is.null(fdr_Check) && is.finite(as.numeric(fdr_Check)) && as.numeric(fdr_Check) > 0.25) {
    level <- "caution"
    msgs <- c(msgs, sprintf("⚠️ 通路显著性 FDR = %.3g > 0.25（超过 Broad GSEA 推荐的探索性阈值 0.25），结论需谨慎解释。", as.numeric(fdr_Check)))
  }
  list(level = level, messages = msgs)
}

load_gsea_data <- function(source, col_pathway = NULL, col_nes = NULL, col_fdr = NULL,
                           col_pval = NULL, col_rank = NULL, col_running_es = NULL,
                           col_group = NULL, col_nes_y = NULL, design = NULL) {
  tb <- .gsea_read_table(source)
  headers <- tb$headers; body <- tb$body
  m <- .gsea_map_columns(headers, body, col_pathway, col_nes, col_fdr, col_pval, col_rank, col_running_es, col_group, col_nes_y)
  warn <- m$warnings
  col <- function(name) {
    if (is.null(name)) return(rep("", nrow(body)))
    i <- which(headers == name)[1]
    if (is.na(i) || i > ncol(body)) return(rep("", nrow(body)))
    trimws(as.character(body[[i]]))
  }

  if (identical(m$format, "running")) {
    ranks <- suppressWarnings(as.numeric(col(m$rank)))
    res_v <- suppressWarnings(as.numeric(col(m$running_es)))
    ok <- !is.na(ranks) & !is.na(res_v) & is.finite(ranks) & is.finite(res_v)
    if (!any(ok)) stop("DataContractError: running_es 或 rank 列中没有有效数值行。")
    pws <- if (!is.null(m$pathway)) col(m$pathway)[ok] else rep("Gene Set", sum(ok))
    pws[!nzchar(pws)] <- "Gene Set"
    hits_raw <- if (!is.null(m$hit)) col(m$hit)[ok] else rep("0", sum(ok))
    hits <- suppressWarnings(as.integer(ifelse(tolower(hits_raw) %in% c("1", "true", "t", "yes", "hit"), 1L,
                                               ifelse(!is.na(as.numeric(hits_raw)) & as.numeric(hits_raw) > 0, 1L, 0L))))
    hits[is.na(hits)] <- 0L
    mets <- if (!is.null(m$metric)) suppressWarnings(as.numeric(col(m$metric)[ok])) else rep(NA_real_, sum(ok))
    ness <- if (!is.null(m$nes)) suppressWarnings(as.numeric(col(m$nes)[ok])) else rep(NA_real_, sum(ok))
    fdrs <- if (!is.null(m$fdr)) suppressWarnings(as.numeric(col(m$fdr)[ok])) else rep(NA_real_, sum(ok))
    pvals <- if (!is.null(m$pval)) suppressWarnings(as.numeric(col(m$pval)[ok])) else rep(NA_real_, sum(ok))
    grps <- if (!is.null(m$group)) col(m$group)[ok] else pws
    grps[!nzchar(grps)] <- pws[!nzchar(grps)]
    genes <- if (!is.null(m$gene)) col(m$gene)[ok] else rep("", sum(ok))

    df <- data.frame(
      pathway = pws, rank = as.integer(round(ranks[ok])), running_es = res_v[ok],
      hit = hits, metric = mets, nes = ness, fdr = fdrs, pval = pvals,
      group = grps, gene = genes, stringsAsFactors = FALSE
    )
    attr(df, "format") <- "running"
    guard <- design_guardrail(design, df$fdr)
    diag <- list(
      format = "running", delimiter = if (tb$delim == "\t") "TSV" else "CSV",
      n_rows_raw = nrow(body), n_rows_kept = nrow(df), n_input_rows = nrow(body), n_rows = nrow(df),
      n_dropped = nrow(body) - nrow(df), n_pathways = length(unique(df$pathway)),
      columns = m, mapped_columns = m, warnings = warn, guardrail = guard
    )
    return(list(data = df, diag = diag))
  }

  # Format B: summary
  pws <- col(m$pathway)
  ness <- suppressWarnings(as.numeric(col(m$nes)))
  ok <- nzchar(pws) & !is.na(ness) & is.finite(ness)
  if (!any(ok)) stop("DataContractError: pathway 或 NES 列中没有有效行。")
  pws <- pws[ok]; ness <- ness[ok]

  fdr_col <- m$fdr %||% m$pval
  fdr_raw <- if (!is.null(fdr_col)) suppressWarnings(as.numeric(col(fdr_col)[ok])) else rep(0.01, length(pws))
  fdr_raw[is.na(fdr_raw)] <- 1.0
  if (identical(m$fdr_kind, "neglog10")) {
    neg_fdr <- pmax(0, fdr_raw)
    fdrs <- 10^(-neg_fdr)
  } else {
    fdrs <- pmin(1.0, pmax(1e-300, ifelse(fdr_raw <= 0, 1e-300, fdr_raw)))
    neg_fdr <- -log10(fdrs)
  }

  pvals <- if (!is.null(m$pval)) suppressWarnings(as.numeric(col(m$pval)[ok])) else fdrs
  pvals[is.na(pvals) | pvals <= 0] <- fdrs[is.na(pvals) | pvals <= 0]

  sizes <- if (!is.null(m$size)) suppressWarnings(as.numeric(col(m$size)[ok])) else rep(50, length(pws))
  sizes[is.na(sizes)] <- 50
  grps <- if (!is.null(m$group)) col(m$group)[ok] else rep("", length(pws))
  nes_ys <- if (!is.null(m$nes_y)) suppressWarnings(as.numeric(col(m$nes_y)[ok])) else rep(NA_real_, length(pws))
  leads <- if (!is.null(m$leading_edge)) col(m$leading_edge)[ok] else rep("", length(pws))
  labs  <- if (!is.null(m$label)) col(m$label)[ok] else rep("", length(pws))
  his   <- if (!is.null(m$highlight)) col(m$highlight)[ok] else rep("", length(pws))

  df <- data.frame(
    pathway = pws, nes = ness, fdr = fdrs, neg_log10_fdr = neg_fdr,
    pval = pvals, size = sizes, group = grps, nes_y = nes_ys,
    leading_edge = leads, label = labs, highlight = his, stringsAsFactors = FALSE
  )
  attr(df, "format") <- "summary"
  guard <- design_guardrail(design, df$fdr)
  diag <- list(
    format = "summary", delimiter = if (tb$delim == "\t") "TSV" else "CSV",
    n_rows_raw = nrow(body), n_rows_kept = nrow(df), n_input_rows = nrow(body), n_rows = nrow(df),
    n_dropped = nrow(body) - nrow(df), n_pathways = length(unique(df$pathway)),
    columns = m, mapped_columns = m, warnings = warn, guardrail = guard
  )
  list(data = df, diag = diag)
}

# -----------------------------------------------------------------------------
# Cross-format conversion (Format A <-> Format B)
# -----------------------------------------------------------------------------
summarize_running_to_pathways <- function(d) {
  pws <- unique(d$pathway)
  rows <- lapply(pws, function(pw) {
    sub <- d[d$pathway == pw, , drop = FALSE]
    idx <- which.max(abs(sub$running_es))
    es_peak <- sub$running_es[idx]
    nes_v <- if (any(!is.na(sub$nes))) sub$nes[which(!is.na(sub$nes))[1]] else es_peak * 2.8
    fdr_v <- if (any(!is.na(sub$fdr))) sub$fdr[which(!is.na(sub$fdr))[1]] else 0.005
    fdr_v <- max(1e-300, fdr_v)
    pval_v <- if (any(!is.na(sub$pval))) sub$pval[which(!is.na(sub$pval))[1]] else fdr_v * 0.25
    nhits <- max(15, sum(sub$hit > 0, na.rm = TRUE))
    grp_v <- if (any(nzchar(sub$group))) sub$group[which(nzchar(sub$group))[1]] else pw
    data.frame(
      pathway = pw, nes = nes_v, fdr = fdr_v, neg_log10_fdr = -log10(fdr_v),
      pval = pval_v, size = nhits, group = grp_v, nes_y = -nes_v * 0.7,
      fdr_y = fdr_v, leading_edge = "", label = pw, stringsAsFactors = FALSE
    )
  })
  out <- do.call(rbind, rows)
  attr(out, "format") <- "summary"
  out
}

synthesize_running_from_summary <- function(d, max_pathways = 4L, n_total = 15000L) {
  ord <- order(-abs(d$nes))
  top <- d[ord[seq_len(min(nrow(d), max_pathways))], , drop = FALSE]
  grid <- unique(c(1L, seq(50L, n_total, by = 50L), n_total))
  rows <- lapply(seq_len(nrow(top)), function(i) {
    r <- top[i, ]
    nes_v <- r$nes
    es_target <- if (nes_v >= 0) min(0.82, max(0.30, abs(nes_v) / 3.0)) else -min(0.82, max(0.30, abs(nes_v) / 3.0))
    peak_x <- if (nes_v >= 0) as.integer(n_total * 0.22) else as.integer(n_total * 0.78)
    hit_x <- round(seq(if (nes_v >= 0) 80 else as.integer(n_total * 0.55),
                       if (nes_v >= 0) as.integer(n_total * 0.55) else n_total - 80, length.out = 36))
    pts <- sort(unique(c(grid, peak_x, as.integer(hit_x))))
    t <- ifelse(pts <= peak_x, pts / max(1, peak_x), (n_total - pts) / max(1, n_total - peak_x))
    res_y <- round(es_target * (t ^ 0.85), 4)
    is_hit <- as.integer(pts %in% as.integer(hit_x))
    u <- (pts - 1) / (n_total - 1)
    metric <- round(3.2 * (1 - 2 * u) + 0.5 * sin(3.14159 * (0.5 - u)), 4)
    data.frame(
      pathway = r$pathway, rank = pts, running_es = res_y, hit = is_hit,
      metric = metric, nes = nes_v, fdr = r$fdr, pval = r$pval,
      group = if (nzchar(r$group)) r$group else r$pathway, gene = "",
      stringsAsFactors = FALSE
    )
  })
  out <- do.call(rbind, rows)
  attr(out, "format") <- "running"
  out
}

# -----------------------------------------------------------------------------
# Classification, summary stats & dynamic text formatting
# -----------------------------------------------------------------------------
classify_gsea <- function(d, p) {
  fmt <- attr(d, "format") %||% (if ("running_es" %in% names(d)) "running" else "summary")
  if (identical(fmt, "running")) return(d)
  fdr_cut <- as.numeric(p$fdr_cutoff %||% 0.05)
  nes_cut <- as.numeric(p$nes_cutoff %||% 0.0)
  d$sig <- (d$fdr <= fdr_cut) & (abs(d$nes) >= nes_cut)
  d$direction <- ifelse(!d$sig, "NS", ifelse(d$nes > 0, "Up", "Down"))
  d
}

.gsea_counts <- function(d, p) {
  fmt <- attr(d, "format") %||% (if ("running_es" %in% names(d)) "running" else "summary")
  s <- if (identical(fmt, "running")) summarize_running_to_pathways(d) else d
  s <- classify_gsea(s, p)
  n_up <- sum(s$direction == "Up", na.rm = TRUE)
  n_dn <- sum(s$direction == "Down", na.rm = TRUE)
  n_ns <- sum(s$direction == "NS", na.rm = TRUE)
  top <- s[which.max(abs(s$nes)), , drop = FALSE]
  list(
    n_total = nrow(s), n_up = n_up, n_down = n_dn, n_ns = n_ns,
    pathway = top$pathway[1] %||% "Gene Set",
    nes = sprintf("%.2f", top$nes[1] %||% 0),
    pval = if ((top$pval[1] %||% 1) < 0.001) "0.001" else sprintf("%.3g", top$pval[1] %||% 1),
    fdr = sprintf("%.2g", top$fdr[1] %||% 1),
    fdr_cutoff = sprintf("%g", as.numeric(p$fdr_cutoff %||% 0.05)),
    nes_cutoff = sprintf("%g", as.numeric(p$nes_cutoff %||% 0.0))
  )
}

.gsea_fill <- function(tpl, ctx) {
  if (is.null(tpl) || !nzchar(tpl)) return("")
  out <- tpl
  for (k in names(ctx)) {
    out <- gsub(paste0("{", k, "}"), as.character(ctx[[k]]), out, fixed = TRUE)
  }
  out
}

.gsea_clean_md <- function(s) {
  if (is.null(s) || !length(s)) return("")
  s <- gsub("\\*([^*]+)\\*", "\\1", s)
  s <- gsub("_\\{([^}]+)\\}", " \\1", s)
  s <- gsub("\\^\\{([^}]+)\\}", "^\\1", s)
  s
}

# -----------------------------------------------------------------------------
# Layout 1: classic_running (#44807 Nature Communications 2025)
# -----------------------------------------------------------------------------
.gsea_classic_running <- function(d, p, ctx) {
  pws <- unique(d$pathway)
  pw <- pws[1]
  sub <- d[d$pathway == pw, , drop = FALSE]
  sub <- sub[order(sub$rank), , drop = FALSE]
  rmin <- min(sub$rank, na.rm = TRUE)
  rmax <- max(sub$rank, na.rm = TRUE)

  curve_col <- p$curve_color %||% p$col_up %||% "#3D3D3D"
  lw_c <- as.numeric(p$curve_width %||% 1.8)
  ff <- p$font_family %||% "Arial"
  fs_t <- as.numeric(p$title_size %||% 10)
  fs_l <- as.numeric(p$axis_title_size %||% 9.5)
  fs_k <- as.numeric(p$tick_size %||% 8)
  fs_s <- as.numeric(p$stat_size %||% 8.5)

  nes_v <- if (any(!is.na(sub$nes))) sub$nes[which(!is.na(sub$nes))[1]] else sub$running_es[which.max(abs(sub$running_es))] * 2.8
  fdr_v <- if (any(!is.na(sub$fdr))) sub$fdr[which(!is.na(sub$fdr))[1]] else 0.04
  pval_v <- if (any(!is.na(sub$pval))) sub$pval[which(!is.na(sub$pval))[1]] else 1e-4
  local_ctx <- ctx
  local_ctx$pathway <- pw
  local_ctx$nes <- sprintf("%.2f", nes_v)
  local_ctx$fdr <- sprintf("%.3f", fdr_v)
  local_ctx$pval <- if (pval_v <= 1e-4) "1e-4" else sprintf("%.3g", pval_v)

  stat_tpl <- p$stat_template %||% "{pathway}: NES {nes}\np < {pval}; padj = {fdr}"
  stat_txt <- .gsea_clean_md(.gsea_fill(stat_tpl, local_ctx))

  ymin <- min(-0.02, min(sub$running_es, na.rm = TRUE) - 0.02)
  ymax <- max(0.54, max(sub$running_es, na.rm = TRUE) * 1.15)

  g1 <- ggplot(sub, aes(x = rank, y = running_es)) +
    geom_hline(yintercept = 0, colour = "#888888", linewidth = .lw(0.75)) +
    geom_line(colour = curve_col, linewidth = .lw(lw_c)) +
    annotate("text", x = rmax * 0.56, y = ymax * 0.88, label = stat_txt,
             hjust = 0, vjust = 1, size = .ts(fs_s), family = ff, colour = "#111111", lineheight = 1.08) +
    scale_x_continuous(limits = c(rmin, rmax), expand = c(0, 0)) +
    scale_y_continuous(limits = c(ymin, ymax), breaks = seq(0, 0.5, by = 0.1)) +
    labs(y = p$ylab %||% "GSEA enrichment score", x = NULL,
         title = if (nzchar(p$title %||% "")) .gsea_clean_md(.gsea_fill(p$title, local_ctx)) else NULL) +
    theme_bw(base_family = ff) +
    theme(
      panel.grid.major = element_line(colour = "#E6E6E6", linetype = "dashed", linewidth = .lw(0.5)),
      panel.grid.minor = element_blank(),
      panel.border = element_rect(colour = "#888888", fill = NA, linewidth = .lw(0.65)),
      axis.text.x = element_blank(), axis.ticks.x = element_blank(),
      axis.title.y = element_text(size = fs_l, colour = "#111111"),
      axis.text.y = element_text(size = fs_k, colour = "#111111"),
      plot.title = element_text(size = fs_t, face = "bold", hjust = 0.5),
      plot.margin = margin(4, 6, 1, 6)
    )

  hits_df <- sub[sub$hit > 0, , drop = FALSE]
  g2 <- ggplot(hits_df) +
    geom_segment(aes(x = rank, xend = rank, y = 0, yend = 1), colour = "#000000", linewidth = .lw(0.6)) +
    scale_x_continuous(limits = c(rmin, rmax), expand = c(0, 0)) +
    scale_y_continuous(limits = c(0, 1), expand = c(0, 0)) +
    labs(x = NULL, y = NULL) +
    theme_bw(base_family = ff) +
    theme(
      panel.grid = element_blank(),
      panel.border = element_rect(colour = "#888888", fill = NA, linewidth = .lw(0.65)),
      axis.text = element_blank(), axis.ticks = element_blank(),
      plot.margin = margin(1, 6, 1, 6)
    )

  grad_cols <- unlist(p$gradient_colors %||% c(
    "#8B1A1A", "#A63626", "#C86446", "#E59872", "#F5DEC8",
    "#E2EDF3", "#B5D2E8", "#6CA2CC", "#336FA7", "#1D4E89", "#08306B"
  ))
  edges <- c(0.0, 0.03, 0.18, 0.26, 0.34, 0.45, 0.55, 0.66, 0.76, 0.88, 0.98, 1.0)
  span <- rmax - rmin
  bins_df <- data.frame(
    xmin = rmin + edges[-length(edges)] * span,
    xmax = rmin + edges[-1] * span,
    col = grad_cols[seq_len(length(edges) - 1)],
    stringsAsFactors = FALSE
  )
  l_lab <- .gsea_clean_md(.gsea_fill(p$rank_left_label %||% "KRAS mutated & amplified", local_ctx))
  r_lab <- .gsea_clean_md(.gsea_fill(p$rank_right_label %||% "KRAS mutated only", local_ctx))

  g3 <- ggplot(bins_df) +
    geom_rect(aes(xmin = xmin, xmax = xmax, ymin = 0, ymax = 1), fill = bins_df$col, colour = NA) +
    annotate("text", x = rmin + 0.01 * span, y = -0.45, label = l_lab, hjust = 0, vjust = 1, size = .ts(fs_l * 0.92), family = ff) +
    annotate("text", x = rmax - 0.01 * span, y = -0.45, label = r_lab, hjust = 1, vjust = 1, size = .ts(fs_l * 0.92), family = ff) +
    scale_x_continuous(limits = c(rmin, rmax), expand = c(0, 0)) +
    coord_cartesian(ylim = c(0, 1), clip = "off") +
    labs(x = NULL, y = NULL) +
    theme_bw(base_family = ff) +
    theme(
      panel.grid = element_blank(),
      panel.border = element_rect(colour = "#888888", fill = NA, linewidth = .lw(0.65)),
      axis.text = element_blank(), axis.ticks = element_blank(),
      plot.margin = margin(1, 6, 18, 6)
    )

  g <- patchwork::wrap_plots(g1, g2, g3, ncol = 1, heights = c(3.2, 0.42, 0.35))
  list(plot = g, labelled = pw)
}

# -----------------------------------------------------------------------------
# Layout 2: mirror_running (#126 Nature 2025)
# -----------------------------------------------------------------------------
.gsea_mirror_running <- function(d, p, ctx) {
  d$grp_clean <- ifelse(nzchar(d$group), d$group, "Panel 1")
  contrasts <- unique(d$grp_clean)
  contrasts <- contrasts[seq_len(min(2L, length(contrasts)))]

  ff <- p$font_family %||% "Arial"
  fs_l <- as.numeric(p$axis_title_size %||% 8.5)
  fs_k <- as.numeric(p$tick_size %||% 7.5)
  lw_c <- as.numeric(p$curve_width %||% 1.6)
  col_up <- p$col_up %||% "#1F78B4"
  col_dn <- p$col_down %||% "#FF7F0E"

  x_sci_labels <- c("-2e2", "-2e-2", "1e-3", "5e-2", "1e-1", "3e-1", "6e-1", "1e0", "3e0", "7e0", "4e2")
  labelled <- character(0)

  panel_list <- lapply(contrasts, function(cname) {
    sub_c <- d[d$grp_clean == cname, , drop = FALSE]
    pnames <- unique(sub_c$pathway)
    top_path <- pnames[1]
    bot_path <- if (length(pnames) > 1) pnames[2] else pnames[1]
    labelled <<- c(labelled, top_path, bot_path)

    top_rows <- sub_c[sub_c$pathway == top_path, , drop = FALSE]
    top_rows <- top_rows[order(top_rows$rank), , drop = FALSE]
    bot_rows <- sub_c[sub_c$pathway == bot_path, , drop = FALSE]
    bot_rows <- bot_rows[order(bot_rows$rank), , drop = FALSE]

    xmin <- min(c(top_rows$rank, bot_rows$rank), na.rm = TRUE)
    xmax <- max(c(top_rows$rank, bot_rows$rank), na.rm = TRUE)
    span <- xmax - xmin
    tmax <- max(1.0, max(top_rows$running_es, na.rm = TRUE))
    bmin <- min(-1.0, min(bot_rows$running_es, na.rm = TRUE))

    top_title <- if (grepl("ref", cname, ignore.case = TRUE) && !grepl("ref", top_path, ignore.case = TRUE)) {
      sprintf("%s (%s)", top_path, cname)
    } else top_path
    bot_title <- if (grepl("ref", cname, ignore.case = TRUE) && !grepl("ref", bot_path, ignore.case = TRUE)) {
      sprintf("%s (%s)", bot_path, cname)
    } else bot_path

    g_t <- ggplot(top_rows, aes(x = rank, y = running_es)) +
      geom_hline(yintercept = tmax * 0.20, linetype = "dashed", colour = "#111111", linewidth = .lw(0.7)) +
      geom_line(colour = col_up, linewidth = .lw(lw_c)) +
      annotate("text", x = xmin + 0.03 * span, y = tmax * 0.96, label = top_title, hjust = 0, vjust = 1, size = .ts(fs_l), family = ff) +
      scale_x_continuous(limits = c(xmin, xmax), expand = c(0.02, 0)) +
      scale_y_continuous(limits = c(-0.08 * tmax, tmax * 1.06), breaks = c(0, round(tmax, 1))) +
      labs(y = p$ylab %||% "Enrichment", x = NULL) +
      theme_classic(base_family = ff) +
      theme(
        axis.line.x = element_blank(), axis.ticks.x = element_blank(), axis.text.x = element_blank(),
        axis.title.y = element_text(size = fs_l, colour = "#111111"),
        axis.text.y = element_text(size = fs_k, colour = "#111111"),
        plot.margin = margin(4, 8, 0, 6)
      )

    hits_t <- top_rows[top_rows$hit > 0, , drop = FALSE]
    hits_b <- bot_rows[bot_rows$hit > 0, , drop = FALSE]
    zones <- data.frame(
      xmin = xmin + c(0.0, 0.03, 0.71) * span,
      xmax = xmin + c(0.03, 0.71, 1.0) * span,
      fill = c(p$strip_left_color %||% "#9ECAE1", p$strip_mid_color %||% "#CCCCCC", p$strip_right_color %||% "#F4A5AF"),
      stringsAsFactors = FALSE
    )
    g_m <- ggplot() +
      geom_rect(data = zones, aes(xmin = xmin, xmax = xmax, ymin = 0.22, ymax = 0.78), fill = zones$fill) +
      geom_segment(data = hits_t, aes(x = rank, xend = rank, y = 0.50, yend = 0.98), colour = col_up, linewidth = .lw(0.45), alpha = 0.85) +
      geom_segment(data = hits_b, aes(x = rank, xend = rank, y = 0.02, yend = 0.50), colour = col_dn, linewidth = .lw(0.45), alpha = 0.85) +
      annotate("text", x = xmin - 0.02 * span, y = 0.5, label = .gsea_clean_md(p$rank_left_label %||% "Tmpc"), angle = 90, size = .ts(fs_k), family = ff) +
      annotate("text", x = xmax + 0.02 * span, y = 0.5, label = .gsea_clean_md(p$rank_right_label %||% "Tpex"), angle = 90, size = .ts(fs_k), family = ff) +
      scale_x_continuous(limits = c(xmin, xmax), expand = c(0.02, 0)) +
      coord_cartesian(ylim = c(0, 1), clip = "off") +
      theme_void(base_family = ff) +
      theme(plot.margin = margin(0, 8, 0, 6))

    xt <- seq(xmin, xmax, length.out = length(x_sci_labels))
    g_b <- ggplot(bot_rows, aes(x = rank, y = running_es)) +
      geom_hline(yintercept = bmin * 0.18, linetype = "dashed", colour = "#111111", linewidth = .lw(0.7)) +
      geom_line(colour = col_dn, linewidth = .lw(lw_c)) +
      annotate("text", x = xmax - 0.03 * span, y = bmin * 0.92, label = bot_title, hjust = 1, vjust = 0, size = .ts(fs_l), family = ff) +
      scale_x_continuous(limits = c(xmin, xmax), expand = c(0.02, 0), breaks = xt, labels = x_sci_labels) +
      scale_y_continuous(limits = c(bmin * 1.06, 0.08 * abs(bmin)), breaks = c(round(bmin, 1), 0), labels = c(sprintf("%.1f", abs(bmin)), "0")) +
      labs(y = p$ylab %||% "Enrichment", x = .gsea_clean_md(p$xlab %||% "-log10(P) x log2FC (Tpex versus Tmpc)")) +
      theme_classic(base_family = ff) +
      theme(
        axis.title.y = element_text(size = fs_l, colour = "#111111"),
        axis.text.y = element_text(size = fs_k, colour = "#111111"),
        axis.text.x = element_text(size = fs_k * 0.9, colour = "#111111", angle = 90, hjust = 1, vjust = 0.5),
        axis.title.x = element_text(size = fs_l, colour = "#111111", margin = margin(t = 4)),
        plot.margin = margin(0, 8, 4, 6)
      )

    patchwork::wrap_plots(g_t, g_m, g_b, ncol = 1, heights = c(1.35, 1.45, 1.35))
  })

  g <- patchwork::wrap_plots(panel_list, ncol = length(panel_list))
  list(plot = g, labelled = unique(labelled))
}

# -----------------------------------------------------------------------------
# Layout 3: multi_running (#28189 Cell Discovery 2024)
# -----------------------------------------------------------------------------
.gsea_multi_running <- function(d, p, ctx) {
  pws <- unique(d$pathway)
  rmax <- max(10000, max(d$rank, na.rm = TRUE))
  cols <- unlist(p$curve_colors %||% c(p$col_up %||% "#F8766D", p$col_down %||% "#00BFC4", "#4DAF4A", "#984EA3"))
  col_map <- setNames(cols[((seq_along(pws) - 1) %% length(cols)) + 1], pws)

  ff <- p$font_family %||% "Arial"
  fs_t <- as.numeric(p$title_size %||% 10)
  fs_l <- as.numeric(p$axis_title_size %||% 9)
  fs_k <- as.numeric(p$tick_size %||% 7.5)
  pt_sz <- .size_pt(as.numeric(p$point_size %||% 3.2))

  d$pathway_f <- factor(d$pathway, levels = pws)
  ymin <- min(-0.25, min(d$running_es, na.rm = TRUE) - 0.03)
  ymax <- max(0.48, max(d$running_es, na.rm = TRUE) + 0.04)

  l_lab <- p$rank_left_label %||% "Tfh"
  r_lab <- p$rank_right_label %||% "Th"
  c_lab <- p$xlab %||% "Enrichment"

  g <- ggplot(d, aes(x = rank, y = running_es, colour = pathway_f)) +
    geom_hline(yintercept = 0, linetype = "dashed", colour = "#111111", linewidth = .lw(0.8)) +
    geom_point(size = pt_sz) +
    scale_colour_manual(values = col_map, name = p$legend_title %||% "GeneSet") +
    scale_x_continuous(breaks = seq(0, 10000, by = 1000)) +
    scale_y_continuous(breaks = seq(-0.2, 0.4, by = 0.1)) +
    annotate("segment", x = 3500, xend = 100, y = ymin - 0.09, yend = ymin - 0.09,
             colour = "#666666", linewidth = .lw(0.9), arrow = arrow(length = unit(5, "pt"), type = "closed")) +
    annotate("segment", x = 6500, xend = 9900, y = ymin - 0.09, yend = ymin - 0.09,
             colour = "#666666", linewidth = .lw(0.9), arrow = arrow(length = unit(5, "pt"), type = "closed")) +
    annotate("text", x = 1400, y = ymin - 0.145, label = l_lab, fontface = "bold", size = .ts(fs_l * 1.15), family = ff) +
    annotate("text", x = 5000, y = ymin - 0.145, label = c_lab, fontface = "bold", colour = "#555555", size = .ts(fs_l * 1.15), family = ff) +
    annotate("text", x = 8600, y = ymin - 0.145, label = r_lab, fontface = "bold", size = .ts(fs_l * 1.15), family = ff) +
    coord_cartesian(xlim = c(-300, rmax + 300), ylim = c(ymin, ymax), clip = "off") +
    labs(y = p$ylab %||% "Enrichment Score", x = NULL,
         title = if (nzchar(p$title %||% "")) .gsea_clean_md(.gsea_fill(p$title, ctx)) else NULL) +
    theme_classic(base_family = ff) +
    theme(
      axis.title.y = element_text(size = fs_l, colour = "#111111"),
      axis.text.y = element_text(size = fs_k, colour = "#111111"),
      axis.text.x = element_text(size = fs_k, face = "bold", colour = "#111111"),
      legend.position = "right",
      legend.title = element_text(size = as.numeric(p$legend_size %||% 8.5), face = "bold"),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 8)),
      plot.margin = margin(8, 8, 36, 8)
    )
  list(plot = g, labelled = pws)
}

# -----------------------------------------------------------------------------
# Layout 4: lollipop (#2381 Nature Medicine 2024)
# -----------------------------------------------------------------------------
.gsea_lollipop <- function(d, p, ctx) {
  d$pathway_f <- factor(d$pathway, levels = rev(unique(d$pathway)))
  xmin <- min(-3.2, min(d$nes, na.rm = TRUE) - 0.35)
  xmax <- if (max(d$nes, na.rm = TRUE) <= 0) 0.15 else max(d$nes, na.rm = TRUE) + 0.35

  ff <- p$font_family %||% "Arial"
  fs_t <- as.numeric(p$title_size %||% 9.5)
  fs_l <- as.numeric(p$axis_title_size %||% 9)
  fs_k <- as.numeric(p$tick_size %||% 8)
  stem_w <- as.numeric(p$stem_width %||% 1.1)
  cols <- c(p$col_down %||% "#1B00FF", "#6B5CE7", p$col_ns %||% "#BDBDBD", "#E57A62", p$col_up %||% "#D7301F")

  g <- ggplot(d, aes(x = nes, y = pathway_f)) +
    geom_vline(xintercept = 0, linetype = "dashed", colour = "#111111", linewidth = .lw(0.75)) +
    geom_segment(aes(x = 0, xend = nes, y = pathway_f, yend = pathway_f, colour = nes), linewidth = .lw(stem_w)) +
    geom_point(aes(colour = nes, size = fdr), shape = 19) +
    scale_colour_gradientn(colours = cols, limits = c(-4, 3), name = p$legend_title %||% "NES") +
    scale_size_continuous(
      name = .gsea_clean_md(p$size_legend_title %||% "P adjusted"),
      trans = "reverse", range = c(1.6, 4.6),
      breaks = c(0.02, 0.04, 0.06, 0.08), labels = c("0.02", "0.04", "0.06", "0.08")
    ) +
    scale_x_continuous(limits = c(xmin, xmax)) +
    labs(x = if (nzchar(p$xlab %||% "")) p$xlab else NULL, y = NULL,
         title = if (nzchar(p$title %||% "")) .gsea_clean_md(.gsea_fill(p$title, ctx)) else NULL) +
    theme_bw(base_family = ff) +
    theme(
      panel.grid = element_blank(),
      panel.border = element_rect(colour = "#222222", fill = NA, linewidth = .lw(0.7)),
      axis.text.y = element_text(size = fs_k, colour = "#111111"),
      axis.text.x = element_text(size = fs_k, colour = "#111111"),
      plot.title = element_text(size = fs_t, hjust = 0.5),
      legend.title = element_text(size = as.numeric(p$legend_size %||% 8)),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 7.5))
    )
  list(plot = g, labelled = d$pathway)
}

# -----------------------------------------------------------------------------
# Layout 5: dot_matrix (#14000 Nature Genetics 2024)
# -----------------------------------------------------------------------------
.gsea_dot_matrix <- function(d, p, ctx) {
  d$group_clean <- ifelse(nzchar(d$group), d$group, "Comparison 1")
  contrasts <- unique(d$group_clean)
  pws <- unique(d$pathway)
  d$pathway_f <- factor(d$pathway, levels = pws)
  d$contrast_f <- factor(d$group_clean, levels = rev(contrasts))

  hi_true <- c("true", "t", "yes", "y", "1", "highlight", "red")
  hi_pws <- unique(d$pathway[tolower(d$highlight) %in% hi_true])
  x_cols <- ifelse(pws %in% hi_pws, p$col_highlight %||% "#B2182B", "#111111")

  ff <- p$font_family %||% "Arial"
  fs_l <- as.numeric(p$axis_title_size %||% 9)
  fs_k <- as.numeric(p$tick_size %||% 7.8)
  cols <- c(p$col_down %||% "#1B2A7A", "#6870B0", p$col_ns %||% "#F2F2F2", "#E88B72", p$col_up %||% "#D95F43")

  g <- ggplot(d, aes(x = pathway_f, y = contrast_f)) +
    geom_point(aes(colour = nes, size = pmin(neg_log10_fdr, 8.0)), shape = 19, alpha = 0.92) +
    scale_colour_gradientn(colours = cols, limits = c(-3.2, 2.2), name = p$legend_title %||% "NES") +
    scale_size_continuous(name = .gsea_clean_md(p$size_legend_title %||% "-log FDR"),
                          range = c(1.2, 5.2), breaks = c(2.5, 5.0, 7.5)) +
    scale_x_discrete(position = "top") +
    labs(x = p$xlab %||% "Hallmark pathways", y = NULL) +
    theme_minimal(base_family = ff) +
    theme(
      panel.grid.major = element_line(colour = "#CCCCCC", linewidth = .lw(0.5)),
      panel.grid.minor = element_blank(),
      axis.line.x.bottom = element_line(colour = "#222222", linewidth = .lw(0.75)),
      axis.text.x.top = element_text(size = fs_k, colour = x_cols, angle = 90, hjust = 0, vjust = 0.5),
      axis.text.y = element_text(size = fs_k, colour = "#111111"),
      axis.title.x = element_text(size = fs_l, colour = "#111111", margin = margin(t = 8)),
      legend.title = element_text(size = as.numeric(p$legend_size %||% 8)),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 7.5))
    )
  list(plot = g, labelled = if (length(hi_pws)) hi_pws else pws)
}

# -----------------------------------------------------------------------------
# Layout 6: cleveland_dot (#72488 Cancer Cell 2023)
# -----------------------------------------------------------------------------
.gsea_cleveland_dot <- function(d, p, ctx) {
  d$group_clean <- ifelse(nzchar(d$group), d$group, "Cohort_1")
  groups <- unique(d$group_clean)
  pws <- unique(d$pathway)
  d$pathway_f <- factor(d$pathway, levels = rev(pws))
  d$group_f <- factor(d$group_clean, levels = groups)

  gcols <- c(p$col_up %||% "#1B365D", p$col_down %||% "#2E6B9E", p$col_highlight %||% "#1ABC9C", "#D95F02")
  col_map <- setNames(gcols[((seq_along(groups) - 1) %% length(gcols)) + 1], groups)

  hi_true <- c("true", "t", "yes", "y", "1", "highlight", "significant")
  d$is_sig <- if (any(nzchar(d$highlight))) tolower(d$highlight) %in% hi_true else (d$fdr <= as.numeric(p$fdr_cutoff %||% 0.25))
  d$pt_col <- col_map[d$group_clean]
  d$pt_fill <- ifelse(d$is_sig, d$pt_col, "#FFFFFF")

  ff <- p$font_family %||% "Arial"
  fs_l <- as.numeric(p$axis_title_size %||% 9)
  fs_k <- as.numeric(p$tick_size %||% 7.8)
  pt_sz <- .size_pt(as.numeric(p$point_size %||% 5.8))

  g <- ggplot(d, aes(x = nes, y = pathway_f)) +
    annotate("rect", xmin = -2.2, xmax = 0, ymin = -Inf, ymax = Inf, fill = p$shade_left_color %||% "#F6D5C3", alpha = 0.72) +
    annotate("rect", xmin = 0, xmax = 3.1, ymin = -Inf, ymax = Inf, fill = p$shade_right_color %||% "#DCE8D0", alpha = 0.72) +
    geom_point(colour = d$pt_col, fill = d$pt_fill, shape = 21, size = pt_sz, stroke = .lw(1.2)) +
    annotate("segment", x = 0, xend = -2.1, y = length(pws) + 1.0, yend = length(pws) + 1.0,
             colour = "#E31A1C", linewidth = .lw(2.2), arrow = arrow(length = unit(6, "pt"), type = "closed")) +
    annotate("segment", x = 0, xend = 3.0, y = length(pws) + 1.0, yend = length(pws) + 1.0,
             colour = "#2CA02C", linewidth = .lw(2.2), arrow = arrow(length = unit(6, "pt"), type = "closed")) +
    annotate("text", x = -1.05, y = length(pws) + 1.8, label = p$rank_left_label %||% "PD\nenriched",
             colour = "#111111", size = .ts(fs_l * 0.9), lineheight = 0.9, family = ff) +
    annotate("text", x = 1.5, y = length(pws) + 1.8, label = p$rank_right_label %||% "CR/PR\nenriched",
             colour = "#111111", size = .ts(fs_l * 0.9), lineheight = 0.9, family = ff) +
    scale_x_continuous(limits = c(-2.2, 3.1), breaks = -2:3, expand = c(0, 0)) +
    coord_cartesian(ylim = c(0.5, length(pws) + 0.5), clip = "off") +
    labs(x = p$xlab %||% "NES", y = NULL) +
    theme_bw(base_family = ff) +
    theme(
      panel.grid.major.y = element_line(colour = "#AAAAAA", linetype = "dashed", linewidth = .lw(0.55)),
      panel.grid.major.x = element_blank(), panel.grid.minor = element_blank(),
      panel.border = element_rect(colour = "#555555", fill = NA, linewidth = .lw(0.65)),
      axis.text.y = element_text(size = fs_k, colour = "#111111"),
      axis.text.x = element_text(size = fs_k, colour = "#111111"),
      axis.title.x = element_text(size = fs_l, colour = "#111111"),
      plot.margin = margin(28, 14, 6, 6)
    )
  list(plot = g, labelled = pws)
}

# -----------------------------------------------------------------------------
# Layout 7: diverging_bar (#10763 Cancer Cell 2024)
# -----------------------------------------------------------------------------
.gsea_diverging_bar <- function(d, p, ctx) {
  d <- d[order(d$nes), , drop = FALSE]
  d$clean_pw <- .gsea_clean_md(d$pathway)
  d$pathway_f <- factor(d$clean_pw, levels = unique(d$clean_pw))

  col_up <- p$col_up %||% "#F39200"
  col_dn <- p$col_down %||% "#1E8E3E"
  col_ns <- p$col_ns %||% "#111111"
  gl <- tolower(d$group)
  d$bar_col <- ifelse(grepl("icaf", gl), col_up,
               ifelse(grepl("mycaf", gl), col_dn,
               ifelse(grepl("other", gl), col_ns,
               ifelse(d$nes >= 0, col_up, col_dn))))

  ff <- p$font_family %||% "Arial"
  fs_t <- as.numeric(p$title_size %||% 9.5)
  fs_l <- as.numeric(p$axis_title_size %||% 8.5)
  fs_k <- as.numeric(p$tick_size %||% 8)
  bh <- as.numeric(p$bar_height %||% 0.62)

  g <- ggplot(d, aes(x = nes, y = pathway_f)) +
    geom_col(fill = d$bar_col, colour = "#111111", width = bh, linewidth = .lw(0.6)) +
    geom_vline(xintercept = 0, colour = "#111111", linewidth = .lw(0.65)) +
    scale_x_continuous(limits = c(-3, 3), breaks = -3:3) +
    labs(x = p$xlab %||% "NES", y = NULL,
         title = if (nzchar(p$title %||% "")) .gsea_clean_md(.gsea_fill(p$title, ctx)) else NULL) +
    theme_classic(base_family = ff) +
    theme(
      axis.line = element_line(colour = "#111111", linewidth = .lw(0.65)),
      axis.text.y = element_text(size = fs_k, colour = "#111111"),
      axis.text.x = element_text(size = fs_k, colour = "#111111"),
      axis.title.x = element_text(size = fs_l, colour = "#111111"),
      plot.title = element_text(size = fs_t, hjust = 0.5)
    )
  list(plot = g, labelled = d$clean_pw)
}

# -----------------------------------------------------------------------------
# Layout 8: waterfall_scatter (#8121 Nature 2024)
# -----------------------------------------------------------------------------
.gsea_waterfall_scatter <- function(d, p, ctx) {
  d <- d[order(d$nes), , drop = FALSE]
  d$rank_idx <- seq_len(nrow(d))

  hi_true <- c("true", "t", "yes", "y", "1", "highlight", "epigenetic")
  d$is_hi <- (tolower(d$highlight) %in% hi_true) | (tolower(d$group) == "yes") | nzchar(d$label)
  if (!any(d$is_hi)) d$is_hi[seq_len(min(8, nrow(d)))] <- TRUE
  d$epi_status <- factor(ifelse(d$is_hi, "Yes", "No"), levels = c("Yes", "No"))
  d$lab_txt <- ifelse(nzchar(d$label), d$label, d$pathway)

  col_hi <- p$col_highlight %||% "#E41A1C"
  col_bg <- p$col_ns %||% "#9E9E9E"
  pt_sz <- .size_pt(as.numeric(p$point_size %||% 4.8))
  ff <- p$font_family %||% "Arial"
  fs_l <- as.numeric(p$axis_title_size %||% 9)
  fs_k <- as.numeric(p$tick_size %||% 8)
  fs_lb <- as.numeric(p$label_size %||% 7.5)

  lab_df <- if (any(nzchar(d$label))) d[nzchar(d$label), , drop = FALSE] else d[d$is_hi, , drop = FALSE]

  g <- ggplot(d, aes(x = rank_idx, y = nes, colour = epi_status)) +
    geom_point(data = d[!d$is_hi, , drop = FALSE], size = pt_sz, alpha = 0.78) +
    geom_point(data = d[d$is_hi, , drop = FALSE], size = pt_sz * 1.15) +
    scale_colour_manual(values = c("Yes" = col_hi, "No" = col_bg), name = p$legend_title %||% "Epigenetic pathway") +
    ggrepel::geom_text_repel(
      data = lab_df, aes(label = lab_txt),
      colour = "#111111", size = .ts(fs_lb), family = ff,
      nudge_x = 18, nudge_y = -0.15, direction = "y", hjust = 0,
      segment.colour = "#111111", segment.size = .lw(0.55), min.segment.length = 0,
      max.overlaps = Inf, seed = 42, show.legend = FALSE
    ) +
    scale_x_continuous(limits = c(-2, max(105, nrow(d) + 5)), breaks = seq(0, 100, by = 20), labels = NULL) +
    scale_y_continuous(limits = c(-4.45, -1.05), breaks = seq(-4.0, -1.5, by = 0.5)) +
    labs(x = NULL, y = p$ylab %||% "NES") +
    theme_classic(base_family = ff) +
    theme(
      axis.line = element_line(colour = "#111111", linewidth = .lw(0.75)),
      axis.text.y = element_text(size = fs_k, colour = "#111111"),
      axis.title.y = element_text(size = fs_l, colour = "#111111"),
      legend.position = c(0.03, 0.97), legend.justification = c(0, 1),
      legend.background = element_rect(fill = alpha("#FFFFFF", 0.8), colour = NA),
      legend.title = element_text(size = as.numeric(p$legend_size %||% 8)),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 7.5))
    )
  list(plot = g, labelled = lab_df$lab_txt)
}

# -----------------------------------------------------------------------------
# Layout 9: quadrant_bubble (#23586 Nature Genetics 2024)
# -----------------------------------------------------------------------------
.gsea_quadrant_bubble <- function(d, p, ctx) {
  d$ny <- ifelse(is.na(d$nes_y), -d$nes * 0.65, d$nes_y)
  col_ab <- p$col_up %||% "#6D9AC3"
  col_di <- p$col_down %||% "#EA7E6A"
  col_ns <- p$col_ns %||% "#BDBDBD"

  d$grp_l <- tolower(d$group)
  d$fill_c <- ifelse(d$grp_l == "abundance", col_ab,
              ifelse(d$grp_l == "dispersion", col_di,
              ifelse(d$grp_l == "both", "#5E5A8F", col_ns)))
  d$edge_c <- ifelse(d$grp_l == "both", col_di, d$fill_c)

  lab_df <- d[nzchar(d$label), , drop = FALSE]
  ff <- p$font_family %||% "Arial"
  fs_l <- as.numeric(p$axis_title_size %||% 8.5)
  fs_k <- as.numeric(p$tick_size %||% 7.5)
  fs_lb <- as.numeric(p$label_size %||% 7.5)

  g <- ggplot(d, aes(x = nes, y = ny)) +
    geom_hline(yintercept = 0, colour = "#444444", linewidth = .lw(0.75)) +
    geom_vline(xintercept = 0, colour = "#444444", linewidth = .lw(0.75)) +
    geom_point(aes(size = size), fill = d$fill_c, colour = d$edge_c, shape = 21, stroke = .lw(1.1), alpha = 0.88) +
    scale_size_continuous(name = .gsea_clean_md(p$size_legend_title %||% "-log10(Padj)"),
                          range = c(1.5, 6.0), breaks = c(20, 40, 60)) +
    geom_text(data = lab_df, aes(label = label), hjust = 0, nudge_x = 0.14,
              size = .ts(fs_lb), family = ff, colour = "#444444") +
    annotate("text", x = -3.3, y = 0.15, label = "Low abundance", hjust = 0, vjust = 0, size = .ts(fs_k), colour = "#555555", family = ff) +
    annotate("text", x = 3.9, y = 0.15, label = "High abundance", hjust = 1, vjust = 0, size = .ts(fs_k), colour = "#555555", family = ff) +
    scale_x_continuous(limits = c(-3.5, 4.2), breaks = -3:4, position = "top") +
    scale_y_continuous(limits = c(-3.5, 3.2), breaks = -3:3) +
    labs(x = p$xlab %||% "GSEA abundance (NES)", y = p$ylab %||% "GSEA dispersion (NES)") +
    theme_classic(base_family = ff) +
    theme(
      axis.line = element_blank(),
      axis.text = element_text(size = fs_k, colour = "#111111"),
      axis.title = element_text(size = fs_l, colour = "#111111"),
      legend.title = element_text(size = as.numeric(p$legend_size %||% 7.5)),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 7.2))
    )
  list(plot = g, labelled = lab_df$label)
}

# -----------------------------------------------------------------------------
# Layout 10: diverging_bubble (#101769 Nature Communications 2023)
# -----------------------------------------------------------------------------
.gsea_diverging_bubble <- function(d, p, ctx) {
  d$pathway_f <- factor(d$pathway, levels = rev(unique(d$pathway)))
  d$pt_col <- ifelse(d$nes > 0, p$col_up %||% "#FC4E2A",
              ifelse(d$nes < -2.2, "#000000", "#525252"))

  ff <- p$font_family %||% "Arial"
  fs_t <- as.numeric(p$title_size %||% 10.5)
  fs_l <- as.numeric(p$axis_title_size %||% 8.5)
  fs_k <- as.numeric(p$tick_size %||% 8)
  l_hdr <- p$rank_left_label %||% "Upregulated in\nAd26.HIV.EnvA\nseronegative"
  r_hdr <- p$rank_right_label %||% "Upregulated in\nAd26.HIV.EnvA\nseropositive"

  g <- ggplot(d, aes(x = nes, y = pathway_f)) +
    geom_vline(xintercept = 0, linetype = "dashed", colour = "#111111", linewidth = .lw(0.75)) +
    geom_point(aes(size = size), colour = d$pt_col, shape = 19, alpha = 0.92) +
    scale_size_continuous(range = c(1.8, 6.2), guide = "none") +
    annotate("segment", x = -0.15, xend = -3.3, y = nrow(d) + 0.85, yend = nrow(d) + 0.85,
             colour = "#2B5C8F", linewidth = .lw(0.9), arrow = arrow(length = unit(5, "pt"), type = "closed")) +
    annotate("segment", x = 0.15, xend = 3.3, y = nrow(d) + 0.85, yend = nrow(d) + 0.85,
             colour = "#B2182B", linewidth = .lw(0.9), arrow = arrow(length = unit(5, "pt"), type = "closed")) +
    annotate("text", x = -1.7, y = nrow(d) + 1.15, label = l_hdr, hjust = 0.5, vjust = 0,
             size = .ts(fs_k * 0.95), lineheight = 0.92, family = ff) +
    annotate("text", x = 1.7, y = nrow(d) + 1.15, label = r_hdr, hjust = 0.5, vjust = 0,
             size = .ts(fs_k * 0.95), lineheight = 0.92, family = ff) +
    scale_x_continuous(limits = c(-3.4, 3.4), breaks = -3:3, labels = c("-3", "-2", "-1", "0", "+1", "+2", "+3")) +
    coord_cartesian(ylim = c(0.6, nrow(d) + 0.5), clip = "off") +
    labs(x = p$xlab %||% "GSEA : NES", y = NULL,
         title = if (nzchar(p$title %||% "")) .gsea_clean_md(.gsea_fill(p$title, ctx)) else NULL) +
    theme_classic(base_family = ff) +
    theme(
      panel.grid.major.y = element_line(colour = "#E6E6E6", linewidth = .lw(0.7)),
      axis.line.y = element_blank(),
      axis.line.x = element_line(colour = "#111111", linewidth = .lw(0.75)),
      axis.text = element_text(size = fs_k, colour = "#111111"),
      axis.title.x = element_text(size = fs_l, colour = "#111111"),
      plot.title = element_text(size = fs_t, face = "bold", hjust = 0.5, margin = margin(b = 34)),
      plot.margin = margin(10, 10, 6, 6)
    )
  list(plot = g, labelled = d$pathway)
}

# -----------------------------------------------------------------------------
# Main entry point: plot_gsea & save_gsea & export_r_script
# -----------------------------------------------------------------------------
plot_gsea <- function(d, template_id = "gsea_2381", params = list(), demo = FALSE) {
  tid <- resolve_template_id(template_id)
  p <- resolve_params(tid, params, demo)
  layout <- p$layout %||% "lollipop"
  warn <- character(0)

  fmt <- attr(d, "format") %||% (if ("running_es" %in% names(d)) "running" else "summary")
  running_layouts <- c("classic_running", "mirror_running", "multi_running")
  if (layout %in% running_layouts && identical(fmt, "summary")) {
    warn <- c(warn, "输入为通路汇总表（Format B），已根据通路 NES 与显著性自动合成平滑 GSEA 运行富集曲线与命中条码。")
    max_pw <- if (identical(layout, "classic_running")) 1L else if (identical(layout, "multi_running")) 2L else 4L
    d <- synthesize_running_from_summary(d, max_pathways = max_pw)
  } else if (!(layout %in% running_layouts) && identical(fmt, "running")) {
    warn <- c(warn, "输入为运行富集得分曲线表（Format A），已自动聚合各通路峰值 ES/NES 渲染汇总图。")
    d <- summarize_running_to_pathways(d)
  }

  d <- classify_gsea(d, p)
  counts <- .gsea_counts(d, p)
  r <- switch(
    layout,
    classic_running = .gsea_classic_running(d, p, counts),
    mirror_running = .gsea_mirror_running(d, p, counts),
    multi_running = .gsea_multi_running(d, p, counts),
    lollipop = .gsea_lollipop(d, p, counts),
    dot_matrix = .gsea_dot_matrix(d, p, counts),
    cleveland_dot = .gsea_cleveland_dot(d, p, counts),
    diverging_bar = .gsea_diverging_bar(d, p, counts),
    waterfall_scatter = .gsea_waterfall_scatter(d, p, counts),
    quadrant_bubble = .gsea_quadrant_bubble(d, p, counts),
    diverging_bubble = .gsea_diverging_bubble(d, p, counts),
    .gsea_lollipop(d, p, counts)
  )
  list(
    plot = r$plot, template_id = tid, layout = layout, counts = counts,
    labelled = r$labelled, warnings = warn,
    width = as.numeric(p$width), height = as.numeric(p$height), params = p
  )
}

save_gsea <- function(res, path, dpi = 300) {
  ext <- tolower(tools::file_ext(path))
  dir.create(dirname(path), showWarnings = FALSE, recursive = TRUE)
  if (ext == "pdf") {
    ggsave(path, res$plot, width = res$width, height = res$height, device = grDevices::cairo_pdf, bg = "white")
  } else if (ext == "png") {
    dev <- if (requireNamespace("ragg", quietly = TRUE)) ragg::agg_png else grDevices::png
    ggsave(path, res$plot, width = res$width, height = res$height, dpi = dpi, device = dev, bg = "white")
  } else if (ext == "svg") {
    dev <- if (requireNamespace("svglite", quietly = TRUE)) "svg" else function(filename, ...) grDevices::svg(filename, ...)
    ggsave(path, res$plot, width = res$width, height = res$height, device = dev, bg = "white")
  } else {
    ggsave(path, res$plot, width = res$width, height = res$height, dpi = dpi, bg = "white")
  }
  invisible(path)
}

# ==== END OF ENGINE ====
# -----------------------------------------------------------------------------
# CLI (not embedded in exported scripts)
# -----------------------------------------------------------------------------
if (sys.nframe() == 0L && !interactive()) {
  args <- commandArgs(trailingOnly = TRUE)
  opt <- list(template = "gsea_2381", out = "gsea.pdf", dpi = "300", demo = FALSE)
  i <- 1
  while (i <= length(args)) {
    a <- sub("^--", "", args[i])
    if (a == "demo") { opt$demo <- TRUE; i <- i + 1; next }
    if (a == "list") { print(gsea_templates(), row.names = FALSE); quit(status = 0) }
    opt[[gsub("-", "_", a)]] <- args[i + 1]; i <- i + 2
  }
  if (is.null(opt$input)) stop("--input is required")
  params <- if (!is.null(opt$params)) {
    jsonlite::fromJSON(if (file.exists(opt$params)) paste(readLines(opt$params, warn = FALSE), collapse = "\n") else opt$params, simplifyVector = FALSE)
  } else list()
  design <- if (!is.null(opt$n_genes)) list(n_genes_ranked = as.integer(opt$n_genes)) else NULL
  dat <- tryCatch(
    load_gsea_data(opt$input, opt$col_pathway, opt$col_nes, opt$col_fdr, opt$col_pval,
                   opt$col_rank, opt$col_running_es, opt$col_group, opt$col_nes_y, design),
    error = function(e) { message(conditionMessage(e)); quit(status = 2) }
  )
  for (w in dat$diag$warnings) message("WARNING: ", w)
  for (m in dat$diag$guardrail$messages) message("GUARDRAIL [", dat$diag$guardrail$level, "]: ", m)
  res <- plot_gsea(dat$data, opt$template, params, demo = isTRUE(opt$demo))
  for (w in res$warnings) message("WARNING: ", w)
  save_gsea(res, opt$out, dpi = as.integer(opt$dpi))
  message("wrote ", opt$out, " up=", res$counts$n_up, " down=", res$counts$n_down, " ns=", res$counts$n_ns)
  tryCatch({
    launcher <- file.path(dirname(SKILL_DIR), "shiny_launcher.py")
    if (file.exists(launcher) && Sys.getenv("PLOTTIE_INTERNAL_RENDER") != "1") {
      system2("python3", c(launcher, "--notify", "--skill", basename(SKILL_DIR), "--template", opt$template,
                           "--input", if (!is.null(opt$input)) opt$input else "", "--out", opt$out),
              stdout = FALSE, stderr = FALSE, wait = FALSE)
    }
  }, error = function(e) NULL)
}
