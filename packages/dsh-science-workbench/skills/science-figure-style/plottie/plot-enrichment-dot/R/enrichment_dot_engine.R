#!/usr/bin/env Rscript
# =============================================================================
# ds-science publication enrichment dot / bubble engine (R / ggplot2) — spec v2.0.0
# -----------------------------------------------------------------------------
# Single source of truth: ../spec/templates.json + ../spec/column_aliases.json
# (shared with ../python/enrichment_dot_engine.py; same loader rules, same
#  parameters, same units: width/height in inches, fonts in pt, size_min /
#  size_max = point diameter in pt).
#
# Public API
#   dat <- load_enrichment_dot_data(path_or_text, col_term=NULL, col_x=NULL,
#            col_color=NULL, col_size=NULL, col_category=NULL, col_cluster=NULL,
#            design=NULL)                                      # list(data=, diag=)
#   res <- plot_enrichment_dot(dat$data, "enrichment_dot_61257", params=list(), demo=FALSE)
#   save_enrichment_dot(res, "fig.pdf")   # pdf (cairo_pdf) / png (ragg) / svg
#   enrichment_dot_templates()            # data.frame of the 10 templates
#
# CLI: Rscript enrichment_dot_engine.R --input enrichGO.tsv --template enrichment_dot_61257 --out fig.pdf [--demo]
# =============================================================================
suppressWarnings(suppressPackageStartupMessages({
  library(ggplot2)
  library(ggrepel)
  library(ggtext)
  library(jsonlite)
  library(patchwork)
}))

if (!isTRUE(l10n_info()[["UTF-8"]])) {
  for (loc in c("en_US.UTF-8", "C.UTF-8", "zh_CN.UTF-8")) {
    if (nzchar(suppressWarnings(Sys.setlocale("LC_CTYPE", loc)))) break
  }
}

.edot_find_dir <- function() {
  o <- getOption("enrichment_dot.skill_dir")
  if (!is.null(o)) return(o)
  e <- Sys.getenv("ENRICHMENT_DOT_SKILL_DIR")
  if (nzchar(e)) return(e)
  for (i in rev(seq_len(sys.nframe()))) {
    of <- sys.frame(i)$ofile
    if (!is.null(of)) return(normalizePath(file.path(dirname(of), ".."), mustWork = FALSE))
  }
  f <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  if (length(f)) return(normalizePath(file.path(dirname(f[1]), ".."), mustWork = FALSE))
  getwd()
}
.EDOT_DIR <- .edot_find_dir()
if (!exists(".EDOT_SPEC", inherits = FALSE)) .EDOT_SPEC <- NULL
if (!exists(".EDOT_ALIASES", inherits = FALSE)) .EDOT_ALIASES <- NULL

enrichment_dot_spec <- function() {
  if (is.null(.EDOT_SPEC)) {
    .EDOT_SPEC <<- jsonlite::fromJSON(file.path(.EDOT_DIR, "spec", "templates.json"), simplifyVector = FALSE)
  }
  .EDOT_SPEC
}
enrichment_dot_aliases <- function() {
  if (is.null(.EDOT_ALIASES)) {
    .EDOT_ALIASES <<- jsonlite::fromJSON(file.path(.EDOT_DIR, "spec", "column_aliases.json"), simplifyVector = FALSE)
  }
  .EDOT_ALIASES
}

`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a
.PT <- ggplot2::.pt                      # 2.845 (mm -> pt for text)
.size_pt <- function(d) d / (0.75 * .PT)  # point diameter (pt) -> ggplot size
.lw <- function(pt) pt / (.PT * 0.75)     # line width (pt) -> ggplot linewidth
.ts <- function(pt) pt / .PT              # font size (pt) -> geom_text size

enrichment_dot_templates <- function() {
  tt <- enrichment_dot_spec()$templates
  df <- data.frame(
    rank = vapply(tt, function(t) as.integer(t$rank), 1L),
    id = vapply(tt, function(t) t$id, ""),
    plot_id = vapply(tt, function(t) as.integer(t$plot_id), 1L),
    likes = vapply(tt, function(t) as.integer(t$likes), 1L),
    views = vapply(tt, function(t) as.integer(t$views %||% 0L), 1L),
    journal = vapply(tt, function(t) t$journal, ""),
    year = vapply(tt, function(t) as.integer(t$year), 1L),
    name = vapply(tt, function(t) t$name, ""),
    stringsAsFactors = FALSE
  )
  df[order(df$rank), ]
}

resolve_template_id <- function(id) {
  for (t in enrichment_dot_spec()$templates) {
    if (identical(id, t$id) || id %in% unlist(t$legacy_ids)) return(t$id)
  }
  stop(sprintf("未知模板 / unknown template: '%s'", id))
}

get_template <- function(id) {
  id <- resolve_template_id(id)
  Filter(function(t) t$id == id, enrichment_dot_spec()$templates)[[1]]
}

.text_keys <- c("title", "xlab", "ylab", "footnote", "cbar_title", "size_title")
resolve_params <- function(id, params = NULL, demo = FALSE) {
  tpl <- get_template(id)
  p <- enrichment_dot_spec()$defaults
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
# DataContract loader & fraction parser (same rules as python/enrichment_dot_engine.py)
# -----------------------------------------------------------------------------
.ed_norm <- function(s) gsub("[^a-z0-9]", "", tolower(s %||% ""))

parse_ratio_or_float <- function(val) {
  if (is.null(val) || length(val) == 0) return(list(val = NA_real_, num = NA_real_, den = NA_real_))
  if (is.numeric(val)) {
    v <- as.numeric(val[1])
    if (!is.finite(v)) return(list(val = NA_real_, num = NA_real_, den = NA_real_))
    return(list(val = v, num = NA_real_, den = NA_real_))
  }
  s <- trimws(as.character(val[1]))
  if (!nzchar(s)) return(list(val = NA_real_, num = NA_real_, den = NA_real_))
  if (grepl("/", s, fixed = TRUE)) {
    parts <- strsplit(s, "/", fixed = TRUE)[[1]]
    if (length(parts) >= 2) {
      num <- suppressWarnings(as.numeric(trimws(parts[1])))
      den <- suppressWarnings(as.numeric(trimws(parts[2])))
      if (is.finite(num) && is.finite(den) && den > 0) {
        return(list(val = num / den, num = num, den = den))
      }
    }
  }
  v <- suppressWarnings(as.numeric(s))
  if (!is.finite(v)) return(list(val = NA_real_, num = NA_real_, den = NA_real_))
  list(val = v, num = NA_real_, den = NA_real_)
}

.ed_read_table <- function(source) {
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

.ed_match_exact <- function(headers, aliases, exclude) {
  cand <- setdiff(headers, exclude)
  nm <- .ed_norm(cand)
  for (a in unlist(aliases)) {
    hit <- which(nm == .ed_norm(a))
    if (length(hit)) return(cand[hit[1]])
  }
  NULL
}

.ed_map_columns <- function(headers, body, col_term = NULL, col_x = NULL, col_color = NULL,
                            col_size = NULL, col_category = NULL, col_cluster = NULL) {
  al <- enrichment_dot_aliases()
  for (nm in c("col_term", "col_x", "col_color", "col_size", "col_category", "col_cluster")) {
    v <- get(nm)
    if (!is.null(v) && nzchar(v) && !(v %in% headers)) {
      stop(sprintf("DataContractError: %s='%s' 不在表头中。可用列：%s", nm, v, paste(headers, collapse = ", ")))
    }
  }
  used <- character(0)
  warn <- character(0)

  # 1. term
  cterm <- if (!is.null(col_term) && nzchar(col_term)) col_term else .ed_match_exact(headers, al$term, used)
  if (is.null(cterm) && "" %in% headers) cterm <- ""
  if (is.null(cterm)) {
    stop(paste0("DataContractError: 找不到通路/特征名称列 (term)。支持的列名示例：Description / Term / term_name / pathway / features.plot / gene / ID。",
                "当前表头：", paste(headers, collapse = ", "), "。请在 col_term 中手动指定。"))
  }
  used <- c(used, cterm)

  # 2. x_val
  all_color_aliases <- c(unlist(al$color_p_adj), unlist(al$color_neglog10), unlist(al$color_score), unlist(al$color_p_raw))
  x_kind <- "quantitative"
  if (!is.null(col_x) && nzchar(col_x)) {
    cx <- col_x
    if (.ed_norm(cx) %in% .ed_norm(unlist(al$x_categorical))) x_kind <- "categorical"
  } else {
    cx_quant <- .ed_match_exact(headers, al$x_quantitative, used)
    cx_cat <- .ed_match_exact(headers, al$x_categorical, used)
    if (!is.null(cx_quant)) {
      rem_color <- .ed_match_exact(headers, all_color_aliases, c(used, cx_quant))
      if (is.null(rem_color) && !is.null(cx_cat)) {
        cx <- cx_cat
        x_kind <- "categorical"
      } else {
        cx <- cx_quant
      }
    } else {
      cx <- cx_cat
      if (!is.null(cx)) x_kind <- "categorical"
    }
  }
  if (is.null(cx)) {
    stop(paste0("DataContractError: 找不到富集度或分组横轴列 (x_val)。支持的列名示例：GeneRatio / RichFactor / FoldEnrichment / enrichment_ratio / NES / log2OR / ",
                "Cluster / cell_type / id。当前表头：", paste(headers, collapse = ", "), "。请在 col_x 中手动指定。"))
  }
  used <- c(used, cx)

  # 3. color_val
  color_kind <- "score"
  ccolor <- if (!is.null(col_color) && nzchar(col_color)) col_color else NULL
  if (!is.null(ccolor)) {
    nc <- .ed_norm(ccolor)
    if (nc %in% .ed_norm(unlist(al$color_p_adj))) color_kind <- "p_adj"
    else if (nc %in% .ed_norm(unlist(al$color_neglog10))) color_kind <- "neglog10"
    else if (nc %in% .ed_norm(unlist(al$color_p_raw))) color_kind <- "p_raw"
  } else {
    for (pair in list(list(al$color_p_adj, "p_adj"), list(al$color_neglog10, "neglog10"),
                      list(al$color_score, "score"), list(al$color_p_raw, "p_raw"))) {
      ccolor <- .ed_match_exact(headers, pair[[1]], used)
      if (!is.null(ccolor)) { color_kind <- pair[[2]]; break }
    }
  }
  if (is.null(ccolor)) {
    stop(paste0("DataContractError: 找不到显著性或颜色映射列 (color_val)。支持：p.adjust / padj / FDR / qvalue / avg.exp.scaled / NES / pvalue。",
                "当前表头：", paste(headers, collapse = ", "), "。请在 col_color 中手动指定。"))
  }
  used <- c(used, ccolor)
  if (identical(color_kind, "p_raw")) {
    warn <- c(warn, sprintf("使用的是未校正原始 P 值列 '%s'（未见 p.adjust / FDR / qvalue 多重检验校正列）。富集分析涉及大量通路多重比较，发表时强烈建议使用 BH/FDR 校正后的显著性指标。", ccolor))
  }

  # 4. size_val
  csize <- if (!is.null(col_size) && nzchar(col_size)) col_size else .ed_match_exact(headers, al$size_val, used)
  if (is.null(csize) && .ed_norm(cx) %in% c("generatio", "overlap", "richfactor")) csize <- cx
  if (is.null(csize)) {
    stop(paste0("DataContractError: 找不到气泡大小映射列 (size_val)。支持：Count / gene_count / intersection_size / pct.exp / size / SetSize。",
                "当前表头：", paste(headers, collapse = ", "), "。请在 col_size 中手动指定。"))
  }
  used <- c(used, csize)

  # 5. optional columns
  optional <- list()
  if (!is.null(col_category) && nzchar(col_category)) {
    optional$category <- col_category; used <- c(used, col_category)
  } else {
    ccat <- .ed_match_exact(headers, al$optional$category, used)
    if (!is.null(ccat)) { optional$category <- ccat; used <- c(used, ccat) }
  }
  if (!is.null(col_cluster) && nzchar(col_cluster)) {
    optional$cluster <- col_cluster; used <- c(used, col_cluster)
  } else {
    ccl <- .ed_match_exact(headers, al$optional$cluster, used)
    if (!is.null(ccl)) {
      optional$cluster <- ccl; used <- c(used, ccl)
    } else if (identical(x_kind, "categorical")) {
      optional$cluster <- cx
    }
  }
  for (key in c("panel_col", "label", "highlight")) {
    c0 <- .ed_match_exact(headers, al$optional[[key]], used)
    if (!is.null(c0)) optional[[key]] <- c0
  }

  list(term = cterm, x_val = cx, x_kind = x_kind, color_val = ccolor, color_kind = color_kind,
       size_val = csize, optional = optional, warnings = warn)
}

design_guardrail <- function(design = NULL, color_kind = NULL, inferred_gene_count = NULL) {
  msgs <- character(0)
  level <- "ok"
  order_map <- c(ok = 0L, unknown = 1L, caution = 2L, block = 3L)
  bump <- function(new_lvl) {
    if (order_map[[new_lvl]] > order_map[[level]]) level <<- new_lvl
  }
  d <- design %||% list()

  # 1. Sample size check
  if (!is.null(d$n_group1) && !is.null(d$n_group2)) {
    n1 <- suppressWarnings(as.integer(d$n_group1))
    n2 <- suppressWarnings(as.integer(d$n_group2))
    if (!is.na(n1) && !is.na(n2) && n1 > 0 && n2 > 0) {
      if (min(n1, n2) < 2) {
        bump("block")
        msgs <- c(msgs, sprintf("⛔ 上游差异设计为 %d vs %d（1 vs 1 无生物学重复）：组内方差无法估计，由此派生的 DEG 富集 P 值在统计上不可靠，建议改用全基因排序 GSEA Explorative 模式并在图注中声明。", n1, n2))
      } else if (min(n1, n2) < 3) {
        bump("caution")
        msgs <- c(msgs, sprintf("⚠️ 上游设计为 %d vs %d（每组仅 2 个生物学重复）：差异基因检出功效较低，富集通路可能遗漏真实信号。", n1, n2))
      } else if (isTRUE(d$paired)) {
        msgs <- c(msgs, "配对实验设计：请确认上游差异分析模型已纳入配对协变量。")
      }
    }
  }

  # 2. Gene list size < 5 check
  gl_raw <- d$gene_list_size %||% d$n_genes %||% d$query_size
  gl_val <- if (!is.null(gl_raw)) suppressWarnings(as.numeric(gl_raw)) else suppressWarnings(as.numeric(inferred_gene_count %||% NA_real_))
  if (is.finite(gl_val) && gl_val > 0 && gl_val < 5) {
    bump("caution")
    msgs <- c(msgs, sprintf("⚠️ 输入前景基因集过小（gene list size = %d < 5）：超几何检验 / Fisher 精确检验在 < 5 个基因时极易受单基因偶然重叠影响，建议放宽差异阈值或改用全转录组 GSEA。", as.integer(gl_val)))
  }

  # 3. Raw p-value check
  use_raw <- isTRUE(d$use_raw_p) || identical(tolower(as.character(d$p_adjust_method %||% "")), "none") || identical(color_kind, "p_raw")
  if (use_raw) {
    bump("caution")
    msgs <- c(msgs, "⚠️ 当前使用未校正原始 P 值（raw pvalue）而非多重检验校正值（p.adjust / FDR / qvalue）：GO/KEGG 常同时检验上千条通路，未校正 P 值会导致高假阳性率。")
  }

  list(level = level, messages = msgs)
}

load_enrichment_dot_data <- function(source, col_term = NULL, col_x = NULL, col_color = NULL,
                                     col_size = NULL, col_category = NULL, col_cluster = NULL,
                                     design = NULL) {
  tb <- .ed_read_table(source)
  headers <- tb$headers; body <- tb$body
  m <- .ed_map_columns(headers, body, col_term, col_x, col_color, col_size, col_category, col_cluster)
  warn <- m$warnings
  opt <- m$optional

  col_vec <- function(name) {
    if (is.null(name)) return(rep("", nrow(body)))
    i <- which(headers == name)[1]
    if (is.na(i) || i > ncol(body)) return(rep("", nrow(body)))
    trimws(as.character(body[[i]]))
  }

  term_col <- col_vec(m$term)
  term_col[!nzchar(term_col)] <- paste0("Term_", which(!nzchar(term_col)))
  x_raw <- col_vec(m$x_val)
  c_raw <- col_vec(m$color_val)
  s_raw <- col_vec(m$size_val)

  c_parsed <- lapply(c_raw, parse_ratio_or_float)
  s_parsed <- lapply(s_raw, parse_ratio_or_float)
  x_parsed <- lapply(x_raw, parse_ratio_or_float)

  c_val <- vapply(c_parsed, function(z) z$val, 0.0)
  s_val <- vapply(s_parsed, function(z) z$val, 0.0)
  s_num <- vapply(s_parsed, function(z) z$num, 0.0)
  x_num <- vapply(x_parsed, function(z) z$val, 0.0)
  x_num_part <- vapply(x_parsed, function(z) z$num, 0.0)
  x_den_part <- vapply(x_parsed, function(z) z$den, 0.0)

  if (identical(.ed_norm(m$size_val), "overlap")) {
    has_num <- is.finite(s_num)
    s_val[has_num] <- s_num[has_num]
  }

  ok <- is.finite(c_val) & is.finite(s_val)
  if (identical(m$x_kind, "quantitative") && is.null(opt$cluster)) {
    ok <- ok & is.finite(x_num)
  }
  dropped <- sum(!ok)
  if (dropped > 0) warn <- c(warn, sprintf("已过滤 %d 行缺失/非数值记录（c_val/size_val/x_val 为 NA）。", dropped))
  if (!any(ok)) stop("DataContractError: 过滤缺失值后没有剩余有效富集记录。")

  cl_col <- if (!is.null(opt$cluster)) col_vec(opt$cluster) else ifelse(!is.finite(x_num), x_raw, "")
  cat_col <- col_vec(opt$category)
  pcol_col <- col_vec(opt$panel_col)

  c_ok <- c_val[ok]
  if (m$color_kind %in% c("p_adj", "p_raw")) {
    pv <- pmax(pmin(c_ok, 1.0), 1e-300)
    neg_log10_p <- -log10(pv)
  } else if (identical(m$color_kind, "neglog10")) {
    neg_log10_p <- abs(c_ok)
    pv <- 10^(-pmin(neg_log10_p, 300.0))
  } else {
    pv <- c_ok
    neg_log10_p <- c_ok
  }

  df <- data.frame(
    term = term_col[ok],
    x_raw = x_raw[ok],
    x_num = ifelse(is.finite(x_num[ok]), x_num[ok], 0.0),
    color_val = c_ok,
    p_val = pv,
    neg_log10_p = neg_log10_p,
    size_val = s_val[ok],
    cluster = cl_col[ok],
    category = cat_col[ok],
    panel_col = pcol_col[ok],
    stringsAsFactors = FALSE
  )

  dens <- x_den_part[is.finite(x_den_part)]
  cnts <- c(x_num_part[is.finite(x_num_part)],
            if (.ed_norm(m$size_val) %in% c("count", "genecount", "intersectionsize", "ngenes", "size")) s_val[ok] else numeric(0))
  inferred_gl <- if (length(dens)) stats::median(dens) else if (length(cnts)) max(cnts) else NULL
  dg <- design_guardrail(design, color_kind = m$color_kind, inferred_gene_count = inferred_gl)
  for (msg in dg$messages) {
    if (!(msg %in% warn)) warn <- c(warn, msg)
  }

  diag <- list(
    n_rows = nrow(df),
    n_dropped = dropped,
    n_terms = length(unique(df$term)),
    n_clusters = length(unique(df$cluster[nzchar(df$cluster)])),
    mapped_columns = list(term = m$term, x_val = m$x_val, x_kind = m$x_kind,
                          color_val = m$color_val, color_kind = m$color_kind,
                          size_val = m$size_val, optional = opt),
    warnings = warn,
    design_check = dg
  )
  list(data = df, diag = diag)
}

# -----------------------------------------------------------------------------
# Helpers for palettes, sizing, markup, and layouts
# -----------------------------------------------------------------------------
.ed_plain <- function(s) {
  if (is.null(s) || !length(s)) return("")
  s <- as.character(s)
  s <- gsub("\\*([^*]+)\\*", "\\1", s)
  s <- gsub("_\\{([^}]+)\\}", "\\1", s)
  s <- gsub("\\^\\{([^}]+)\\}", "\\1", s)
  s
}

.ed_fill <- function(tpl_str, ctx) {
  s <- tpl_str %||% ""
  for (k in names(ctx)) s <- gsub(paste0("{", k, "}"), as.character(ctx[[k]]), s, fixed = TRUE)
  s
}

.ed_palette_stops <- function(p) {
  cols <- unlist(p$cmap_colors)
  if (length(cols) < 2) {
    cols <- c(p$col_low %||% "#2166AC", p$col_mid %||% "#F7F7F7", p$col_high %||% "#B2182B")
  }
  cols
}

.ed_map_diam <- function(vals, p, v_ref_min = NULL, v_ref_max = NULL) {
  dmin <- as.numeric(p$size_min %||% p$dot_min_pt %||% 2.0)
  dmax <- as.numeric(p$size_max %||% p$dot_max_pt %||% 12.0)
  brks <- unlist(p$size_breaks)
  vmin <- if (!is.null(v_ref_min)) as.numeric(v_ref_min) else if (length(brks)) min(c(vals, brks), na.rm = TRUE) else min(vals, na.rm = TRUE)
  vmax <- if (!is.null(v_ref_max)) as.numeric(v_ref_max) else if (length(brks)) max(c(vals, brks), na.rm = TRUE) else max(vals, na.rm = TRUE)
  if (!is.finite(vmax) || !is.finite(vmin) || vmax <= vmin) return(rep((dmin + dmax) * 0.5, length(vals)))
  t01 <- pmin(pmax((vals - vmin) / (vmax - vmin), 0.0), 1.0)
  if (isTRUE(p$size_invert)) t01 <- 1.0 - t01
  dmin + (dmax - dmin) * sqrt(t01)
}

.ed_counts <- function(d, p = list()) {
  pcut <- as.numeric(p$p_cutoff %||% 0.05)
  list(
    n_total = nrow(d),
    n_dots = nrow(d),
    n_terms = length(unique(d$term)),
    n_clusters = length(unique(d$cluster[nzchar(d$cluster)])),
    n_categories = length(unique(d$category[nzchar(d$category)])),
    n_sig = sum(d$p_val <= pcut, na.rm = TRUE)
  )
}

.ed_layout_ok <- function(d, p) {
  lay <- p$layout %||% "matrix"
  if (identical(lay, "continuous_x")) return("")
  cl <- unique(d$cluster[nzchar(d$cluster)])
  if (length(cl) == 0) {
    return("该模板的多组矩阵版式需要 cluster 列（多组/多细胞群比较）")
  }
  ""
}

.ed_base_theme <- function(p, top_x = FALSE) {
  ff <- p$font_family %||% "Arial"
  ts <- as.numeric(p$tick_size %||% 7.5)
  ats <- as.numeric(p$axis_title_size %||% 8.5)
  tls <- as.numeric(p$title_size %||% 10.0)
  ls <- as.numeric(p$legend_size %||% 7.5)
  xang <- as.numeric(p$x_tick_angle %||% 45)
  xhj <- if (xang == 0) 0.5 else if (top_x) 0 else 1
  xvj <- if (xang == 0) 0.5 else if (xang >= 75) 0.5 else if (top_x) 0 else 1
  fr <- p$frame %||% "box"
  fcol <- p$frame_color %||% "#222222"
  alw <- .lw(as.numeric(p$axis_line_width %||% 0.8))
  grid_on <- isTRUE(p$grid)

  theme_minimal(base_family = ff, base_size = ts) +
    theme(
      plot.background = element_rect(fill = "white", colour = NA),
      panel.background = element_rect(fill = "white", colour = NA),
      panel.border = if (identical(fr, "box")) element_rect(fill = NA, colour = fcol, linewidth = alw) else element_blank(),
      axis.line = if (identical(fr, "classic")) element_line(colour = fcol, linewidth = alw) else element_blank(),
      panel.grid.major = if (grid_on) element_line(colour = "#E5E5E5", linewidth = .lw(0.5)) else element_blank(),
      panel.grid.minor = element_blank(),
      axis.ticks = element_line(colour = fcol, linewidth = alw * 0.8),
      axis.ticks.length = unit(2.8, "pt"),
      axis.text.x = element_text(size = ts, colour = "#111111", angle = xang, hjust = xhj, vjust = xvj,
                                 face = if (isTRUE(p$x_italic)) "italic" else "plain"),
      axis.text.x.top = element_text(size = ts, colour = "#111111", angle = xang, hjust = if (xang > 0) 0 else 0.5, vjust = 0,
                                     face = if (isTRUE(p$x_italic)) "italic" else "plain"),
      axis.text.y = element_text(size = ts, colour = p$y_tick_color %||% "#111111",
                                 face = if (isTRUE(p$y_italic)) "italic" else "plain"),
      axis.title.x = element_text(size = ats, colour = "#111111", face = if (isTRUE(p$axis_title_bold)) "bold" else "plain"),
      axis.title.y = element_text(size = ats, colour = "#111111", face = if (isTRUE(p$axis_title_bold)) "bold" else "plain"),
      plot.title = element_text(size = tls, colour = p$title_color %||% "#111111", hjust = 0.5,
                                face = if (isTRUE(p$title_bold)) "bold" else "plain"),
      legend.title = element_text(size = ls, colour = "#111111"),
      legend.text = element_text(size = ls * 0.92, colour = "#222222"),
      legend.key = element_blank(),
      legend.background = element_blank()
    )
}

# -----------------------------------------------------------------------------
# 6 Layout Renderers
# -----------------------------------------------------------------------------
.ed_render_matrix <- function(d, p, ctx) {
  terms <- unique(d$term)
  max_t <- as.integer(p$top_n_terms %||% 50L)
  if (max_t > 0 && length(terms) > max_t) {
    terms <- terms[seq_len(max_t)]
    d <- d[d$term %in% terms, , drop = FALSE]
  }
  clusters <- unique(d$cluster[nzchar(d$cluster)])
  if (!is.null(p$cluster_order)) {
    ord_c <- intersect(unlist(p$cluster_order), clusters)
    clusters <- c(ord_c, setdiff(clusters, ord_c))
  }
  if (!length(clusters)) clusters <- unique(d$x_raw)

  d$xi <- match(ifelse(nzchar(d$cluster), d$cluster, d$x_raw), clusters)
  d$yi <- match(d$term, terms)
  svals <- if (isTRUE(p$size_from_x)) ifelse(d$x_num > 0, d$x_num, d$size_val) else d$size_val

  brks <- unlist(p$size_breaks %||% as.list(round(stats::quantile(svals, probs = c(0.25, 0.5, 0.75, 0.95), na.rm = TRUE), 2)))
  v_lo <- min(c(svals, brks), na.rm = TRUE)
  v_hi <- max(c(svals, brks), na.rm = TRUE)
  d$diam <- .ed_map_diam(svals, p, v_lo, v_hi)

  vmin <- if (!is.null(p$vmin)) as.numeric(p$vmin) else min(d$color_val, na.rm = TRUE)
  vmax <- if (!is.null(p$vmax)) as.numeric(p$vmax) else max(d$color_val, na.rm = TRUE)
  if (!is.finite(vmax) || vmax <= vmin) vmax <- vmin + 1.0

  top_x <- identical(p$x_axis_pos %||% "bottom", "top")
  pos_x <- if (top_x) "top" else "bottom"
  cols <- .ed_palette_stops(p)
  ew <- as.numeric(p$point_edge_width %||% 0.0)
  has_edge <- !is.null(p$point_edge_color) && nzchar(p$point_edge_color) && ew > 0

  g <- ggplot(d, aes(x = xi, y = yi))
  for (mb in (p$row_module_boxes %||% list())) {
    r0 <- as.numeric(mb$start_idx) + 1 - 0.45
    r1 <- as.numeric(mb$end_idx) + 1 + 0.45
    g <- g + annotate("rect", xmin = 0.52, xmax = length(clusters) + 0.48, ymin = r0, ymax = r1,
                      fill = NA, colour = "#111111", linetype = "dashed", linewidth = .lw(0.85))
  }

  b_diams <- .ed_map_diam(brks, p, v_lo, v_hi)
  all_d <- c(d$diam, b_diams)
  if (has_edge) {
    g <- g + geom_point(aes(fill = color_val, size = diam), shape = 21,
                        colour = p$point_edge_color, stroke = .lw(ew),
                        alpha = as.numeric(p$point_alpha %||% 1.0)) +
      scale_fill_gradientn(colours = cols, limits = c(vmin, vmax), oob = scales::squish,
                           name = .ed_plain(p$cbar_title %||% "p.adjust"))
  } else {
    g <- g + geom_point(aes(colour = color_val, size = diam), shape = 16, stroke = 0,
                        alpha = as.numeric(p$point_alpha %||% 1.0)) +
      scale_colour_gradientn(colours = cols, limits = c(vmin, vmax), oob = scales::squish,
                             name = .ed_plain(p$cbar_title %||% "p.adjust"))
  }
  g <- g +
    scale_size_continuous(range = c(.size_pt(min(all_d)), .size_pt(max(all_d))),
                          limits = c(min(all_d), max(all_d)),
                          breaks = b_diams, labels = as.character(brks),
                          name = .ed_plain(p$size_title %||% "Count")) +
    scale_x_continuous(breaks = seq_along(clusters), labels = .ed_plain(clusters), position = pos_x,
                       limits = c(0.4, length(clusters) + 0.6), expand = c(0, 0)) +
    scale_y_reverse(breaks = seq_along(terms), labels = .ed_plain(terms),
                    limits = c(length(terms) + 0.6, 0.4), expand = c(0, 0)) +
    labs(x = if (nzchar(p$xlab %||% "")) .ed_plain(.ed_fill(p$xlab, ctx)) else NULL,
         y = if (nzchar(p$ylab %||% "")) .ed_plain(.ed_fill(p$ylab, ctx)) else NULL,
         title = if (nzchar(p$title %||% "")) .ed_plain(.ed_fill(p$title, ctx)) else NULL) +
    .ed_base_theme(p, top_x = top_x) +
    theme(legend.position = if (identical(p$legend %||% "right", "bottom")) "bottom" else "right")

  if (!is.null(p$right_strip)) {
    rs <- p$right_strip
    pal <- unlist(rs$palette %||% list())
    t_cat <- setNames(d$category, d$term)
    cats <- vapply(terms, function(t) t_cat[[t]] %||% "", "")
    sdf <- data.frame(yi = seq_along(terms), cat = factor(cats, levels = unique(c(unlist(rs$legend_order), unique(cats)))), stringsAsFactors = FALSE)
    gs <- ggplot(sdf, aes(x = 1, y = yi, fill = cat)) +
      geom_tile(width = 0.95, height = 1.0) +
      scale_fill_manual(values = pal, name = rs$title %||% "GO term") +
      scale_y_reverse(limits = c(length(terms) + 0.6, 0.4), expand = c(0, 0)) +
      scale_x_continuous(expand = c(0, 0)) +
      theme_void(base_family = p$font_family %||% "Arial") +
      theme(legend.position = "bottom",
            legend.title = element_text(size = as.numeric(p$legend_size %||% 7.5)),
            legend.text = element_text(size = as.numeric(p$legend_size %||% 7.5) * 0.9))
    g <- patchwork::wrap_plots(g, gs, nrow = 1, widths = c(28, 1.2))
  }

  list(plot = g, labelled = terms[seq_len(min(15L, length(terms)))])
}

.ed_render_category_shape_matrix <- function(d, p, ctx) {
  terms <- unique(d$term)
  clusters <- unlist(p$cluster_order) %||% unique(d$cluster[nzchar(d$cluster)])
  d$xi <- match(d$cluster, clusters)
  d$yi <- match(d$term, terms)

  brks <- unlist(p$size_breaks %||% list(0.005, 0.010, 0.015))
  v_lo <- min(c(d$color_val, brks), na.rm = TRUE)
  v_hi <- max(c(d$color_val, brks), na.rm = TRUE)
  d$diam <- .ed_map_diam(d$color_val, p, v_lo, v_hi)
  b_diams <- .ed_map_diam(brks, p, v_lo, v_hi)
  all_d <- c(d$diam, b_diams)

  cl_cols <- unlist(p$cluster_colors %||% list())
  def_pal <- c("#426859", "#F5D156", "#47ACC8", "#F2A8B9", "#E68660", "#7E4794")
  for (i in seq_along(clusters)) if (is.null(cl_cols[[clusters[i]]])) cl_cols[[clusters[i]]] <- def_pal[((i - 1) %% length(def_pal)) + 1]

  smap <- p$shape_map %||% list(`Biological process` = "circle", `Cellular component` = "triangle", `Molecular function` = "square")
  r_shape <- c(circle = 16L, triangle = 17L, square = 15L, diamond = 18L)
  sh_vals <- vapply(names(smap), function(k) r_shape[[as.character(smap[[k]])]] %||% 16L, 16L)

  g <- ggplot(d, aes(x = xi, y = yi)) +
    geom_point(aes(colour = factor(cluster, levels = clusters), shape = category, size = diam), alpha = 0.95) +
    scale_colour_manual(values = cl_cols, name = p$cluster_legend_title %||% "Cell type") +
    scale_shape_manual(values = sh_vals, name = p$shape_title %||% "GO category") +
    scale_size_continuous(range = c(.size_pt(min(all_d)), .size_pt(max(all_d))),
                          limits = c(min(all_d), max(all_d)),
                          breaks = b_diams, labels = sprintf("%.3f", brks),
                          name = .ed_plain(p$size_title %||% "FDR")) +
    scale_x_continuous(breaks = seq_along(clusters), labels = clusters, limits = c(0.45, length(clusters) + 0.55), expand = c(0, 0)) +
    scale_y_reverse(breaks = seq_along(terms), labels = terms, limits = c(length(terms) + 0.4, 0.4), expand = c(0, 0)) +
    labs(x = NULL, y = NULL, title = if (nzchar(p$title %||% "")) .ed_plain(.ed_fill(p$title, ctx)) else NULL) +
    .ed_base_theme(p) +
    theme(axis.text.x = if (isTRUE(p$hide_x_ticks %||% TRUE)) element_blank() else element_text(angle = 45, hjust = 1),
          axis.ticks.x = if (isTRUE(p$hide_x_ticks %||% TRUE)) element_blank() else element_line())

  list(plot = g, labelled = terms)
}

.ed_render_multi_module <- function(d, p, ctx) {
  terms <- unique(d$term)
  clusters <- unique(d$cluster[nzchar(d$cluster)])
  brks <- unlist(p$size_breaks %||% list(20, 45, 65, 85))
  v_lo <- min(c(d$size_val, brks), na.rm = TRUE)
  v_hi <- max(c(d$size_val, brks), na.rm = TRUE)
  d$diam <- .ed_map_diam(d$size_val, p, v_lo, v_hi)
  b_diams <- .ed_map_diam(brks, p, v_lo, v_hi)
  all_d <- c(d$diam, b_diams)

  vmin <- as.numeric(p$vmin %||% -3.0)
  vmax <- as.numeric(p$vmax %||% 3.0)
  cols <- .ed_palette_stops(p)

  build_col_plot <- function(sub_d) {
    sub_terms <- unique(sub_d$term)
    sub_d$category <- factor(sub_d$category, levels = unique(sub_d$category))
    sub_d$term_f <- factor(sub_d$term, levels = rev(sub_terms))
    sub_d$cl_f <- factor(sub_d$cluster, levels = clusters)
    ggplot(sub_d, aes(x = cl_f, y = term_f)) +
      geom_point(aes(fill = color_val, size = diam), shape = 21,
                 colour = p$point_edge_color %||% "#333333",
                 stroke = .lw(as.numeric(p$point_edge_width %||% 0.45))) +
      facet_grid(category ~ ., scales = "free_y", space = "free_y") +
      scale_fill_gradientn(colours = cols, limits = c(vmin, vmax), oob = scales::squish,
                           name = .ed_plain(p$cbar_title %||% "Pathways normalized score")) +
      scale_size_continuous(range = c(.size_pt(min(all_d)), .size_pt(max(all_d))),
                            limits = c(min(all_d), max(all_d)),
                            breaks = b_diams, labels = as.character(brks),
                            name = .ed_plain(p$size_title %||% "Significance")) +
      scale_x_discrete(position = "top") +
      labs(x = NULL, y = NULL) +
      .ed_base_theme(p, top_x = TRUE) +
      theme(panel.border = element_blank(),
            strip.text.y = element_text(angle = 90, hjust = 0.5, size = as.numeric(p$tick_size %||% 6.0) * 1.15))
  }

  left_d <- d[d$panel_col != "right", , drop = FALSE]
  right_d <- d[d$panel_col == "right", , drop = FALSE]
  if (nrow(right_d) > 0 && nrow(left_d) > 0) {
    g1 <- build_col_plot(left_d) + theme(legend.position = "none")
    g2 <- build_col_plot(right_d) + theme(legend.position = "bottom")
    g <- patchwork::wrap_plots(g1, g2, nrow = 1)
  } else {
    g <- build_col_plot(d) + theme(legend.position = "bottom")
  }
  list(plot = g, labelled = terms[seq_len(min(15L, length(terms)))])
}

.ed_render_paired_clinical <- function(d, p, ctx) {
  terms <- unique(d$term)
  clusters <- unique(d$cluster[nzchar(d$cluster)])
  d$xi <- match(d$cluster, clusters)
  d$yi <- match(d$term, terms)

  brks <- unlist(p$size_breaks %||% list(90, 55, 28))
  lbls <- .ed_plain(unlist(p$size_labels %||% as.character(brks)))
  d$diam <- .ed_map_diam(d$size_val, p, 4.0, 96.0)
  b_diams <- .ed_map_diam(brks, p, 4.0, 96.0)
  all_d <- c(d$diam, b_diams)

  cat_cols <- list()
  for (pr in (p$paired_rows %||% list())) {
    if (length(pr) >= 4) {
      cat_cols[[as.character(pr[[1]])]] <- as.character(pr[[2]])
      cat_cols[[as.character(pr[[3]])]] <- as.character(pr[[4]])
    }
  }
  cat_vec <- unlist(cat_cols)

  g <- ggplot(d, aes(x = xi, y = yi))
  for (cb in (p$callout_boxes %||% list())) {
    g <- g + annotate("rect", xmin = as.numeric(cb$xmin) + 1, xmax = as.numeric(cb$xmax) + 1,
                      ymin = as.numeric(cb$ymin) + 1, ymax = as.numeric(cb$ymax) + 1,
                      fill = NA, colour = "#111111", linetype = "dashed", linewidth = .lw(0.8))
  }
  g <- g + geom_point(aes(fill = factor(category, levels = names(cat_vec)), size = diam), shape = 21,
                      colour = p$point_edge_color %||% "#111111",
                      stroke = .lw(as.numeric(p$point_edge_width %||% 0.55))) +
    scale_fill_manual(values = cat_vec, name = "Comparison", guide = guide_legend(ncol = 2)) +
    scale_size_continuous(range = c(.size_pt(min(all_d)), .size_pt(max(all_d))),
                          limits = c(min(all_d), max(all_d)),
                          breaks = b_diams, labels = lbls, name = "P-value") +
    scale_x_continuous(breaks = seq_along(clusters), labels = .ed_plain(clusters),
                       limits = c(0.4, length(clusters) + 0.6), expand = c(0, 0)) +
    scale_y_reverse(breaks = seq_along(terms), labels = terms,
                    limits = c(length(terms) + 0.6, 0.4), expand = c(0, 0)) +
    labs(x = NULL, y = NULL) +
    .ed_base_theme(p) +
    theme(axis.text.y = element_blank(), axis.ticks.y = element_blank())

  list(plot = g, labelled = terms[seq_len(min(15L, length(terms)))])
}

.ed_render_banded_matrix <- function(d, p, ctx) {
  terms <- unique(d$term)
  bands <- p$column_bands %||% list()
  clusters <- if (length(bands)) vapply(bands, function(b) as.character(b$cluster), "") else unique(d$cluster[nzchar(d$cluster)])
  d$xi <- match(d$cluster, clusters)
  d$yi <- match(d$term, terms)
  d <- d[!is.na(d$xi) & !is.na(d$yi), , drop = FALSE]

  d$diam <- .ed_map_diam(d$size_val, p, 2.0, 95.0)
  cat_cols <- unlist(p$category_colors %||% list(lagging_strong = "#9B1D20", lagging_mod = "#D25858", leading = "#F0901A"))

  g <- ggplot(d, aes(x = xi, y = yi))
  for (ci in seq_along(bands)) {
    b <- bands[[ci]]
    g <- g + annotate("rect", xmin = ci - 0.5, xmax = ci + 0.5, ymin = 0.5, ymax = length(terms) + 0.5,
                      fill = b$bg %||% "#F5F5F5", colour = NA) +
      annotate("rect", xmin = ci - 0.48, xmax = ci + 0.48, ymin = -0.35, ymax = 0.35,
               fill = b$header %||% "#CCCCCC", colour = NA) +
      annotate("text", x = ci, y = -0.55, label = b$cluster, fontface = "bold",
               size = .ts(as.numeric(p$tick_size %||% 7.6)), family = p$font_family %||% "Arial")
  }
  g <- g + geom_hline(yintercept = seq(0.5, length(terms) + 0.5, by = 1), colour = "#777777", linewidth = .lw(0.45)) +
    geom_vline(xintercept = seq(0.5, length(clusters) + 0.5, by = 1), colour = "#777777", linewidth = .lw(0.4)) +
    geom_point(aes(colour = category, size = .size_pt(diam))) +
    scale_colour_manual(values = cat_cols, guide = "none") +
    scale_size_identity() +
    scale_x_continuous(limits = c(0.5, length(clusters) + 0.5), expand = c(0, 0)) +
    scale_y_reverse(breaks = seq_along(terms), labels = terms,
                    limits = c(length(terms) + 0.5, -0.9), expand = c(0, 0)) +
    labs(x = NULL, y = NULL) +
    .ed_base_theme(p) +
    theme(axis.text.x = element_blank(), axis.ticks.x = element_blank(), legend.position = "none")

  list(plot = g, labelled = terms[seq_len(min(15L, length(terms)))])
}

.ed_render_continuous_x <- function(d, p, ctx) {
  terms <- unique(d$term)
  max_t <- as.integer(p$top_n_terms %||% 30L)
  if (max_t > 0 && length(terms) > max_t) {
    terms <- terms[seq_len(max_t)]
    d <- d[d$term %in% terms, , drop = FALSE]
  }
  d$yi <- match(d$term, terms)

  brks <- unlist(p$size_breaks %||% as.list(round(stats::quantile(d$size_val, probs = c(0.15, 0.5, 0.8, 0.95), na.rm = TRUE), 1)))
  v_lo <- min(c(d$size_val, brks), na.rm = TRUE)
  v_hi <- max(c(d$size_val, brks), na.rm = TRUE)
  d$diam <- .ed_map_diam(d$size_val, p, v_lo, v_hi)
  b_diams <- .ed_map_diam(brks, p, v_lo, v_hi)
  all_d <- c(d$diam, b_diams)

  xlim <- if (!is.null(p$xlim)) as.numeric(unlist(p$xlim)) else {
    sp <- max(diff(range(d$x_num, na.rm = TRUE)), 0.05)
    c(min(d$x_num, na.rm = TRUE) - 0.12 * sp, max(d$x_num, na.rm = TRUE) + 0.15 * sp)
  }

  g <- ggplot(d, aes(x = x_num, y = yi))
  if (isTRUE(p$row_lines %||% TRUE)) {
    g <- g + geom_hline(yintercept = seq_along(terms), colour = "#444444", linewidth = .lw(0.65))
  }
  if (isTRUE(p$show_lollipop_stems)) {
    base_x <- if (xlim[1] <= 0 && 0 <= xlim[2]) 0.0 else xlim[1]
    g <- g + geom_segment(aes(x = base_x, xend = x_num, y = yi, yend = yi), colour = "#666666", linewidth = .lw(0.85))
  }
  if (isTRUE(p$vline_at_zero) || (xlim[1] < 0 && 0 < xlim[2])) {
    g <- g + geom_vline(xintercept = 0.0, colour = "#111111", linetype = "dashed", linewidth = .lw(0.9))
  }

  cmode <- p$color_mode %||% "continuous"
  cat_cols <- unlist(p$category_colors %||% list())
  faint_thr <- as.numeric(p$faint_below_size %||% 0.0)

  if (identical(cmode, "category") && length(cat_cols) > 0) {
    d$is_faint <- faint_thr > 0 & d$size_val <= faint_thr
    d_faint <- d[d$is_faint, , drop = FALSE]
    d_sig <- d[!d$is_faint, , drop = FALSE]
    if (nrow(d_faint) > 0) {
      g <- g + geom_point(data = d_faint, aes(fill = category, size = diam), shape = 21,
                          colour = "#888888", stroke = .lw(0.5), alpha = as.numeric(p$ns_alpha %||% 0.16))
    }
    if (nrow(d_sig) > 0) {
      g <- g + geom_point(data = d_sig, aes(fill = category, size = diam), shape = 21,
                          colour = p$point_edge_color %||% "#000000",
                          stroke = .lw(as.numeric(p$point_edge_width %||% 1.0)),
                          alpha = as.numeric(p$point_alpha %||% 1.0))
    }
    g <- g + scale_fill_manual(values = cat_cols, name = p$category_legend_title %||% "Type")
  } else {
    vmin <- if (!is.null(p$vmin)) as.numeric(p$vmin) else min(d$color_val, na.rm = TRUE)
    vmax <- if (!is.null(p$vmax)) as.numeric(p$vmax) else max(d$color_val, na.rm = TRUE)
    if (!is.finite(vmax) || vmax <= vmin) vmax <- vmin + 1.0
    cols <- .ed_palette_stops(p)
    g <- g + geom_point(aes(fill = color_val, size = diam), shape = 21,
                        colour = p$point_edge_color %||% "#222222",
                        stroke = .lw(as.numeric(p$point_edge_width %||% 0.7)),
                        alpha = as.numeric(p$point_alpha %||% 1.0)) +
      scale_fill_gradientn(colours = cols, limits = c(vmin, vmax), oob = scales::squish,
                           name = .ed_plain(p$cbar_title %||% "p.adjust"))
  }

  sh <- p$split_headers %||% list()
  ts <- as.numeric(p$tick_size %||% 9.5)
  if (!is.null(sh$left)) {
    g <- g + annotate("text", x = xlim[1] * 0.5, y = 0.25, label = sh$left, size = .ts(ts * 0.95),
                      colour = "#111111", family = p$font_family %||% "Arial")
  }
  if (!is.null(sh$right)) {
    g <- g + annotate("text", x = xlim[2] * 0.5, y = 0.25, label = sh$right, size = .ts(ts * 0.95),
                      colour = "#111111", family = p$font_family %||% "Arial")
  }

  g <- g + scale_size_continuous(range = c(.size_pt(min(all_d)), .size_pt(max(all_d))),
                                 limits = c(min(all_d), max(all_d)),
                                 breaks = b_diams, labels = as.character(brks),
                                 name = .ed_plain(p$size_title %||% "-log10(FDR)")) +
    scale_x_continuous(limits = xlim, expand = c(0, 0)) +
    scale_y_reverse(breaks = seq_along(terms), labels = terms,
                    limits = c(length(terms) + 0.55, if (!is.null(sh$left)) 0.05 else 0.45), expand = c(0, 0)) +
    labs(x = .ed_plain(.ed_fill(p$xlab %||% "Enrichment Ratio", ctx)), y = NULL,
         title = if (nzchar(p$title %||% "")) .ed_plain(.ed_fill(p$title, ctx)) else NULL) +
    .ed_base_theme(p)

  list(plot = g, labelled = terms)
}

# -----------------------------------------------------------------------------
# Public plot & save API
# -----------------------------------------------------------------------------
plot_enrichment_dot <- function(d, template_id, params = list(), demo = FALSE) {
  tid <- resolve_template_id(template_id)
  p <- resolve_params(tid, params, demo)
  counts <- .ed_counts(d, p)
  ctx <- c(counts, list(p_cutoff = p$p_cutoff %||% 0.05, cbar_title = p$cbar_title %||% "", size_title = p$size_title %||% ""))
  layout <- p$layout %||% "matrix"
  warn <- character(0)
  why <- .ed_layout_ok(d, p)
  if (nzchar(why)) {
    warn <- paste0(why, "；检测到单组连续型横轴数据，已自动退回为单组富集气泡图版式 (continuous_x)。")
    layout <- "continuous_x"
    p$layout <- "continuous_x"
    if (identical(p$color_mode, "category") && !any(nzchar(d$category))) p$color_mode <- "continuous"
  }
  r <- switch(
    layout,
    matrix = .ed_render_matrix(d, p, ctx),
    category_shape_matrix = .ed_render_category_shape_matrix(d, p, ctx),
    multi_module = .ed_render_multi_module(d, p, ctx),
    paired_clinical = .ed_render_paired_clinical(d, p, ctx),
    banded_matrix = .ed_render_banded_matrix(d, p, ctx),
    continuous_x = .ed_render_continuous_x(d, p, ctx),
    .ed_render_matrix(d, p, ctx)
  )
  list(plot = r$plot, template_id = tid, layout = layout, counts = counts, labelled = r$labelled,
       warnings = warn, width = as.numeric(p$width), height = as.numeric(p$height), params = p)
}

save_enrichment_dot <- function(res, path, dpi = 300) {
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
  opt <- list(template = "enrichment_dot_61257", out = "enrichment_dot.pdf", dpi = "300", demo = FALSE)
  i <- 1
  while (i <= length(args)) {
    a <- sub("^--", "", args[i])
    if (a == "demo") { opt$demo <- TRUE; i <- i + 1; next }
    if (a == "list") { print(enrichment_dot_templates(), row.names = FALSE); quit(status = 0) }
    opt[[gsub("-", "_", a)]] <- args[i + 1]; i <- i + 2
  }
  if (!is.null(opt$output) && is.null(opt$out)) opt$out <- opt$output
  if (is.null(opt$input)) stop("--input is required")
  params <- if (!is.null(opt$params)) jsonlite::fromJSON(if (file.exists(opt$params)) paste(readLines(opt$params, warn = FALSE), collapse = "\n") else opt$params, simplifyVector = FALSE) else list()
  design <- list()
  if (!is.null(opt$gene_list_size)) design$gene_list_size <- as.integer(opt$gene_list_size)
  if (!is.null(opt$n1) && !is.null(opt$n2)) { design$n_group1 <- as.integer(opt$n1); design$n_group2 <- as.integer(opt$n2) }
  dat <- tryCatch(
    load_enrichment_dot_data(opt$input, opt$col_term, opt$col_x, opt$col_color, opt$col_size, opt$col_category, opt$col_cluster,
                             if (length(design)) design else NULL),
    error = function(e) { message(conditionMessage(e)); quit(status = 2) }
  )
  for (w in dat$diag$warnings) message("WARNING: ", w)
  res <- plot_enrichment_dot(dat$data, opt$template, params, demo = isTRUE(opt$demo))
  for (w in res$warnings) message("WARNING: ", w)
  save_enrichment_dot(res, opt$out, dpi = as.integer(opt$dpi))
  message("wrote ", opt$out, " terms=", res$counts$n_terms, " clusters=", res$counts$n_clusters, " dots=", res$counts$n_dots)
  tryCatch({
    launcher <- file.path(dirname(SKILL_DIR), "shiny_launcher.py")
    if (file.exists(launcher) && Sys.getenv("PLOTTIE_INTERNAL_RENDER") != "1") {
      system2("python3", c(launcher, "--notify", "--skill", basename(SKILL_DIR), "--template", opt$template,
                           "--input", if (!is.null(opt$input)) opt$input else "", "--out", opt$out),
              stdout = FALSE, stderr = FALSE, wait = FALSE)
    }
  }, error = function(e) NULL)
}
