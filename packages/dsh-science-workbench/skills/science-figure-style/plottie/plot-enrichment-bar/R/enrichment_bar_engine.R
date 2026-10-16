#!/usr/bin/env Rscript
# =============================================================================
# ds-science publication enrichment bar engine (R / ggplot2) — spec v2.0.0
# -----------------------------------------------------------------------------
# Single source of truth: ../spec/templates.json + ../spec/column_aliases.json
# (shared with ../python/enrichment_bar_engine.py; same loader rules, same parameters,
#  same units: width/height in inches, fonts in pt).
#
# Public API
#   dat <- load_enrichment_bar_data(path_or_text, col_term=NULL, col_x=NULL, col_p=NULL,
#                                   x_kind=NULL, design=NULL)   # list(data=, diag=)
#   res <- plot_enrichment_bar(dat$data, "enrichment_bar_105687", params=list(), demo=FALSE)
#   save_enrichment_bar(res, "fig.pdf")   # pdf (cairo) / png (ragg) / svg
#   enrichment_bar_templates()            # data.frame of the 10 templates
#
# CLI: Rscript enrichment_bar_engine.R --input enrich.tsv --template enrichment_bar_105687 --out fig.pdf [--demo]
# =============================================================================
invisible(suppressWarnings(Sys.setlocale("LC_CTYPE", "en_US.UTF-8")))

suppressWarnings(suppressPackageStartupMessages({
  library(ggplot2)
  library(ggtext)
  library(jsonlite)
  library(patchwork)
  library(grid)
}))

.eb_find_dir <- function() {
  o <- getOption("enrichment_bar.skill_dir")
  if (!is.null(o)) return(o)
  e <- Sys.getenv("ENRICHMENT_BAR_SKILL_DIR")
  if (nzchar(e)) return(e)
  for (i in rev(seq_len(sys.nframe()))) {
    of <- sys.frame(i)$ofile
    if (!is.null(of)) return(normalizePath(file.path(dirname(of), ".."), mustWork = FALSE))
  }
  f <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  if (length(f)) return(normalizePath(file.path(dirname(f[1]), ".."), mustWork = FALSE))
  getwd()
}
.EB_DIR <- .eb_find_dir()
.EB_SPEC <- NULL
.EB_ALIASES <- NULL

enrichment_bar_spec <- function() {
  if (is.null(.EB_SPEC)) .EB_SPEC <<- jsonlite::fromJSON(file.path(.EB_DIR, "spec", "templates.json"), simplifyVector = FALSE)
  .EB_SPEC
}
enrichment_bar_aliases <- function() {
  if (is.null(.EB_ALIASES)) .EB_ALIASES <<- jsonlite::fromJSON(file.path(.EB_DIR, "spec", "column_aliases.json"), simplifyVector = FALSE)
  .EB_ALIASES
}

`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a
.PT <- ggplot2::.pt
.lw <- function(pt) pt / (.PT * 0.75)
.ts <- function(pt) pt / .PT

enrichment_bar_templates <- function() {
  tt <- enrichment_bar_spec()$templates
  df <- data.frame(
    rank = vapply(tt, function(t) as.integer(t$rank), 1L),
    id = vapply(tt, function(t) t$id, ""),
    plot_id = vapply(tt, function(t) as.integer(t$plot_id), 1L),
    likes = vapply(tt, function(t) as.integer(t$likes), 1L),
    views = vapply(tt, function(t) as.integer(t$views), 1L),
    journal = vapply(tt, function(t) t$journal, ""),
    year = vapply(tt, function(t) as.integer(t$year), 1L),
    name = vapply(tt, function(t) t$name, ""),
    stringsAsFactors = FALSE
  )
  df[order(df$rank), ]
}

resolve_template_id <- function(id) {
  for (t in enrichment_bar_spec()$templates) {
    if (identical(id, t$id) || id %in% unlist(t$legacy_ids)) return(t$id)
  }
  stop(sprintf("未知模板 / unknown template: '%s'", id))
}
get_template <- function(id) {
  id <- resolve_template_id(id)
  Filter(function(t) t$id == id, enrichment_bar_spec()$templates)[[1]]
}

.text_keys <- c("title", "subtitle", "xlab", "ylab", "footnote", "legend_title")
resolve_params <- function(id, params = NULL, demo = FALSE) {
  tpl <- get_template(id)
  p <- enrichment_bar_spec()$defaults
  for (k in names(tpl$style)) p[k] <- list(tpl$style[[k]])
  if (demo) for (k in names(tpl$demo_overrides)) p[k] <- list(tpl$demo_overrides[[k]])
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
  p
}

# -----------------------------------------------------------------------------
# DataContract loader (identical rules to python/enrichment_bar_engine.py)
# -----------------------------------------------------------------------------
.eb_norm <- function(s) gsub("[^a-z0-9]", "", tolower(s %||% ""))
.eb_is_num <- function(v) suppressWarnings(!is.na(as.numeric(v)))

.eb_read_table <- function(source) {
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
  nf <- utils::count.fields(textConnection(lines[seq_len(min(3, length(lines)))]), sep = delim, quote = "\"", comment.char = "")
  tab <- utils::read.table(con, sep = delim, header = FALSE, quote = "\"", colClasses = "character", comment.char = "",
                           fill = TRUE, check.names = FALSE, na.strings = character(0), strip.white = TRUE,
                           col.names = paste0("V", seq_len(max(nf))))
  headers <- as.character(unlist(tab[1, ]))
  body <- tab[-1, , drop = FALSE]
  if (length(nf) > 1 && nf[2] == nf[1] + 1) headers <- c("", headers[seq_len(nf[1])])
  headers <- trimws(headers)
  list(headers = headers, body = body)
}

.eb_match_exact <- function(headers, aliases, exclude) {
  cand <- setdiff(headers, exclude)
  nm <- .eb_norm(cand)
  for (a in unlist(aliases)) {
    hit <- which(nm == .eb_norm(a))
    if (length(hit)) return(cand[hit[1]])
  }
  NULL
}

.eb_map_columns <- function(headers, body, col_term = NULL, col_x = NULL, col_p = NULL, x_kind = NULL) {
  al <- enrichment_bar_aliases()
  for (nm in c("col_term", "col_x", "col_p")) {
    v <- get(nm)
    if (!is.null(v) && nzchar(v) && !(v %in% headers)) {
      stop(sprintf("DataContractError: %s='%s' 不在表头中。可用列：%s", nm, v, paste(headers, collapse = ", ")))
    }
  }
  used <- character(0)
  warn <- character(0)

  # 1. term
  ct <- if (!is.null(col_term) && nzchar(col_term)) col_term else .eb_match_exact(headers, al$term, used)
  if (is.null(ct)) {
    stop(paste0(
      "DataContractError: 找不到富集通路/条目名称列 (term)。支持的列名示例：Description (clusterProfiler/Metascape) / ",
      "Term (Enrichr/DAVID) / pathway (fgsea/PROGENy) / Ingenuity Canonical Pathways (IPA) / ID / GO_term / geneset / name。",
      "当前表头：", paste(headers, collapse = ", "), "。请在 col_term 中手动指定。"
    ))
  }
  used <- c(used, ct)

  # 2. p_val
  p_kind <- NULL
  cp <- if (!is.null(col_p) && nzchar(col_p)) col_p else NULL
  if (!is.null(cp)) {
    n <- .eb_norm(cp)
    p_kind <- if (grepl("log", n)) "neglog10" else "p_adj"
  } else {
    cp <- .eb_match_exact(headers, al$p_adjusted, used)
    if (!is.null(cp)) p_kind <- "p_adj"
    if (is.null(cp)) {
      cp <- .eb_match_exact(headers, al$neg_log10_p, used)
      if (!is.null(cp)) p_kind <- "neglog10"
    }
    if (is.null(cp)) {
      cp <- .eb_match_exact(headers, al$p_raw, used)
      if (!is.null(cp)) p_kind <- "p_raw"
    }
  }

  # 3. x_val
  cx <- if (!is.null(col_x) && nzchar(col_x)) col_x else .eb_match_exact(headers, al$x_val, used)
  if (is.null(cx) && !is.null(cp)) cx <- cp
  if (is.null(cx)) {
    stop(paste0(
      "DataContractError: 找不到富集分数/效应量（横轴）列 (x_val 或 p_val)。支持的列名示例：neg_log10_p / -log10(padj) / ",
      "NES (fgsea) / FoldEnrichment (DAVID) / RichFactor / Count / Combined.Score (Enrichr) / zscore (IPA/PROGENy) / ",
      "p.adjust / padj / FDR / pvalue。当前表头：", paste(headers, collapse = ", "), "。请在 col_x 中手动指定。"
    ))
  }

  neg_norm <- .eb_norm(unlist(al$neg_log10_p))
  padj_norm <- .eb_norm(unlist(al$p_adjusted))
  praw_norm <- .eb_norm(unlist(al$p_raw))
  cx_norm <- .eb_norm(cx)

  if (!is.null(x_kind) && nzchar(x_kind)) {
    xk <- x_kind
  } else if (cx_norm %in% neg_norm) {
    xk <- "neglog10"
  } else if (cx_norm %in% padj_norm || cx_norm %in% praw_norm || (identical(cx, cp) && (p_kind %in% c("p_adj", "p_raw")))) {
    xk <- "p_to_neglog10"
    if (cx_norm %in% praw_norm && is.null(p_kind)) { p_kind <- "p_raw"; cp <- cx }
    else if (cx_norm %in% padj_norm && is.null(p_kind)) { p_kind <- "p_adj"; cp <- cx }
  } else if (cx_norm %in% c("count", "genecount")) {
    xk <- "count"
  } else {
    xk <- "score"
  }

  if (is.null(cp) && identical(xk, "neglog10")) {
    cp <- cx
    p_kind <- "neglog10"
  }

  excl_opt <- unique(c(ct, cx, cp))
  optional <- list()
  c_cnt <- .eb_match_exact(headers, al$optional$count, unique(c(ct, cp)))
  if (!is.null(c_cnt)) optional$count <- c_cnt
  c_grp <- .eb_match_exact(headers, al$optional$group, excl_opt)
  if (!is.null(c_grp)) optional$group <- c_grp
  c_cat <- .eb_match_exact(headers, al$optional$category, unique(c(excl_opt, c_grp)))
  if (!is.null(c_cat)) optional$category <- c_cat
  c_gen <- .eb_match_exact(headers, al$optional$genes, excl_opt)
  if (!is.null(c_gen)) optional$genes <- c_gen
  c_lab <- .eb_match_exact(headers, al$optional$label, excl_opt)
  if (!is.null(c_lab)) optional$label <- c_lab

  list(
    term = ct,
    x_val = cx,
    p_val = cp,
    x_kind = xk,
    p_kind = p_kind %||% (if (identical(xk, "neglog10")) "neglog10" else "none"),
    optional = optional,
    warnings = warn
  )
}

design_guardrail <- function(design = NULL, n_terms = NULL, p_kind = NULL) {
  d <- design %||% list()
  msgs <- character(0)
  level <- "ok"

  raw_p <- identical(p_kind, "p_raw") || isTRUE(d$raw_p) || identical(d$p_adjusted, FALSE)
  if (raw_p) {
    msgs <- c(msgs, "⚠️ 当前使用的是未进行多重检验校正的原始 P 值 (raw P-value, 无 FDR/BH 校正)。富集分析涉及成百上千条通路检验，发表时强烈建议使用 padj / FDR / qvalue。")
    level <- "caution"
  }

  nt <- n_terms %||% d$n_terms
  if (!is.null(nt)) {
    nt_val <- suppressWarnings(as.integer(nt))
    if (!is.na(nt_val) && nt_val < 3) {
      msgs <- c(msgs, sprintf("⚠️ 富集条目数少于 3 条（当前仅 %d 条），条形图信息量过少，建议放宽显著性阈值或检查上游输入基因集。", nt_val))
      level <- "caution"
    }
  }

  if (!is.null(d$n_group1) && !is.null(d$n_group2)) {
    n1 <- suppressWarnings(as.integer(d$n_group1))
    n2 <- suppressWarnings(as.integer(d$n_group2))
    if (!is.na(n1) && !is.na(n2) && n1 > 0 && n2 > 0) {
      if (min(n1, n2) < 2) {
        msgs <- c(msgs, sprintf("⛔ 上游差异分析设计为 %d vs %d（无生物学重复），基于无重复 P 值的富集结果不可靠。", n1, n2))
        level <- "block"
      } else if (min(n1, n2) < 3 && identical(level, "ok")) {
        msgs <- c(msgs, sprintf("⚠️ 上游设计为 %d vs %d（每组仅 2 个重复），统计功效偏低。", n1, n2))
        level <- "caution"
      }
    }
  }
  list(level = level, messages = msgs)
}

load_enrichment_bar_data <- function(source, col_term = NULL, col_x = NULL, col_p = NULL, x_kind = NULL, design = NULL) {
  tb <- .eb_read_table(source)
  headers <- tb$headers; body <- tb$body
  m <- .eb_map_columns(headers, body, col_term, col_x, col_p, x_kind)
  warn <- m$warnings
  col <- function(name) {
    if (is.null(name)) return(rep("", nrow(body)))
    i <- which(headers == name)[1]
    if (is.na(i) || i > ncol(body)) return(rep("", nrow(body)))
    trimws(as.character(body[[i]]))
  }
  terms <- gsub("\\\\n", "\n", col(m$term))
  xs <- suppressWarnings(as.numeric(col(m$x_val)))
  ok <- nzchar(terms) & !is.na(xs) & is.finite(xs)
  dropped <- sum(!ok)
  if (!any(ok)) stop(sprintf("DataContractError: 列 term='%s', x_val='%s' 中没有任何有效行（共 %d 行）。请检查列映射。", m$term, m$x_val, nrow(body)))
  if (dropped) warn <- c(warn, sprintf("剔除了 %d 行（term 或数值为空 / NA），保留 %d 行。", dropped, sum(ok)))

  opt <- m$optional
  ps <- if (!is.null(m$p_val)) suppressWarnings(as.numeric(col(m$p_val))) else rep(NA_real_, nrow(body))
  cnt_raw <- if (!is.null(opt$count)) suppressWarnings(as.numeric(col(opt$count))) else if (identical(m$x_kind, "count")) xs else rep(NA_real_, nrow(body))

  d <- data.frame(
    term = terms,
    x_input = xs,
    p_input = ps,
    group = gsub("\\\\n", "\n", col(opt$group)),
    category = gsub("\\\\n", "\n", col(opt$category)),
    count = cnt_raw,
    genes = col(opt$genes),
    label = gsub("\\\\n", "\n", col(opt$label)),
    x_is_count = rep(identical(m$x_kind, "count"), nrow(body)),
    stringsAsFactors = FALSE
  )[ok, , drop = FALSE]

  p_kind <- m$p_kind
  valid_p <- d$p_input[!is.na(d$p_input)]
  if (length(valid_p)) {
    if (p_kind %in% c("p_adj", "p_raw")) {
      if (min(valid_p) < 0 || max(valid_p) > 1.0) {
        p_kind <- "neglog10"
      } else {
        pos <- valid_p[valid_p > 0]
        floor_p <- if (length(pos)) min(pos) * 0.1 else 1e-300
        d$p_val <- ifelse(is.na(d$p_input), NA_real_, pmax(d$p_input, floor_p))
        d$neg_log10_p <- ifelse(is.na(d$p_val), NA_real_, -log10(d$p_val))
      }
    }
    if (identical(p_kind, "neglog10")) {
      negate_p <- max(valid_p) <= 0 && min(valid_p) < 0
      if (negate_p) warn <- c(warn, sprintf("列 '%s' 全为负数（如 Metascape LogP/Log(q-value)），已自动取相反数转为正值 -log10(P)。", m$p_val))
      d$neg_log10_p <- ifelse(is.na(d$p_input), NA_real_, if (negate_p) -d$p_input else d$p_input)
      d$p_val <- ifelse(is.na(d$neg_log10_p), NA_real_, 10^(-pmin(pmax(d$neg_log10_p, 0), 300)))
    }
  } else {
    d$p_val <- NA_real_
    d$neg_log10_p <- NA_real_
  }

  xk <- m$x_kind
  if (identical(xk, "p_to_neglog10")) {
    if (min(d$x_input) < 0) {
      d$x_val <- -d$x_input
      d$neg_log10_p <- ifelse(is.na(d$neg_log10_p), d$x_val, d$neg_log10_p)
    } else if (max(d$x_input) <= 1.0) {
      pos <- d$x_input[d$x_input > 0]
      floor_x <- if (length(pos)) min(pos) * 0.1 else 1e-300
      pv <- pmax(d$x_input, floor_x)
      d$x_val <- -log10(pv)
      d$neg_log10_p <- ifelse(is.na(d$neg_log10_p), d$x_val, d$neg_log10_p)
      d$p_val <- ifelse(is.na(d$p_val), pv, d$p_val)
    } else {
      d$x_val <- d$x_input
      d$neg_log10_p <- ifelse(is.na(d$neg_log10_p), d$x_val, d$neg_log10_p)
    }
  } else if (identical(xk, "neglog10")) {
    negate_x <- max(d$x_input) <= 0 && min(d$x_input) < 0
    d$x_val <- if (negate_x) -d$x_input else d$x_input
    d$neg_log10_p <- ifelse(is.na(d$neg_log10_p), d$x_val, d$neg_log10_p)
  } else {
    d$x_val <- d$x_input
    d$neg_log10_p <- ifelse(is.na(d$neg_log10_p) & d$x_val >= 0, d$x_val, d$neg_log10_p)
  }

  g <- design_guardrail(design, n_terms = nrow(d), p_kind = m$p_kind)
  warn <- c(warn, g$messages)
  rownames(d) <- NULL
  list(
    data = d,
    diag = list(
      n_input_rows = nrow(body),
      n_rows = nrow(d),
      n_dropped = dropped,
      mapped_columns = list(
        term = m$term,
        x_val = m$x_val,
        p_val = m$p_val %||% NA,
        group = opt$group %||% NA,
        count = opt$count %||% NA,
        genes = opt$genes %||% NA
      ),
      x_kind = xk,
      p_kind = m$p_kind,
      optional_columns = opt,
      available_columns = headers,
      warnings = warn,
      guardrail = g$level
    )
  )
}

# -----------------------------------------------------------------------------
# Classification & markup helpers
# -----------------------------------------------------------------------------
classify_enrichment_bar <- function(d, p) {
  metric <- p$x_metric %||% "neg_log10_p"
  if (identical(metric, "count") && any(!is.na(d$count))) {
    d$plot_x <- ifelse(!is.na(d$count), d$count, d$x_val)
  } else if (identical(metric, "neg_log10_p") && any(d$x_is_count) && any(!is.na(d$neg_log10_p))) {
    d$plot_x <- ifelse(d$x_is_count & !is.na(d$neg_log10_p), d$neg_log10_p, d$x_val)
  } else {
    d$plot_x <- d$x_val
  }
  xc <- as.numeric(p$x_cutoff %||% 0)
  d$dir <- ifelse(
    d$plot_x < 0,
    ifelse(abs(d$plot_x) >= xc, "down", "ns"),
    ifelse(d$plot_x >= xc, "up", "ns")
  )
  d
}

.eb_counts <- function(d) {
  list(
    n_up = sum(d$dir == "up"),
    n_down = sum(d$dir == "down"),
    n_ns = sum(d$dir == "ns"),
    n_total = nrow(d),
    n_sig = sum(d$dir != "ns")
  )
}

.eb_ctx <- function(counts, p) {
  ctx <- lapply(counts, function(v) formatC(v, big.mark = ",", format = "d"))
  ctx$x_cutoff <- as.character(signif(as.numeric(p$x_cutoff %||% 0), 10))
  ctx
}

.eb_fill <- function(text, ctx) {
  if (is.null(text) || !length(text)) return("")
  text <- as.character(text)
  for (k in names(ctx)) text <- gsub(paste0("{", k, "}"), ctx[[k]], text, fixed = TRUE)
  text
}

.eb_html_escape <- function(x) {
  x <- gsub("&", "&amp;", x, fixed = TRUE)
  x <- gsub("<", "&lt;", x, fixed = TRUE)
  gsub(">", "&gt;", x, fixed = TRUE)
}
.eb_minus <- function(x) gsub("-", "\u2212", x, fixed = TRUE)

.eb_html <- function(text, bold = FALSE) {
  if (is.null(text) || !nzchar(text)) return("")
  x <- .eb_html_escape(text)
  x <- gsub("\\*([^*\n]+)\\*", "<i>\\1</i>", x, perl = TRUE)
  repl <- function(x, tag, pat) {
    m <- gregexpr(pat, x, perl = TRUE)
    regmatches(x, m) <- lapply(regmatches(x, m), function(s) paste0("<", tag, ">", .eb_minus(substr(s, 3, nchar(s) - 1)), "</", tag, ">"))
    x
  }
  x <- repl(x, "sub", "_\\{[^}]*\\}")
  x <- repl(x, "sup", "\\^\\{[^}]*\\}")
  x <- gsub("\n", "<br>", x, fixed = TRUE)
  if (bold) x <- paste0("<b>", x, "</b>")
  x
}

.eb_linetype <- function(name) switch(name %||% "dashed", dashed = "43", longdash = "74", dotted = "13", solid = "solid", "43")

.eb_layout_ok <- function(d, p) {
  for (req in unlist(p$requires)) {
    if (req == "group" && length(unique(d$group[nzchar(d$group)])) < 2) {
      return("该模板的多分组/分面版式需要 group 列（至少 2 个分组）")
    }
  }
  ""
}

.eb_base_theme <- function(p) {
  fam <- p$font_family %||% "Arial"
  lw <- as.numeric(p$axis_line_width %||% 0.7)
  fc <- p$frame_color %||% "#111111"
  fr <- p$frame %||% "classic"
  yt <- isTRUE(p$y_ticks)
  theme_classic(base_family = fam) + theme(
    text = element_text(family = fam, colour = "#111111"),
    axis.line.x = if (fr %in% c("classic", "bottom_only")) element_line(colour = fc, linewidth = .lw(lw)) else element_blank(),
    axis.line.y = if (fr == "classic") element_line(colour = fc, linewidth = .lw(lw)) else element_blank(),
    panel.border = if (fr == "box") element_rect(fill = NA, colour = fc, linewidth = .lw(lw)) else element_blank(),
    axis.ticks.x = if (fr != "none") element_line(colour = fc, linewidth = .lw(lw)) else element_blank(),
    axis.ticks.y = if (yt) element_line(colour = fc, linewidth = .lw(lw)) else element_blank(),
    axis.ticks.length = unit(3, "pt"),
    axis.text.x = element_text(size = as.numeric(p$tick_size %||% 7.5), colour = "#111111", face = if (isTRUE(p$tick_bold)) "bold" else "plain"),
    axis.text.y = element_markdown(size = as.numeric(p$label_size %||% 7.5), colour = p$label_color %||% "#111111",
                                   face = if (isTRUE(p$label_bold)) "bold" else "plain"),
    axis.title.x = element_markdown(size = as.numeric(p$axis_title_size %||% 8.5),
                                    face = if (isTRUE(p$axis_title_bold)) "bold" else "plain", margin = margin(t = 5)),
    axis.title.y = element_markdown(size = as.numeric(p$axis_title_size %||% 8.5),
                                    face = if (isTRUE(p$axis_title_bold)) "bold" else "plain", margin = margin(r = 5)),
    plot.title = element_markdown(size = as.numeric(p$title_size %||% 9.5),
                                  face = if (isTRUE(p$title_bold)) "bold" else "plain",
                                  colour = p$title_color %||% "#111111", hjust = 0.5)
  )
}

# -----------------------------------------------------------------------------
# Layout renderers (10 templates)
# -----------------------------------------------------------------------------
.eb_single <- function(d, p, ctx) {
  top_n <- as.integer(p$top_n_terms %||% 30)
  d <- utils::head(d, top_n)
  n <- nrow(d)
  d$y_idx <- rev(seq_len(n))
  d$disp <- ifelse(nzchar(d$label), d$label, d$term)
  xc <- as.numeric(p$x_cutoff %||% 0)
  d$bar_col <- ifelse(d$plot_x < 0, p$col_down %||% "#377EB8",
                      ifelse(xc > 0 & d$plot_x < xc, p$col_ns %||% "#BDBDBD", p$col_up %||% "#1F78B4"))
  xmax <- if (!is.null(p$xlim)) as.numeric(p$xlim[[2]]) else max(c(d$plot_x, 1)) * 1.15
  xmin <- if (!is.null(p$xlim)) as.numeric(p$xlim[[1]]) else min(c(0, d$plot_x * 1.12))
  bh <- as.numeric(p$bar_height %||% 0.68)

  g <- ggplot(d) +
    geom_rect(aes(xmin = pmin(0, plot_x), xmax = pmax(0, plot_x), ymin = y_idx - bh / 2, ymax = y_idx + bh / 2),
              fill = d$bar_col, colour = p$bar_edge_color %||% NA, linewidth = .lw(as.numeric(p$bar_edge_width %||% 0)),
              alpha = as.numeric(p$bar_alpha %||% 1))
  if (isTRUE(p$show_vline) && xc > 0) {
    g <- g + geom_vline(xintercept = xc, linetype = .eb_linetype(p$cutoff_linetype),
                        colour = p$cutoff_color %||% "#666666", linewidth = .lw(as.numeric(p$cutoff_width %||% 0.7)))
  }
  if (isTRUE(p$vline_at_zero)) {
    g <- g + geom_vline(xintercept = 0, colour = p$frame_color %||% "#111111", linewidth = .lw(as.numeric(p$axis_line_width %||% 0.7)))
  }
  if (isTRUE(p$show_counts) && any(!is.na(d$count))) {
    dc <- d[!is.na(d$count), , drop = FALSE]
    g <- g + geom_text(data = dc, aes(x = pmax(plot_x, 0) + xmax * 0.018, y = y_idx, label = round(count)),
                       hjust = 0, size = .ts(as.numeric(p$tick_size %||% 7.5)), fontface = "bold", family = p$font_family %||% "Arial")
  }
  if (isTRUE(p$show_genes) && any(nzchar(d$genes))) {
    dg <- d[nzchar(d$genes), , drop = FALSE]
    g <- g + geom_text(data = dg, aes(x = xmax * 0.02, y = y_idx, label = genes),
                       hjust = 0, size = .ts(max(5.5, as.numeric(p$label_size %||% 7.5) - 1.2)),
                       colour = if (tolower(p$col_up %||% "") %in% c("#000000", "#111111", "#362f99")) "#FFFFFF" else "#111111",
                       family = p$font_family %||% "Arial")
  }
  x_brk <- if (!is.null(p$x_tick_step)) seq(ceiling(xmin / as.numeric(p$x_tick_step)) * as.numeric(p$x_tick_step), xmax, by = as.numeric(p$x_tick_step)) else waiver()
  g <- g +
    scale_x_continuous(limits = c(xmin, xmax), breaks = x_brk, expand = c(0, 0)) +
    scale_y_continuous(breaks = d$y_idx, labels = vapply(d$disp, .eb_html, ""), limits = c(0.35, n + 0.65), expand = c(0, 0)) +
    labs(
      x = .eb_html(.eb_fill(p$xlab, ctx)),
      y = if (nzchar(p$ylab %||% "")) .eb_html(.eb_fill(p$ylab, ctx)) else NULL,
      title = if (nzchar(p$title %||% "")) .eb_html(.eb_fill(p$title, ctx)) else NULL
    ) +
    .eb_base_theme(p)
  list(plot = g, labelled = d$term)
}

.eb_cluster_bands <- function(d, p, ctx) {
  cstyles <- p$cluster_styles %||% list()
  smap <- setNames(cstyles, vapply(cstyles, function(x) x$group, ""))
  seen <- unique(ifelse(nzchar(d$group), d$group, "Cluster 1"))
  ord <- unique(c(intersect(names(smap), seen), setdiff(seen, names(smap))))
  pal_bar <- c(p$col_up %||% "#E59A0C", p$col_down %||% "#5AB4E5", p$col_mid %||% "#069E73", "#CC79A7")
  pal_bg <- c("#F9EBD2", "#E1F2FB", "#D8EFE8", "#F6E4F0")

  rows <- list()
  for (i in seq_along(ord)) {
    gname <- ord[i]
    cs <- smap[[gname]] %||% list(group = gname, strip_label = gname, bar_color = pal_bar[(i - 1) %% length(pal_bar) + 1],
                                  bg_color = pal_bg[(i - 1) %% length(pal_bg) + 1], text_color = pal_bar[(i - 1) %% length(pal_bar) + 1])
    sub <- d[ifelse(nzchar(d$group), d$group, "Cluster 1") == gname, , drop = FALSE]
    sub$bar_col <- cs$bar_color
    sub$bg_col <- cs$bg_color
    sub$txt_col <- cs$text_color %||% cs$bar_color
    sub$strip_label <- cs$strip_label %||% gname
    sub$grp_ord <- gname
    rows[[length(rows) + 1]] <- sub
  }
  df <- do.call(rbind, rows)
  n <- nrow(df)
  df$y_idx <- rev(seq_len(n))
  df$disp <- ifelse(nzchar(df$label), df$label, df$term)

  xmax <- if (!is.null(p$xlim)) as.numeric(p$xlim[[2]]) else max(c(df$plot_x, 1)) * 1.08
  x_left <- -xmax * 1.72
  bh <- as.numeric(p$bar_height %||% 0.66)

  bands <- do.call(rbind, lapply(split(df, factor(df$grp_ord, levels = ord)), function(sub) {
    data.frame(
      grp = sub$grp_ord[1],
      ymin = min(sub$y_idx) - 0.5,
      ymax = max(sub$y_idx) + 0.5,
      ymid = mean(range(sub$y_idx)),
      bg_col = sub$bg_col[1],
      txt_col = sub$txt_col[1],
      strip_label = gsub("\\*([^*\n]+)\\*", "\\1", sub$strip_label[1]),
      stringsAsFactors = FALSE
    )
  }))

  g <- ggplot() +
    geom_rect(data = bands, aes(xmin = x_left, xmax = xmax, ymin = ymin, ymax = ymax),
              fill = bands$bg_col, colour = "white", linewidth = 0.5) +
    geom_segment(aes(x = 0, xend = 0, y = 0.5, yend = n + 0.5), colour = "#111111", linewidth = .lw(as.numeric(p$axis_line_width %||% 0.65))) +
    geom_segment(data = df, aes(x = -xmax * 0.025, xend = 0, y = y_idx, yend = y_idx), colour = "#111111", linewidth = .lw(0.55)) +
    geom_rect(data = df, aes(xmin = 0, xmax = plot_x, ymin = y_idx - bh / 2, ymax = y_idx + bh / 2), fill = df$bar_col) +
    geom_text(data = df, aes(x = -xmax * 0.045, y = y_idx, label = disp), hjust = 1,
              size = .ts(as.numeric(p$label_size %||% 7.5)), colour = "#111111", family = p$font_family %||% "Arial") +
    geom_text(data = bands, aes(x = x_left + xmax * 0.14, y = ymid, label = strip_label),
              angle = 90, colour = bands$txt_col, size = .ts(as.numeric(p$axis_title_size %||% 9.0)),
              lineheight = 0.95, family = p$font_family %||% "Arial")

  if (isTRUE(p$show_vline) && as.numeric(p$x_cutoff %||% 0) > 0) {
    xc <- as.numeric(p$x_cutoff)
    g <- g + geom_segment(aes(x = xc, xend = xc, y = 0.5, yend = n + 0.5),
                          linetype = .eb_linetype(p$cutoff_linetype), colour = p$cutoff_color %||% "#8E979E",
                          linewidth = .lw(as.numeric(p$cutoff_width %||% 0.75)))
  }

  x_brk <- seq(0, xmax, by = as.numeric(p$x_tick_step %||% 10))
  g <- g +
    geom_segment(aes(x = 0, xend = xmax, y = 0.5, yend = 0.5), colour = "#111111", linewidth = .lw(as.numeric(p$axis_line_width %||% 0.65))) +
    scale_x_continuous(limits = c(x_left, xmax), breaks = x_brk, expand = c(0, 0)) +
    scale_y_continuous(limits = c(0.5, n + 0.5), expand = c(0, 0)) +
    labs(x = .eb_html(.eb_fill(p$xlab, ctx))) +
    theme_void(base_family = p$font_family %||% "Arial") +
    theme(
      axis.text.x = element_text(size = as.numeric(p$tick_size %||% 7.6), colour = "#111111", margin = margin(t = 3)),
      axis.ticks.x = element_line(colour = "#111111", linewidth = .lw(0.6)),
      axis.ticks.length.x = unit(3, "pt"),
      axis.title.x = element_markdown(size = as.numeric(p$axis_title_size %||% 9.2), hjust = 0.78, margin = margin(t = 5)),
      plot.margin = margin(6, 8, 8, 6)
    )
  list(plot = g, labelled = df$term)
}

.eb_gradient_bar <- function(d, p, ctx) {
  top_n <- as.integer(p$top_n_terms %||% 30)
  d <- utils::head(d, top_n)
  n <- nrow(d)
  d$y_idx <- rev(seq_len(n))
  d$disp <- ifelse(nzchar(d$label), d$label, d$term)
  d$cval <- ifelse(!is.na(d$neg_log10_p), d$neg_log10_p, d$x_val)
  glim <- unlist(p$gradient_limits %||% range(d$cval, na.rm = TRUE))
  gbrk <- unlist(p$gradient_breaks %||% glim)
  xmax <- if (!is.null(p$xlim)) as.numeric(p$xlim[[2]]) else max(c(d$plot_x, 1)) * 1.06
  bh <- as.numeric(p$bar_height %||% 0.78)

  g <- ggplot(d) +
    geom_rect(aes(xmin = 0, xmax = plot_x, ymin = y_idx - bh / 2, ymax = y_idx + bh / 2, fill = cval)) +
    scale_fill_gradientn(
      colours = c(p$col_down %||% "#FC8DA1", p$col_mid %||% "#A982AF", p$col_up %||% "#0076B6"),
      limits = glim,
      breaks = gbrk,
      oob = scales::squish,
      name = .eb_html(.eb_fill(p$legend_title %||% "-log10(*p* value)", ctx))
    ) +
    scale_x_continuous(limits = c(0, xmax), breaks = seq(0, xmax, by = as.numeric(p$x_tick_step %||% 10)), expand = c(0, 0)) +
    scale_y_continuous(breaks = d$y_idx, labels = vapply(d$disp, .eb_html, ""), limits = c(0.4, n + 0.6), expand = c(0, 0)) +
    labs(
      x = .eb_html(.eb_fill(p$xlab, ctx)),
      title = if (nzchar(p$title %||% "")) .eb_html(.eb_fill(p$title, ctx)) else NULL
    ) +
    .eb_base_theme(p) +
    theme(
      legend.position = if (identical(p$legend, "none")) "none" else c(0.84, 0.28),
      legend.title = element_markdown(size = as.numeric(p$legend_size %||% 8.5)),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 8.5)),
      legend.key.height = unit(10, "pt"),
      legend.key.width = unit(7, "pt"),
      legend.background = element_blank()
    )
  list(plot = g, labelled = d$term)
}

.eb_grouped_bar <- function(d, p, ctx) {
  terms <- unique(d$term)
  g_order <- unique(c(unlist(p$group_order), unique(d$group[nzchar(d$group)])))
  if (!length(g_order)) g_order <- "Group 1"
  g_cols <- p$group_colors %||% list()
  pal <- c(p$col_up %||% "#00BFC4", p$col_down %||% "#F8766D", p$col_mid %||% "#7CAE00", "#C77CFF")
  for (i in seq_along(g_order)) if (is.null(g_cols[[g_order[i]]])) g_cols[[g_order[i]]] <- pal[(i - 1) %% length(pal) + 1]

  n_t <- length(terms)
  n_g <- length(g_order)
  total_h <- as.numeric(p$bar_height %||% 0.78)
  sub_h <- total_h / n_g

  d$t_idx <- n_t - match(d$term, terms) + 1
  d$g_idx <- match(ifelse(nzchar(d$group), d$group, g_order[1]), g_order)
  d$offset <- ((n_g - 1) / 2 - (d$g_idx - 1)) * sub_h
  d$y_pos <- d$t_idx + d$offset
  d$fill_col <- vapply(d$g_idx, function(i) g_cols[[g_order[i]]], "")
  xmax <- if (!is.null(p$xlim)) as.numeric(p$xlim[[2]]) else max(c(d$plot_x, 1)) * 1.08

  g <- ggplot(d) +
    geom_rect(aes(xmin = 0, xmax = plot_x, ymin = y_pos - sub_h * 0.48, ymax = y_pos + sub_h * 0.48), fill = d$fill_col)
  if (isTRUE(p$show_vline)) {
    g <- g + geom_vline(xintercept = as.numeric(p$x_cutoff %||% 1.0), linetype = .eb_linetype(p$cutoff_linetype),
                        colour = p$cutoff_color %||% "#111111", linewidth = .lw(as.numeric(p$cutoff_width %||% 0.7)))
  }
  g <- g +
    scale_x_continuous(limits = c(0, xmax), breaks = seq(0, xmax, by = as.numeric(p$x_tick_step %||% 1)), expand = c(0, 0)) +
    scale_y_continuous(breaks = seq_len(n_t), labels = rev(terms), limits = c(0.4, n_t + 0.6), expand = c(0, 0)) +
    labs(
      x = .eb_html(.eb_fill(p$xlab, ctx)),
      title = if (nzchar(p$title %||% "")) .eb_html(.eb_fill(p$title, ctx)) else NULL
    ) +
    .eb_base_theme(p) +
    theme(plot.title = element_markdown(size = as.numeric(p$title_size %||% 11), face = "bold", hjust = 0))
  list(plot = g, labelled = terms)
}

.eb_stacked_panels <- function(d, p, ctx) {
  pgs <- p$panel_groups %||% list()
  smap <- setNames(lapply(pgs, function(x) x$color), vapply(pgs, function(x) x$group, ""))
  seen <- unique(ifelse(nzchar(d$group), d$group, "Panel 1"))
  ord <- unique(c(intersect(names(smap), seen), setdiff(seen, names(smap))))
  pal <- c(p$col_up %||% "#00C8FF", p$col_down %||% "#F2B000", p$col_mid %||% "#4DAF4A")
  xmax <- if (!is.null(p$xlim)) as.numeric(p$xlim[[2]]) else max(c(d$plot_x, 1)) * 1.12
  bh <- as.numeric(p$bar_height %||% 0.78)

  plist <- list()
  heights <- numeric(0)
  for (i in seq_along(ord)) {
    gname <- ord[i]
    col_i <- smap[[gname]] %||% pal[(i - 1) %% length(pal) + 1]
    sub <- d[ifelse(nzchar(d$group), d$group, "Panel 1") == gname, , drop = FALSE]
    n <- nrow(sub)
    sub$y_idx <- rev(seq_len(n))
    sub$disp <- ifelse(nzchar(sub$label), sub$label, sub$term)
    gp <- ggplot(sub) +
      geom_rect(aes(xmin = 0, xmax = plot_x, ymin = y_idx - bh / 2, ymax = y_idx + bh / 2), fill = col_i) +
      scale_x_continuous(limits = c(0, xmax), breaks = seq(0, xmax, by = as.numeric(p$x_tick_step %||% 2)), expand = c(0, 0)) +
      scale_y_continuous(breaks = sub$y_idx, labels = sub$disp, limits = c(0.45, n + 0.55), expand = c(0, 0)) +
      labs(x = if (i == length(ord)) .eb_html(.eb_fill(p$xlab, ctx)) else NULL) +
      .eb_base_theme(p)
    plist[[length(plist) + 1]] <- gp
    heights <- c(heights, max(n, 2))
  }
  g <- patchwork::wrap_plots(plist, ncol = 1, heights = heights)
  list(plot = g, labelled = d$term)
}

.eb_inline_facet <- function(d, p, ctx) {
  fstyles <- p$facet_styles %||% list()
  smap <- setNames(fstyles, vapply(fstyles, function(x) x$group, ""))
  seen <- unique(ifelse(nzchar(d$group), d$group, "MG-M1"))
  ord <- unique(c(intersect(names(smap), seen), setdiff(seen, names(smap))))
  pal <- c(p$col_up %||% "#E57D5C", p$col_down %||% "#4799BD", p$col_mid %||% "#68C29B", "#F8C478")
  bh <- as.numeric(p$bar_height %||% 0.82)

  plist <- list()
  for (i in seq_along(ord)) {
    gname <- ord[i]
    fs <- smap[[gname]] %||% list(group = gname, bar_color = pal[(i - 1) %% length(pal) + 1],
                                  title_color = pal[(i - 1) %% length(pal) + 1], strip_bg = "#EAEAEA")
    sub <- d[ifelse(nzchar(d$group), d$group, "MG-M1") == gname, , drop = FALSE]
    n <- nrow(sub)
    sub$y_idx <- rev(seq_len(n))
    sub$disp <- ifelse(nzchar(sub$label), sub$label, sub$term)
    if (isTRUE(p$show_genes) && any(nzchar(sub$genes))) {
      sub$disp <- ifelse(nzchar(sub$genes), paste0(sub$disp, " [", sub$genes, "]"), sub$disp)
    }
    xmax <- if (!is.null(fs$xlim)) as.numeric(fs$xlim[[2]]) else if (!is.null(p$xlim)) as.numeric(p$xlim[[2]]) else max(c(sub$plot_x, 1)) * 1.04
    step <- as.numeric(fs$x_tick_step %||% p$x_tick_step %||% 1)

    gp <- ggplot(sub) +
      geom_rect(aes(xmin = 0, xmax = plot_x, ymin = y_idx - bh / 2, ymax = y_idx + bh / 2), fill = fs$bar_color) +
      geom_text(aes(x = xmax * 0.022, y = y_idx, label = disp), hjust = 0,
                size = .ts(as.numeric(p$label_size %||% 7.5)), colour = "#000000", lineheight = 0.92, family = p$font_family %||% "Arial") +
      annotate("rect", xmin = 0, xmax = xmax, ymin = n + 0.52, ymax = n + 1.08, fill = fs$strip_bg %||% "#EAEAEA") +
      annotate("text", x = xmax / 2, y = n + 0.80, label = gname, fontface = "bold",
               colour = fs$title_color %||% fs$bar_color, size = .ts(as.numeric(p$title_size %||% 9.2)), family = p$font_family %||% "Arial") +
      scale_x_continuous(limits = c(0, xmax), breaks = seq(0, xmax, by = step), expand = c(0, 0)) +
      scale_y_continuous(limits = c(0.45, n + 1.12), expand = c(0, 0)) +
      labs(x = NULL, y = NULL) +
      .eb_base_theme(p) +
      theme(axis.text.y = element_blank(), axis.ticks.y = element_blank(), axis.line.y = element_blank())
    plist[[length(plist) + 1]] <- gp
  }
  ncol <- if (length(plist) > 1) 2 else 1
  g <- patchwork::wrap_plots(plist, ncol = ncol) +
    patchwork::plot_annotation(
      caption = .eb_html(.eb_fill(p$xlab, ctx)),
      theme = theme(plot.caption = element_markdown(size = as.numeric(p$axis_title_size %||% 9.5), hjust = 0.5, family = p$font_family %||% "Arial"))
    )
  list(plot = g, labelled = d$term)
}

.eb_grouped_counts <- function(d, p, ctx) {
  terms <- unique(d$term)
  wrap_term <- function(s) {
    if (nchar(s) <= 28) return(s)
    paste(strwrap(s, width = 24), collapse = "<br>")
  }
  disp_terms <- vapply(terms, wrap_term, "")
  g_order <- unique(c(unlist(p$group_order), unique(d$group[nzchar(d$group)])))
  if (!length(g_order)) g_order <- "Cohort 1"
  g_cols <- p$group_colors %||% list()
  g_ns_cols <- p$group_ns_colors %||% list()
  pal_sig <- c(p$col_up %||% "#362F99", p$col_mid %||% "#FCA873", p$col_down %||% "#AE2825")
  pal_ns <- c("#C1BFE0", "#FDE0CA", "#E5BDBD")
  for (i in seq_along(g_order)) {
    if (is.null(g_cols[[g_order[i]]])) g_cols[[g_order[i]]] <- pal_sig[(i - 1) %% length(pal_sig) + 1]
    if (is.null(g_ns_cols[[g_order[i]]])) g_ns_cols[[g_order[i]]] <- pal_ns[(i - 1) %% length(pal_ns) + 1]
  }

  n_t <- length(terms)
  n_g <- length(g_order)
  total_h <- as.numeric(p$bar_height %||% 0.78)
  sub_h <- total_h / n_g
  xc <- as.numeric(p$x_cutoff %||% 1.301)

  d$t_idx <- n_t - match(d$term, terms) + 1
  d$g_idx <- match(ifelse(nzchar(d$group), d$group, g_order[1]), g_order)
  d$offset <- ((n_g - 1) / 2 - (d$g_idx - 1)) * sub_h
  d$y_pos <- d$t_idx + d$offset
  d$sig <- d$plot_x >= xc
  d$fill_col <- vapply(seq_len(nrow(d)), function(i) {
    gn <- g_order[d$g_idx[i]]
    if (d$sig[i]) g_cols[[gn]] else g_ns_cols[[gn]]
  }, "")
  d$txt_col <- ifelse(d$sig, "#111111", "#9A9A9A")
  xmax <- if (!is.null(p$xlim)) as.numeric(p$xlim[[2]]) else max(c(d$plot_x, 1)) * 1.15

  g <- ggplot(d) +
    geom_rect(aes(xmin = 0, xmax = plot_x, ymin = y_pos - sub_h * 0.47, ymax = y_pos + sub_h * 0.47), fill = d$fill_col)
  if (isTRUE(p$show_counts) && any(!is.na(d$count))) {
    dc <- d[!is.na(d$count), , drop = FALSE]
    g <- g + geom_text(data = dc, aes(x = plot_x + xmax * 0.015, y = y_pos, label = round(count)),
                       hjust = 0, colour = dc$txt_col, fontface = "bold",
                       size = .ts(as.numeric(p$label_size %||% 7.8) * 0.92), family = p$font_family %||% "Arial")
  }
  if (isTRUE(p$show_vline) && xc > 0) {
    g <- g + geom_vline(xintercept = xc, linetype = .eb_linetype(p$cutoff_linetype),
                        colour = p$cutoff_color %||% "#111111", linewidth = .lw(as.numeric(p$cutoff_width %||% 0.65)))
  }
  g <- g +
    scale_x_continuous(breaks = seq(0, xmax, by = as.numeric(p$x_tick_step %||% 5)), expand = c(0, 0)) +
    scale_y_continuous(breaks = seq_len(n_t), labels = rev(disp_terms), expand = c(0, 0)) +
    coord_cartesian(xlim = c(0, xmax * 1.05), ylim = c(0.4, n_t + 0.6), expand = FALSE, clip = "off") +
    labs(x = .eb_html(.eb_fill(p$xlab, ctx)), y = .eb_html(.eb_fill(p$ylab, ctx))) +
    .eb_base_theme(p) +
    theme(
      axis.text.y = element_markdown(size = as.numeric(p$label_size %||% 8.0), face = "bold", colour = "#3F3F3F", lineheight = 0.95),
      plot.margin = margin(6, 16, 4, 6)
    )

  if (!identical(p$legend, "none")) {
    leg_df <- data.frame(
      g = g_order,
      y = rev(seq_along(g_order)),
      c_ns = vapply(g_order, function(gn) g_ns_cols[[gn]], ""),
      c_sig = vapply(g_order, function(gn) g_cols[[gn]], ""),
      stringsAsFactors = FALSE
    )
    g_leg <- ggplot(leg_df) +
      geom_rect(aes(xmin = 0.05, xmax = 0.11, ymin = y - 0.35, ymax = y + 0.35), fill = leg_df$c_ns) +
      geom_rect(aes(xmin = 0.115, xmax = 0.175, ymin = y - 0.35, ymax = y + 0.35), fill = leg_df$c_sig) +
      geom_text(aes(x = 0.20, y = y, label = g), hjust = 0, fontface = "bold",
                size = .ts(as.numeric(p$legend_size %||% 7.6)), family = p$font_family %||% "Arial") +
      coord_cartesian(xlim = c(0, 1.6), ylim = c(0.3, length(g_order) + 0.7), expand = FALSE, clip = "off") +
      theme_void(base_family = p$font_family %||% "Arial")
    g <- patchwork::wrap_plots(g, g_leg, ncol = 1, heights = c(4.2, 0.9))
  }
  list(plot = g, labelled = terms)
}

.eb_category_strips <- function(d, p, ctx) {
  terms <- unique(d$term)
  term_cat <- setNames(vapply(terms, function(t) {
    r <- d[d$term == t, , drop = FALSE][1, ]
    if (nzchar(r$category)) r$category else if (nzchar(r$group)) r$group else "Signaling"
  }, ""), terms)

  g_order <- unique(c(unlist(p$group_order), unique(d$group[nzchar(d$group)])))
  if (!length(g_order)) g_order <- c("C3", "C6", "C10", "C16")
  g_cols <- p$group_colors %||% list()
  pal_g <- c(p$col_up %||% "#B85D00", p$col_down %||% "#00A838", p$col_mid %||% "#2EB5F0", "#F02E8A")
  for (i in seq_along(g_order)) if (is.null(g_cols[[g_order[i]]])) g_cols[[g_order[i]]] <- pal_g[(i - 1) %% length(pal_g) + 1]

  cat_cols <- p$category_colors %||% list()
  pal_c <- c("#EE0000", "#00B2BF", "#7A0080", "#C9A818", "#00A359")
  seen_cats <- unique(unname(term_cat))
  for (i in seq_along(seen_cats)) if (is.null(cat_cols[[seen_cats[i]]])) cat_cols[[seen_cats[i]]] <- pal_c[(i - 1) %% length(pal_c) + 1]

  tx <- function(v) ifelse(v <= 5.5, v, 5.8 + (v - 5.5) * 0.16)
  n_t <- length(terms)
  n_g <- length(g_order)
  total_h <- as.numeric(p$bar_height %||% 0.78)
  sub_h <- total_h / n_g

  d$t_idx <- n_t - match(d$term, terms) + 1
  d$g_idx <- match(ifelse(nzchar(d$group), d$group, g_order[1]), g_order)
  d$offset <- ((n_g - 1) / 2 - (d$g_idx - 1)) * sub_h
  d$y_pos <- d$t_idx + d$offset
  d$tx_val <- tx(d$plot_x)
  d$grp_fac <- factor(ifelse(nzchar(d$group), d$group, g_order[1]), levels = g_order)

  term_df <- data.frame(
    term = terms,
    y_idx = rev(seq_len(n_t)),
    cat = unname(term_cat),
    col = vapply(unname(term_cat), function(c) cat_cols[[c]], ""),
    stringsAsFactors = FALSE
  )
  cat_spans <- do.call(rbind, lapply(split(term_df, factor(term_df$cat, levels = seen_cats)), function(sub) {
    data.frame(cat = sub$cat[1], ymid = mean(range(sub$y_idx)), col = sub$col[1], stringsAsFactors = FALSE)
  }))

  x_left <- -16.5
  xmax <- 8.2
  g <- ggplot() +
    geom_rect(data = d, aes(xmin = 0, xmax = tx_val, ymin = y_pos - sub_h * 0.46, ymax = y_pos + sub_h * 0.46, fill = grp_fac)) +
    scale_fill_manual(values = unlist(g_cols[g_order]), name = NULL) +
    geom_segment(aes(x = 0, xend = xmax, y = 0.4, yend = 0.4), colour = "#111111", linewidth = .lw(0.85)) +
    geom_segment(aes(x = 0, xend = xmax, y = n_t + 0.6, yend = n_t + 0.6), colour = "#111111", linewidth = .lw(0.85)) +
    geom_segment(aes(x = 0, xend = 0, y = 0.4, yend = n_t + 0.6), colour = "#111111", linewidth = .lw(0.85)) +
    geom_segment(aes(x = xmax, xend = xmax, y = 0.4, yend = n_t + 0.6), colour = "#111111", linewidth = .lw(0.85)) +
    geom_text(data = term_df, aes(x = -0.25, y = y_idx, label = term), hjust = 1,
              colour = term_df$col, size = .ts(as.numeric(p$label_size %||% 8.0)), family = p$font_family %||% "Arial") +
    geom_label(data = cat_spans, aes(x = x_left + 0.2, y = ymid, label = cat), hjust = 0,
               fill = cat_spans$col, colour = "white", label.size = 0, label.r = unit(0, "pt"),
               size = .ts(as.numeric(p$label_size %||% 8.0)), lineheight = 0.95, family = p$font_family %||% "Arial") +
    annotate("richtext", x = xmax / 2, y = n_t + 0.95, label = .eb_html(.eb_fill(p$xlab, ctx)),
             fill = NA, label.colour = NA, size = .ts(as.numeric(p$axis_title_size %||% 9.8)), family = p$font_family %||% "Arial") +
    scale_x_continuous(limits = c(x_left, xmax), breaks = c(0.0, 2.5, 5.0, 6.52, 8.12), labels = c("0.0", "2.5", "5.0", "10", "20"), expand = c(0, 0)) +
    scale_y_continuous(limits = c(0.4, n_t + 1.35), expand = c(0, 0)) +
    theme_void(base_family = p$font_family %||% "Arial") +
    theme(
      axis.text.x = element_text(size = as.numeric(p$tick_size %||% 8.4), colour = "#111111", margin = margin(t = 3)),
      axis.ticks.x = element_line(colour = "#111111", linewidth = .lw(0.75)),
      axis.ticks.length.x = unit(3, "pt"),
      legend.position = if (identical(p$legend, "none")) "none" else c(0.92, 0.78),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 8.5)),
      legend.key.size = unit(8, "pt"),
      plot.margin = margin(6, 8, 8, 6)
    )
  list(plot = g, labelled = terms)
}

.eb_diverging <- function(d, p, ctx) {
  top_n <- as.integer(p$top_n_terms %||% 30)
  d <- utils::head(d, top_n)
  n <- nrow(d)
  d$y_idx <- rev(seq_len(n))
  d$disp <- ifelse(nzchar(d$label), d$label, d$term)
  d$bar_col <- ifelse(d$plot_x >= 0, p$col_up %||% "#990000", p$col_down %||% "#8FBFFF")
  bh <- as.numeric(p$bar_height %||% 0.80)
  xmin <- if (!is.null(p$xlim)) as.numeric(p$xlim[[1]]) else -max(abs(d$plot_x)) * 1.15
  xmax <- if (!is.null(p$xlim)) as.numeric(p$xlim[[2]]) else max(abs(d$plot_x)) * 1.15
  step <- as.numeric(p$x_tick_step %||% 2)

  xlab <- .eb_fill(p$xlab, ctx)
  sub <- .eb_fill(p$subtitle, ctx)
  full_xlab <- if (nzchar(sub)) paste0(.eb_html(xlab), "<br><br>", .eb_html(sub)) else .eb_html(xlab)

  g <- ggplot(d) +
    geom_rect(aes(xmin = pmin(0, plot_x), xmax = pmax(0, plot_x), ymin = y_idx - bh / 2, ymax = y_idx + bh / 2), fill = d$bar_col) +
    scale_x_continuous(limits = c(xmin, xmax), breaks = seq(ceiling(xmin / step) * step, xmax, by = step), expand = c(0, 0)) +
    scale_y_continuous(breaks = d$y_idx, labels = vapply(d$disp, .eb_html, ""), limits = c(0.35, n + 0.85), expand = c(0, 0)) +
    labs(x = full_xlab, y = NULL) +
    .eb_base_theme(p)
  if (nzchar(p$title %||% "")) {
    g <- g + annotate("text", x = 0, y = n + 0.62, label = .eb_fill(p$title, ctx),
                      size = .ts(as.numeric(p$title_size %||% 10.5)), family = p$font_family %||% "Arial")
  }
  list(plot = g, labelled = d$term)
}

.eb_diverging_spine <- function(d, p, ctx) {
  top_n <- as.integer(p$top_n_terms %||% 30)
  d <- utils::head(d, top_n)
  n <- nrow(d)
  d$y_idx <- rev(seq_len(n))
  d$disp <- ifelse(nzchar(d$label), d$label, d$term)
  d$bar_col <- ifelse(d$plot_x >= 0, p$col_up %||% "#4C78B8", p$col_down %||% "#4C78B8")
  bh <- as.numeric(p$bar_height %||% 0.78)
  xmin <- if (!is.null(p$xlim)) as.numeric(p$xlim[[1]]) else min(c(d$plot_x, -1)) * 1.18
  xmax <- if (!is.null(p$xlim)) as.numeric(p$xlim[[2]]) else max(c(d$plot_x, 1)) * 1.12
  step <- as.numeric(p$x_tick_step %||% 10)

  g <- ggplot(d) +
    geom_rect(aes(xmin = pmin(0, plot_x), xmax = pmax(0, plot_x), ymin = y_idx - bh / 2, ymax = y_idx + bh / 2),
              fill = d$bar_col, colour = p$bar_edge_color %||% "#111111", linewidth = .lw(as.numeric(p$bar_edge_width %||% 0.65))) +
    geom_vline(xintercept = 0, colour = "#111111", linewidth = .lw(as.numeric(p$axis_line_width %||% 0.65))) +
    scale_x_continuous(limits = c(xmin, xmax), breaks = seq(ceiling(xmin / step) * step, xmax, by = step), expand = c(0, 0)) +
    scale_y_continuous(breaks = d$y_idx, labels = vapply(d$disp, .eb_html, ""), limits = c(0.35, n + 0.65), expand = c(0, 0)) +
    labs(
      x = .eb_html(.eb_fill(p$xlab, ctx)),
      y = NULL,
      title = if (nzchar(p$title %||% "")) .eb_html(.eb_fill(p$title, ctx)) else NULL
    ) +
    .eb_base_theme(p)
  list(plot = g, labelled = d$term)
}

plot_enrichment_bar <- function(d, template_id, params = list(), demo = FALSE) {
  tid <- resolve_template_id(template_id)
  p <- resolve_params(tid, params, demo)
  d <- classify_enrichment_bar(d, p)
  counts <- .eb_counts(d)
  ctx <- .eb_ctx(counts, p)
  layout <- p$layout %||% "single"
  warn <- character(0)
  why <- .eb_layout_ok(d, p)
  if (nzchar(why)) {
    warn <- paste0(why, "；已自动降级为通用单面板富集条形图。")
    layout <- if (any(d$plot_x < 0)) "diverging" else "single"
    p$layout <- layout
  }
  r <- switch(
    layout,
    cluster_bands = .eb_cluster_bands(d, p, ctx),
    gradient_bar = .eb_gradient_bar(d, p, ctx),
    grouped_bar = .eb_grouped_bar(d, p, ctx),
    stacked_panels = .eb_stacked_panels(d, p, ctx),
    inline_facet = .eb_inline_facet(d, p, ctx),
    grouped_counts = .eb_grouped_counts(d, p, ctx),
    category_strips = .eb_category_strips(d, p, ctx),
    diverging = .eb_diverging(d, p, ctx),
    diverging_spine = .eb_diverging_spine(d, p, ctx),
    .eb_single(d, p, ctx)
  )
  list(
    plot = r$plot,
    template_id = tid,
    layout = layout,
    counts = counts,
    labelled = r$labelled,
    warnings = warn,
    width = as.numeric(p$width),
    height = as.numeric(p$height),
    params = p
  )
}

save_enrichment_bar <- function(res, path, dpi = 300) {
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
  opt <- list(template = "enrichment_bar_105687", out = "enrichment_bar.pdf", dpi = "300", demo = FALSE)
  i <- 1
  while (i <= length(args)) {
    a <- sub("^--", "", args[i])
    if (a == "demo") { opt$demo <- TRUE; i <- i + 1; next }
    if (a == "list") { print(enrichment_bar_templates(), row.names = FALSE); quit(status = 0) }
    if (a == "output") a <- "out"
    opt[[gsub("-", "_", a)]] <- args[i + 1]; i <- i + 2
  }
  if (is.null(opt$input)) stop("--input is required")
  params <- if (!is.null(opt$params)) jsonlite::fromJSON(if (file.exists(opt$params)) paste(readLines(opt$params, warn = FALSE), collapse = "\n") else opt$params, simplifyVector = FALSE) else list()
  design <- if (!is.null(opt$n1) && !is.null(opt$n2)) list(n_group1 = as.integer(opt$n1), n_group2 = as.integer(opt$n2)) else NULL
  dat <- tryCatch(
    load_enrichment_bar_data(opt$input, opt$col_term, opt$col_x, opt$col_p, opt$x_kind, design),
    error = function(e) { message(conditionMessage(e)); quit(status = 2) }
  )
  for (w in dat$diag$warnings) message("WARNING: ", w)
  res <- plot_enrichment_bar(dat$data, opt$template, params, demo = isTRUE(opt$demo))
  for (w in res$warnings) message("WARNING: ", w)
  save_enrichment_bar(res, opt$out, dpi = as.integer(opt$dpi))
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
