#!/usr/bin/env Rscript
# =============================================================================
# ds-science publication volcano engine (R / ggplot2)  — spec v2
# -----------------------------------------------------------------------------
# Single source of truth: ../spec/templates.json + ../spec/column_aliases.json
# (shared with ../python/volcano_engine.py; same loader rules, same parameters,
#  same units: width/height in inches, fonts in pt, point_size = diameter in pt).
#
# Public API
#   dat <- load_volcano_data(path_or_text, col_feature=NULL, col_x=NULL, col_y=NULL,
#                            y_kind=NULL, design=NULL)      # list(data=, diag=)
#   res <- plot_volcano(dat$data, "volcano_128", params=list(), demo=FALSE)
#   save_volcano(res, "fig.pdf")   # pdf (cairo, embedded fonts) / png (ragg) / svg
#   volcano_templates()            # data.frame of the 12 templates
#
# CLI: Rscript volcano_engine.R --input deseq2.tsv --template volcano_128 --out fig.pdf [--demo]
# =============================================================================
suppressWarnings(suppressPackageStartupMessages({
  library(ggplot2)
  library(ggrepel)
  library(ggtext)
  library(jsonlite)
  library(patchwork)
}))

if (!isTRUE(l10n_info()[["UTF-8"]])) {
  for (loc in c("en_US.UTF-8", "C.UTF-8", "zh_CN.UTF-8")) if (nzchar(suppressWarnings(Sys.setlocale("LC_CTYPE", loc)))) break
}

.vk_find_dir <- function() {
  o <- getOption("volcano.skill_dir")
  if (!is.null(o)) return(o)
  e <- Sys.getenv("VOLCANO_SKILL_DIR")
  if (nzchar(e)) return(e)
  for (i in rev(seq_len(sys.nframe()))) {
    of <- sys.frame(i)$ofile
    if (!is.null(of)) return(normalizePath(file.path(dirname(of), ".."), mustWork = FALSE))
  }
  f <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  if (length(f)) return(normalizePath(file.path(dirname(f[1]), ".."), mustWork = FALSE))
  getwd()
}
.VK_DIR <- .vk_find_dir()
.VOLCANO_SPEC <- NULL
.VOLCANO_ALIASES <- NULL

volcano_spec <- function() {
  if (is.null(.VOLCANO_SPEC)) .VOLCANO_SPEC <<- jsonlite::fromJSON(file.path(.VK_DIR, "spec", "templates.json"), simplifyVector = FALSE)
  .VOLCANO_SPEC
}
volcano_aliases <- function() {
  if (is.null(.VOLCANO_ALIASES)) .VOLCANO_ALIASES <<- jsonlite::fromJSON(file.path(.VK_DIR, "spec", "column_aliases.json"), simplifyVector = FALSE)
  .VOLCANO_ALIASES
}

`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a
.PT <- ggplot2::.pt                      # 2.845 (mm -> pt for text)
.size_pt <- function(d) d / (0.75 * .PT)  # point diameter (pt) -> ggplot size (shape 16)
.lw <- function(pt) pt / (.PT * 0.75)     # line width (pt) -> ggplot linewidth
.ts <- function(pt) pt / .PT              # font size (pt) -> geom_text size

volcano_templates <- function() {
  tt <- volcano_spec()$templates
  df <- data.frame(
    rank = vapply(tt, function(t) as.integer(t$rank), 1L),
    id = vapply(tt, function(t) t$id, ""),
    plot_id = vapply(tt, function(t) as.integer(t$plot_id), 1L),
    likes = vapply(tt, function(t) as.integer(t$likes), 1L),
    journal = vapply(tt, function(t) t$journal, ""),
    year = vapply(tt, function(t) as.integer(t$year), 1L),
    name = vapply(tt, function(t) t$name, ""),
    stringsAsFactors = FALSE
  )
  df[order(df$rank), ]
}

resolve_template_id <- function(id) {
  for (t in volcano_spec()$templates) {
    if (identical(id, t$id) || id %in% unlist(t$legacy_ids)) return(t$id)
  }
  stop(sprintf("未知模板 / unknown template: '%s'", id))
}
get_template <- function(id) {
  id <- resolve_template_id(id)
  Filter(function(t) t$id == id, volcano_spec()$templates)[[1]]
}

.text_keys <- c("title", "xlab", "ylab", "footnote", "legend_title")
resolve_params <- function(id, params = NULL, demo = FALSE) {
  tpl <- get_template(id)
  p <- volcano_spec()$defaults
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
# DataContract loader (same rules as python/volcano_engine.py)
# -----------------------------------------------------------------------------
.vk_norm <- function(s) gsub("[^a-z0-9]", "", tolower(s))
.vk_is_num <- function(v) suppressWarnings(!is.na(as.numeric(v)))

.vk_read_table <- function(source) {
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

.vk_match_exact <- function(headers, aliases, exclude) {
  cand <- setdiff(headers, exclude)
  nm <- .vk_norm(cand)
  for (a in unlist(aliases)) {
    hit <- which(nm == .vk_norm(a))
    if (length(hit)) return(cand[hit[1]])
  }
  NULL
}
.vk_match_suffix <- function(headers, suffixes, exclude) {
  cand <- setdiff(headers, exclude)
  hl <- tolower(cand)
  keep <- vapply(seq_along(cand), function(i) any(vapply(unlist(suffixes), function(s) endsWith(hl[i], s) && nchar(hl[i]) > nchar(s), TRUE)), TRUE)
  cand[keep]
}

.vk_map_columns <- function(headers, body, col_feature = NULL, col_x = NULL, col_y = NULL, y_kind = NULL) {
  al <- volcano_aliases()
  for (nm in c("col_feature", "col_x", "col_y")) {
    v <- get(nm)
    if (!is.null(v) && nzchar(v) && !(v %in% headers)) stop(sprintf("DataContractError: %s='%s' 不在表头中。可用列：%s", nm, v, paste(headers, collapse = ", ")))
  }
  used <- character(0)
  warn <- character(0)
  # x
  cx <- if (!is.null(col_x) && nzchar(col_x)) col_x else .vk_match_exact(headers, al$x_val, used)
  if (is.null(cx)) {
    hits <- .vk_match_suffix(headers, al$x_val_suffix, used)
    if (length(hits) > 1) stop(sprintf("DataContractError: 找到多个可能的效应量列 %s（多组比较？）。请用 col_x 指定其中一列。", paste(hits, collapse = ", ")))
    if (length(hits)) cx <- hits[1]
  }
  if (is.null(cx)) stop(paste0("DataContractError: 找不到效应量（横轴）列。支持的列名示例：log2FoldChange (DESeq2) / logFC (edgeR, limma) / avg_log2FC (Seurat) / ",
                               "log2_ratio, Difference (蛋白组) / *_change (TOBIAS) / log10_HR (Cox)。当前表头：", paste(headers, collapse = ", "), "。请在 col_x 中手动指定。"))
  used <- c(used, cx)
  # y
  kind <- NULL
  cy <- if (!is.null(col_y) && nzchar(col_y)) col_y else NULL
  if (!is.null(cy)) {
    n <- .vk_norm(cy)
    kind <- y_kind %||% (if (grepl("log10", n) || startsWith(n, "log")) "neglog10" else "p")
  } else {
    sfx <- Filter(function(s) endsWith(tolower(cx), s), unlist(al$x_val_suffix))
    prefix <- if (length(sfx)) substr(cx, 1, nchar(cx) - nchar(sfx[1])) else NULL
    cy <- .vk_match_exact(headers, al$neg_log10_y, used); if (!is.null(cy)) kind <- "neglog10"
    if (is.null(cy)) { cy <- .vk_match_exact(headers, al$y_adjusted, used); if (!is.null(cy)) kind <- "p_adj" }
    if (is.null(cy)) {
      for (pair in list(list(al$y_adjusted_suffix, "p_adj"), list(al$y_raw_suffix, "p_raw"))) {
        hits <- .vk_match_suffix(headers, pair[[1]], used)
        if (!is.null(prefix) && length(hits)) {
          paired <- hits[startsWith(tolower(hits), tolower(prefix))]
          if (length(paired)) hits <- paired
        }
        if (length(hits) > 1) stop(sprintf("DataContractError: 找到多个可能的显著性列 %s。请用 col_y 指定其中一列。", paste(hits, collapse = ", ")))
        if (length(hits)) { cy <- hits[1]; kind <- pair[[2]]; break }
      }
    }
    if (is.null(cy)) { cy <- .vk_match_exact(headers, al$y_raw, used); if (!is.null(cy)) kind <- "p_raw" }
    if (is.null(cy)) stop(paste0("DataContractError: 找不到显著性（纵轴）列。支持：padj / FDR / adj.P.Val / p_val_adj / qvalue（优先）或 pvalue / P.Value / p_val，",
                                 "或已转换的 -log10(P)。当前表头：", paste(headers, collapse = ", "), "。请在 col_y 中手动指定。"))
    if (identical(y_kind, "neglog10")) kind <- "neglog10"
  }
  used <- c(used, cy)
  if (identical(kind, "p_raw")) warn <- c(warn, sprintf("使用的是未校正 P 值列 '%s'（表中没有 padj/FDR 类列）。发表时建议使用多重检验校正后的值。", cy))
  # feature
  cf <- if (!is.null(col_feature) && nzchar(col_feature)) col_feature else .vk_match_exact(headers, al$feature_id, used)
  if (is.null(cf) && "" %in% headers) cf <- ""
  if (is.null(cf)) {
    for (h in setdiff(headers, used)) {
      vals <- body[[which(headers == h)[1]]][seq_len(min(50, nrow(body)))]
      if (length(vals) && sum(.vk_is_num(vals)) < 0.5 * length(vals)) { cf <- h; break }
    }
  }
  if (is.null(cf)) warn <- c(warn, "未找到基因/特征名列，将用行号命名（Feature_1, Feature_2 ...），无法自动标注基因名。") else used <- c(used, cf)
  optional <- list()
  for (key in names(al$optional)) {
    c0 <- .vk_match_exact(headers, al$optional[[key]], used)
    if (!is.null(c0)) optional[[key]] <- c0
  }
  list(feature_id = cf, x_val = cx, y_val = cy,
       y_kind = if (identical(kind, "neglog10")) "neglog10" else if (identical(kind, "p_adj")) "p_adj" else if (identical(kind, "p_raw")) "p_raw" else "p",
       optional = optional, warnings = warn)
}

design_guardrail <- function(design) {
  if (is.null(design) || !length(design))
    return(list(level = "unknown", messages = "未提供实验设计（每组样本数）。若为 1 vs 1 无重复，P 值与火山图在统计上不成立，请在 design 中填写 n_group1 / n_group2 以启用检查。"))
  n1 <- suppressWarnings(as.integer(design$n_group1 %||% 0)); n2 <- suppressWarnings(as.integer(design$n_group2 %||% 0))
  if (is.na(n1) || is.na(n2) || n1 <= 0 || n2 <= 0) return(list(level = "unknown", messages = "design 中的样本数缺失，已跳过重复数检查。"))
  n <- min(n1, n2)
  if (n < 2) return(list(level = "block", messages = sprintf(paste0("⛔ 设计为 %d vs %d，至少一组没有生物学重复：组内方差无法估计，P 值不可靠，不应以火山图发表。",
                                                                    "建议改用 MA 图或 log2FC 排序/散点图；如必须检验，只能作为探索（edgeR 固定 BCV / NOISeq / GFOLD），并在图注中说明。"), n1, n2)))
  if (n < 3) return(list(level = "caution", messages = sprintf("⚠️ 设计为 %d vs %d：每组仅 2 个重复，统计功效很低，建议在图注中注明样本量并谨慎解释。", n1, n2)))
  msgs <- character(0)
  if (isTRUE(design$paired)) msgs <- "配对设计：请确认上游模型已包含配对因子（如 DESeq2 ~ patient + condition）。"
  list(level = "ok", messages = msgs)
}

load_volcano_data <- function(source, col_feature = NULL, col_x = NULL, col_y = NULL, y_kind = NULL, design = NULL) {
  tb <- .vk_read_table(source)
  headers <- tb$headers; body <- tb$body
  m <- .vk_map_columns(headers, body, col_feature, col_x, col_y, y_kind)
  al <- volcano_aliases()
  warn <- m$warnings
  col <- function(name) {
    if (is.null(name)) return(rep("", nrow(body)))
    i <- which(headers == name)[1]
    if (is.na(i) || i > ncol(body)) return(rep("", nrow(body)))
    trimws(as.character(body[[i]]))
  }
  xs <- suppressWarnings(as.numeric(col(m$x_val)))
  ys <- suppressWarnings(as.numeric(col(m$y_val)))
  ok <- !is.na(xs) & !is.na(ys) & is.finite(xs)
  dropped <- sum(!ok)
  if (!any(ok)) stop(sprintf("DataContractError: 列 x='%s', y='%s' 中没有任何有效数值行（共 %d 行）。请检查列映射。", m$x_val, m$y_val, nrow(body)))
  if (dropped) warn <- c(warn, sprintf("剔除了 %d 行（x 或 y 为空 / NA / 非数值），保留 %d 行。", dropped, sum(ok)))
  opt <- m$optional
  fid <- col(m$feature_id); fid[!nzchar(fid)] <- paste0("Feature_", which(!nzchar(fid)))
  hl_raw <- tolower(ifelse(nzchar(col(opt$highlight)), col(opt$highlight), col(opt$shape)))
  ex_raw <- tolower(col(opt$exclusive_side))
  size_raw <- suppressWarnings(as.numeric(col(opt$size)))
  d <- data.frame(
    feature_id = fid, x_val = xs, y_input = ys, label = col(opt$label), group = col(opt$group), shape = col(opt$shape),
    highlight = hl_raw %in% tolower(unlist(al$highlight_true_values)), size = size_raw, contrast = col(opt$contrast),
    exclusive = ifelse(ex_raw %in% tolower(unlist(al$exclusive_values$left)), "left", ifelse(ex_raw %in% tolower(unlist(al$exclusive_values$right)), "right", "")),
    stringsAsFactors = FALSE
  )[ok, , drop = FALSE]
  if (m$y_kind != "neglog10") {
    if (min(d$y_input) < 0) stop(sprintf("DataContractError: 显著性列 '%s' 含负值，不可能是 P 值。若它是 log10(P)，请设置 y_kind='neglog10'。", m$y_val))
    if (max(d$y_input) > 1) stop(sprintf("DataContractError: 显著性列 '%s' 被识别为 P 值，但最大值为 %.3g > 1。若它已是 -log10(P)，请设置 y_kind='neglog10'。", m$y_val, max(d$y_input)))
    pos <- d$y_input[d$y_input > 0]
    floor_p <- if (length(pos)) min(pos) * 0.1 else 1e-300
    nz <- sum(d$y_input == 0)
    if (nz) warn <- c(warn, sprintf("%d 个 P 值恰好为 0（数值下溢），已按最小非零 P 值的 1/10 = %.2g 截断显示。", nz, floor_p))
    d$p_value <- pmax(d$y_input, floor_p)
    d$neg_log10_y <- -log10(d$p_value)
  } else {
    if (max(d$y_input) <= 0 && min(d$y_input) < 0) {
      warn <- c(warn, sprintf("列 '%s' 全为非正值，按 log10(P) 处理并取相反数。", m$y_val))
      d$y_input <- -d$y_input
    }
    d$neg_log10_y <- d$y_input
    d$p_value <- 10^(-pmin(d$y_input, 300))
  }
  if (min(d$x_val) > 0 && stats::median(d$x_val) > 0.3 && stats::median(d$x_val) < 3)
    warn <- c(warn, "横轴全部为正且中位数接近 1，看起来像线性倍数变化（FC）而非 log2FC。火山图通常需要 log2 尺度。")
  ndup <- sum(duplicated(d$feature_id))
  if (ndup) warn <- c(warn, sprintf("有 %d 个重复的特征名（如多个转录本对应同一基因）。", ndup))
  g <- design_guardrail(design)
  warn <- c(warn, g$messages)
  rownames(d) <- NULL
  list(data = d, diag = list(n_input_rows = nrow(body), n_rows = nrow(d), n_dropped = dropped,
                             mapped_columns = list(feature_id = m$feature_id %||% NA, x_val = m$x_val, y_val = m$y_val),
                             y_kind = m$y_kind, optional_columns = opt, available_columns = headers, warnings = warn, guardrail = g$level))
}

# -----------------------------------------------------------------------------
# Classification and text helpers
# -----------------------------------------------------------------------------
classify_volcano <- function(d, p) {
  xc <- as.numeric(p$x_cutoff); yc <- as.numeric(p$y_cutoff)
  up <- d$neg_log10_y >= yc & (if (xc > 0) d$x_val >= xc & d$x_val > 0 else d$x_val > 0)
  dn <- d$neg_log10_y >= yc & (if (xc > 0) d$x_val <= -xc & d$x_val < 0 else d$x_val < 0)
  d$dir <- ifelse(up, "up", ifelse(dn, "down", "ns"))
  d
}
.vk_counts <- function(d) list(n_up = sum(d$dir == "up"), n_down = sum(d$dir == "down"), n_ns = sum(d$dir == "ns"),
                               n_total = nrow(d), n_sig = sum(d$dir != "ns"))
.vk_ctx <- function(counts, p) {
  ctx <- lapply(counts, function(v) formatC(v, big.mark = ",", format = "d"))
  ctx$x_cutoff <- as.character(signif(as.numeric(p$x_cutoff), 10))
  ctx$p_cutoff <- formatC(10^(-as.numeric(p$y_cutoff)), digits = 2, format = "g")
  ctx
}
.vk_fill <- function(text, ctx) {
  if (is.null(text) || !length(text)) return("")
  text <- as.character(text)
  for (k in names(ctx)) text <- gsub(paste0("{", k, "}"), ctx[[k]], text, fixed = TRUE)
  text
}
.vk_html_escape <- function(x) { x <- gsub("&", "&amp;", x, fixed = TRUE); x <- gsub("<", "&lt;", x, fixed = TRUE); gsub(">", "&gt;", x, fixed = TRUE) }
.vk_minus <- function(x) gsub("-", "\u2212", x, fixed = TRUE)
# shared mini-markup -> ggtext HTML
.vk_html <- function(text, bold = FALSE) {
  if (is.null(text) || !nzchar(text)) return("")
  x <- .vk_html_escape(text)
  x <- gsub("\\*([^*\n]+)\\*", "<i>\\1</i>", x, perl = TRUE)
  repl <- function(x, tag, pat) {
    m <- gregexpr(pat, x, perl = TRUE)
    regmatches(x, m) <- lapply(regmatches(x, m), function(s) paste0("<", tag, ">", .vk_minus(substr(s, 3, nchar(s) - 1)), "</", tag, ">"))
    x
  }
  x <- repl(x, "sub", "_\\{[^}]*\\}")
  x <- repl(x, "sup", "\\^\\{[^}]*\\}")
  x <- gsub("\n", "<br>", x, fixed = TRUE)
  if (bold) x <- paste0("<b>", x, "</b>")
  x
}
.vk_color <- function(key, p, default = "#888888") {
  if (is.null(key)) return(default)
  switch(as.character(key), up = p$col_up, down = p$col_down, ns = p$col_ns, highlight = p$col_highlight, as.character(key))
}
.vk_lighten <- function(col, amount) {
  rgb0 <- grDevices::col2rgb(col) / 255
  v <- rgb0 + (1 - rgb0) * amount
  grDevices::rgb(v[1], v[2], v[3])
}
.vk_linetype <- function(name) switch(name %||% "dashed", dashed = "43", longdash = "74", dotted = "13", solid = "solid", "43")

.vk_layout_ok <- function(d, p) {
  for (req in unlist(p$requires)) {
    if (req == "contrast" && length(unique(d$contrast[nzchar(d$contrast)])) < 2) return("该模板的多面板版式需要 contrast 列（≥2 个比较）")
    if (req == "group" && !any(nzchar(d$group))) return("该模板需要 group 列（分组/复合物/显著性类别）")
    if (req == "size" && !any(!is.na(d$size))) return("该模板的气泡版式需要 size 列（如患者数、baseMean）")
  }
  ""
}

select_labels <- function(d, p) {
  top_n <- as.integer(p$top_n_labels %||% 0)
  extra <- p$label_genes
  extra <- if (is.character(extra) && length(extra) == 1) trimws(strsplit(extra, ",")[[1]]) else trimws(unlist(extra))
  extra <- extra[nzchar(extra)]
  if (any(nzchar(d$label))) {
    ch <- d[nzchar(d$label), , drop = FALSE]
    ch <- ch[order(-ch$neg_log10_y), , drop = FALSE]
    if (top_n > 0) ch <- utils::head(ch, top_n) else if (!length(extra)) ch <- ch[0, , drop = FALSE]
  } else {
    sig <- d[d$dir != "ns", , drop = FALSE]
    sig <- sig[order(-sig$neg_log10_y, -abs(sig$x_val)), , drop = FALSE]
    ch <- if (top_n > 0) utils::head(sig, top_n) else sig[0, , drop = FALSE]
  }
  add <- d[d$feature_id %in% extra & !(d$feature_id %in% ch$feature_id), , drop = FALSE]
  ch <- rbind(ch, add)
  ch$text <- ifelse(nzchar(ch$label), ch$label, ch$feature_id)
  ch[!duplicated(ch$text), , drop = FALSE]
}
.vk_label_colors <- function(lab, p, gmap = NULL) {
  mode <- p$label_color %||% "#111111"
  if (mode == "group") {
    if (!is.null(gmap)) return(vapply(lab$group, function(g) gmap[[g]] %||% "#111111", ""))
    mode <- "direction"
  }
  if (mode == "direction") return(ifelse(lab$dir == "up", p$col_up, ifelse(lab$dir == "down", p$col_down, "#111111")))
  rep(.vk_color(mode, p, "#111111"), nrow(lab))
}

# -----------------------------------------------------------------------------
# Theme, limits, ticks
# -----------------------------------------------------------------------------
.vk_theme <- function(p) {
  fam <- p$font_family %||% "Arial"
  lw <- as.numeric(p$axis_line_width); fc <- p$frame_color %||% "#111111"
  box <- identical(p$frame, "box")
  tl <- max(2.5, lw * 3.2)
  xb <- p$xlab_bold %||% p$axis_title_bold %||% FALSE; yb <- p$ylab_bold %||% p$axis_title_bold %||% FALSE
  theme_classic(base_family = fam) + theme(
    text = element_text(family = fam, colour = "#111111"),
    axis.line = if (box) element_blank() else element_line(colour = fc, linewidth = .lw(lw), lineend = "square"),
    panel.border = if (box) element_rect(fill = NA, colour = fc, linewidth = .lw(lw)) else element_blank(),
    axis.ticks = element_line(colour = fc, linewidth = .lw(lw)),
    axis.ticks.length = unit(tl, "pt"),
    axis.minor.ticks.length = unit(max(1.5, lw * 1.8), "pt"),
    axis.text = element_text(size = as.numeric(p$tick_size), colour = "#111111", face = if (isTRUE(p$tick_bold)) "bold" else "plain"),
    axis.text.x = element_text(margin = margin(t = 2)), axis.text.y = element_text(margin = margin(r = 2)),
    axis.title.x = element_markdown(size = as.numeric(p$axis_title_size), face = if (isTRUE(xb)) "bold" else "plain", margin = margin(t = 2)),
    axis.title.y = element_markdown(size = as.numeric(p$axis_title_size), face = if (isTRUE(yb)) "bold" else "plain", margin = margin(r = 2), angle = 90),
    panel.grid.major = if (isTRUE(p$grid)) element_line(colour = "#E6E6E6", linewidth = .lw(0.6)) else element_blank(),
    panel.grid.minor = element_blank(),
    plot.title = element_markdown(size = as.numeric(p$title_size), hjust = 0.5, colour = p$title_color %||% "#111111",
                                  face = if (isTRUE(p$title_bold %||% TRUE)) "bold" else "plain", margin = margin(b = 4)),
    legend.text = element_markdown(size = as.numeric(p$legend_size)),
    legend.title = element_markdown(size = as.numeric(p$legend_size) * 1.08),
    legend.key = element_blank(), legend.background = element_blank(),
    legend.key.size = unit(as.numeric(p$legend_size) * 1.25, "pt"),
    legend.spacing.y = unit(1, "pt"),
    plot.caption = element_markdown(size = as.numeric(p$legend_size), hjust = 1),
    plot.margin = margin(4, 6, 4, 4)
  )
}

.vk_limits <- function(d, p, x_extra = 0) {
  if (!is.null(p$xlim)) xlim <- as.numeric(unlist(p$xlim)) else {
    if (isTRUE(p$symmetric_x %||% TRUE)) {
      m <- max(abs(range(d$x_val)), as.numeric(p$x_cutoff) * 1.5, 1e-6) * 1.1 + x_extra
      xlim <- c(-m, m)
    } else {
      sp <- diff(range(d$x_val)); if (sp == 0) sp <- 1
      xlim <- c(min(d$x_val) - 0.06 * sp, max(d$x_val) + 0.06 * sp)
    }
  }
  if (!is.null(p$ylim)) ylim <- as.numeric(unlist(p$ylim)) else {
    top <- max(max(d$neg_log10_y), as.numeric(p$y_cutoff) * 1.2, 1e-6)
    ylim <- c(-0.03 * top, top * 1.07)
  }
  list(x = xlim, y = ylim)
}
.vk_fmt <- function(v) .vk_minus(as.character(signif(v, 10)))
.vk_breaks <- function(lim, step) {
  if (is.null(step)) return(ggplot2::waiver())
  step <- as.numeric(step)
  seq(ceiling(lim[1] / step) * step, floor(lim[2] / step) * step, by = step)
}
.vk_scales <- function(p, lim, x_labels = NULL, x_breaks = NULL) {
  minor <- isTRUE(p$minor_ticks)
  mirror <- isTRUE(p$mirror_ticks)
  xb <- x_breaks %||% .vk_breaks(lim$x, p$x_tick_step)
  yb <- .vk_breaks(lim$y, p$y_tick_step)
  xl <- x_labels %||% (if (isTRUE(p$abs_x_ticks)) function(v) as.character(signif(abs(v), 10)) else .vk_fmt)
  out <- list(
    scale_x_continuous(breaks = xb, labels = xl),
    scale_y_continuous(breaks = yb, labels = .vk_fmt),
    coord_cartesian(xlim = lim$x, ylim = lim$y, expand = FALSE, clip = "off"),
    guides(x = guide_axis(minor.ticks = minor), y = guide_axis(minor.ticks = minor))
  )
  if (mirror) {
    lw <- as.numeric(p$axis_line_width)
    fc <- p$frame_color %||% "#111111"
    L_in <- max(2.5, lw * 3.2) / 72
    dx <- diff(lim$x) * L_in / max(1.5, as.numeric(p$width) * 0.72)
    dy <- diff(lim$y) * L_in / max(1.5, as.numeric(p$height) * 0.72)
    tx <- if (inherits(xb, "waiver")) pretty(lim$x, n = 5) else as.numeric(xb)
    ty <- if (inherits(yb, "waiver")) pretty(lim$y, n = 5) else as.numeric(yb)
    tx <- tx[tx > lim$x[1] & tx < lim$x[2]]
    ty <- ty[ty > lim$y[1] & ty < lim$y[2]]
    if (length(tx)) {
      out <- c(out, list(annotate("segment", x = tx, xend = tx, y = lim$y[2], yend = lim$y[2] - dy,
                                  colour = fc, linewidth = .lw(lw))))
    }
    if (length(ty)) {
      out <- c(out, list(annotate("segment", x = lim$x[2], xend = lim$x[2] - dx, y = ty, yend = ty,
                                  colour = fc, linewidth = .lw(lw))))
    }
  }
  out
}
.vk_mirror_theme <- function(p) NULL
.vk_cutoffs <- function(p) {
  lt <- .vk_linetype(p$cutoff_linetype); col <- p$cutoff_color %||% "#555555"; lw <- .lw(as.numeric(p$cutoff_width %||% 0.6))
  xc <- as.numeric(p$x_cutoff); yc <- as.numeric(p$y_cutoff)
  out <- list()
  if (isTRUE(p$show_vlines %||% TRUE) && xc > 0) out <- c(out, list(geom_vline(xintercept = c(-xc, xc), linetype = lt, colour = col, linewidth = lw)))
  if (isTRUE(p$vline_at_zero)) out <- c(out, list(geom_vline(xintercept = 0, linetype = lt, colour = col, linewidth = lw)))
  if (isTRUE(p$show_hline %||% TRUE) && yc > 0) out <- c(out, list(geom_hline(yintercept = yc, linetype = lt, colour = p$hline_color %||% col, linewidth = lw)))
  out
}

.vk_points <- function(d, p, legend = TRUE, ctx = NULL) {
  dd <- as.numeric(p$point_size)
  d$dir <- factor(d$dir, levels = c("ns", "down", "up"))
  d <- d[order(d$dir), , drop = FALSE]
  labels <- p$legend_labels %||% list()
  order_keys <- Filter(function(k) !is.null(labels[[k]]), unlist(p$legend_order %||% list("up", "down", "ns")))
  show <- legend && !identical(p$legend, "none") && length(order_keys) > 0
  cols <- c(ns = p$col_ns, down = p$col_down, up = p$col_up)
  alph <- c(ns = as.numeric(p$ns_alpha), down = as.numeric(p$point_alpha), up = as.numeric(p$point_alpha))
  sizes <- c(ns = .size_pt(dd * as.numeric(p$ns_point_scale)), down = .size_pt(dd), up = .size_pt(dd))
  edge <- p$point_edge_color
  lyr <- if (!is.null(edge)) {
    geom_point(data = d, aes(x_val, neg_log10_y, fill = dir, size = dir, alpha = dir), shape = 21, colour = edge, stroke = .lw(as.numeric(p$point_edge_width %||% 0.5)))
  } else {
    geom_point(data = d, aes(x_val, neg_log10_y, colour = dir, size = dir, alpha = dir), shape = 16, stroke = 0)
  }
  lab_html <- vapply(order_keys, function(k) .vk_html(.vk_fill(labels[[k]], ctx)), "")
  aes_scale <- if (!is.null(edge)) scale_fill_manual else scale_colour_manual
  key_size <- .size_pt(max(4, dd * 1.25))
  out <- list(
    lyr,
    aes_scale(values = cols, breaks = if (show) order_keys else NULL, labels = if (show) unname(lab_html) else waiver(),
              name = if (show) .vk_html(.vk_fill(p$legend_title, ctx)) else NULL, guide = if (show) "legend" else "none", drop = FALSE),
    scale_size_manual(values = sizes, guide = "none"),
    scale_alpha_manual(values = alph, guide = "none")
  )
  if (show) {
    ov <- list(size = key_size, alpha = unname(alph[order_keys]))
    out <- c(out, list(if (!is.null(edge)) guides(fill = guide_legend(override.aes = ov)) else guides(colour = guide_legend(override.aes = ov))))
  }
  hs <- p$highlight_style %||% "none"
  hi <- d[d$highlight, , drop = FALSE]
  if (hs != "none" && nrow(hi)) {
    sc <- as.numeric(p$highlight_size_scale %||% 1.35)
    if (hs == "diamond") {
      hd <- p$col_highlight_down %||% p$col_down
      hi$fillc <- ifelse(hi$x_val >= 0, p$col_highlight, hd)
      out <- c(out, list(geom_point(data = hi, aes(x_val, neg_log10_y), fill = hi$fillc, shape = 23, colour = "#111111",
                                    stroke = .lw(0.6), size = .size_pt(dd * sc * 0.72), inherit.aes = FALSE)))
    } else if (hs == "ring") {
      out <- c(out, list(geom_point(data = hi, aes(x_val, neg_log10_y), shape = 21, fill = NA, colour = "#111111",
                                    stroke = .lw(0.7), size = .size_pt(dd * sc) * 0.86, inherit.aes = FALSE)))
    } else if (hs == "filled") {
      out <- c(out, list(geom_point(data = hi, aes(x_val, neg_log10_y), shape = 16, colour = p$col_highlight, stroke = 0,
                                    size = .size_pt(dd * sc), inherit.aes = FALSE)))
    }
  }
  out
}

.vk_panel_width_pt <- function(p) max(1, (as.numeric(p$width) - 0.75) * 72)
.vk_repel <- function(lab, p, lim, colors, point_pad_pt = NULL) {
  if (!nrow(lab)) return(NULL)
  style <- p$label_style %||% "repel_text"
  fs <- as.numeric(p$label_size)
  face <- if (isTRUE(p$label_bold) && isTRUE(p$label_italic)) "bold.italic" else if (isTRUE(p$label_bold)) "bold" else if (isTRUE(p$label_italic)) "italic" else "plain"
  span <- diff(lim$x)
  gap_pt <- if (style == "plain") 4.5 else 11
  nud <- sign(ifelse(lab$x_val == 0, 1, lab$x_val)) * span * gap_pt / .vk_panel_width_pt(p)
  lab$col <- colors
  pad <- unit(point_pad_pt %||% (as.numeric(p$point_size) * 0.6), "pt")
  common <- list(data = lab, mapping = aes(x_val, neg_log10_y, label = text), colour = lab$col, family = p$font_family %||% "Arial",
                 fontface = face, size = .ts(fs), seed = 42, max.overlaps = Inf, nudge_x = nud, point.padding = pad,
                 segment.size = .lw(as.numeric(p$label_segment_width %||% 0.5)), segment.colour = "#333333",
                 xlim = lim$x, ylim = lim$y, inherit.aes = FALSE, max.time = 2, max.iter = 20000)
  if (style == "repel_box") {
    do.call(geom_label_repel, c(common, list(min.segment.length = 0, box.padding = unit(3, "pt"), label.padding = unit(1.6, "pt"),
                                             label.r = unit(1.6, "pt"), label.size = .lw(0.6), fill = "white")))
  } else if (style == "plain") {
    do.call(geom_text_repel, c(common, list(min.segment.length = unit(9, "pt"), box.padding = unit(1.5, "pt"),
                                            hjust = ifelse(lab$x_val < 0, 1, 0), direction = "y")))
  } else {
    do.call(geom_text_repel, c(common, list(min.segment.length = 0, box.padding = unit(3, "pt"))))
  }
}

.vk_ax <- function(lim, fx, fy) list(x = lim$x[1] + fx * diff(lim$x), y = lim$y[1] + fy * diff(lim$y))

.vk_decor <- function(p, ctx, lim) {
  out <- list()
  if (identical(p$counts, "top")) {
    xc <- as.numeric(p$x_cutoff); sp <- diff(lim$x); y <- lim$y[1] + 0.985 * diff(lim$y)
    out <- c(out, list(
      annotate("text", x = -xc - 0.02 * sp, y = y, label = ctx$n_down, hjust = 1, vjust = 1, colour = p$col_down, size = .ts(as.numeric(p$counts_size)), family = p$font_family),
      annotate("text", x = xc + 0.02 * sp, y = y, label = ctx$n_up, hjust = 0, vjust = 1, colour = p$col_up, size = .ts(as.numeric(p$counts_size)), family = p$font_family)))
  }
  cl <- p$corner_labels
  if (!is.null(cl)) {
    fs <- as.numeric(cl$size %||% 10); b <- isTRUE(cl$bold %||% TRUE)
    if (!is.null(cl$left)) { a <- .vk_ax(lim, 0.035, 0.965)
      out <- c(out, list(annotate("richtext", x = a$x, y = a$y, label = .vk_html(.vk_fill(cl$left, ctx), bold = b), hjust = 0, vjust = 1,
                                  colour = cl$left_color %||% p$col_down, size = .ts(fs), fill = NA, label.colour = NA, label.padding = unit(0, "pt"), family = p$font_family))) }
    if (!is.null(cl$right)) { a <- .vk_ax(lim, 0.965, 0.965)
      out <- c(out, list(annotate("richtext", x = a$x, y = a$y, label = .vk_html(.vk_fill(cl$right, ctx), bold = b), hjust = 1, vjust = 1,
                                  colour = cl$right_color %||% p$col_up, size = .ts(fs), fill = NA, label.colour = NA, label.padding = unit(0, "pt"), family = p$font_family))) }
  }
  yt <- .vk_fill(p$y_cutoff_text, ctx)
  if (nzchar(yt) && !identical(p$layout, "grid")) {
    out <- c(out, list(annotate("text", x = lim$x[1] + 0.015 * diff(lim$x), y = as.numeric(p$y_cutoff), label = yt, hjust = 0, vjust = 1.25,
                                size = .ts(as.numeric(p$label_size) * 0.95), family = p$font_family, lineheight = 0.9)))
  }
  out
}

.vk_title_html <- function(p, ctx) {
  st <- p$side_title
  if (!is.null(st)) {
    return(paste0("<span style='color:", p$col_down, "'>", .vk_html(.vk_fill(st$left, ctx)), "</span> ",
                  "<span style='font-size:", as.numeric(st$size %||% 10) * 0.92, "pt'>", .vk_html(.vk_fill(st$sep %||% "vs", ctx)), "</span> ",
                  "<span style='color:", p$col_up, "'>", .vk_html(.vk_fill(st$right, ctx)), "</span>"))
  }
  .vk_html(.vk_fill(p$title, ctx))
}

.vk_legend_theme <- function(p) {
  mode <- p$legend %||% "none"
  switch(mode,
    right = theme(legend.position = "right", legend.justification = c(0, 0.5)),
    bottom = theme(legend.position = "bottom", legend.justification = "left", legend.location = "plot", legend.direction = "horizontal",
                   legend.title.position = "top", legend.margin = margin(0, 0, 0, 0), legend.box.spacing = unit(2, "pt")),
    inline_topright = theme(legend.position = "inside", legend.position.inside = c(1, 1), legend.justification = c(1, 1)),
    inline_bottomleft = theme(legend.position = "inside", legend.position.inside = c(0.01, 0.01), legend.justification = c(0, 0)),
    theme(legend.position = "none"))
}

# -----------------------------------------------------------------------------
# Layouts
# -----------------------------------------------------------------------------
.vk_single <- function(d, p, ctx) {
  lim <- .vk_limits(d, p)
  lab <- select_labels(d, p)
  g <- ggplot() + .vk_cutoffs(p) + .vk_points(d, p, TRUE, ctx) + .vk_scales(p, lim) + .vk_theme(p) + .vk_mirror_theme(p) + .vk_legend_theme(p) +
    labs(x = .vk_html(.vk_fill(p$xlab, ctx)), y = .vk_html(.vk_fill(p$ylab, ctx))) + .vk_decor(p, ctx, lim)
  th <- .vk_title_html(p, ctx)
  if (nzchar(th)) {
    g <- g + labs(title = th)
    if (!is.null(p$side_title)) g <- g + theme(plot.title = element_markdown(size = as.numeric(p$side_title$size %||% 10), face = "plain", hjust = 0.5))
  }
  ft <- .vk_fill(p$footnote, ctx)
  if (nzchar(ft)) g <- g + labs(caption = .vk_html(ft))
  g <- g + .vk_repel(lab, p, lim, .vk_label_colors(lab, p))
  list(plot = g, labelled = lab$feature_id)
}

.vk_nice_ticks <- function(lo, hi, n = 4) {
  raw <- (hi - lo) / n; mag <- 10^floor(log10(raw))
  steps <- c(1, 2, 2.5, 5, 10) * mag; step <- steps[which.min(abs(steps - raw))]
  seq(ceiling(lo / step) * step, floor(hi / step) * step, by = step)
}

.vk_grid <- function(d, p, ctx) {
  contrasts <- unique(d$contrast[nzchar(d$contrast)])
  xc <- as.numeric(p$x_cutoff); yc <- as.numeric(p$y_cutoff)
  ex <- p$exclusive_text %||% "Detected\nonly in\nthis group"
  plots <- list(); labelled <- character(0)
  for (i in seq_along(contrasts)) {
    sub <- d[d$contrast == contrasts[i], , drop = FALSE]
    normal <- sub[!nzchar(sub$exclusive), , drop = FALSE]; if (!nrow(normal)) normal <- sub
    m <- max(max(abs(normal$x_val)) * 1.08, xc * 2.5)
    strip <- m * 0.16
    xlim <- c(-m - strip, m + strip)
    sub$x_val[sub$exclusive == "left"] <- xlim[1] + strip * 0.5
    sub$x_val[sub$exclusive == "right"] <- xlim[2] - strip * 0.5
    top <- max(sub$neg_log10_y) * 1.08
    lim <- list(x = xlim, y = c(-top * 0.035, top))
    tk <- .vk_nice_ticks(-m, m, 4); tk <- sort(unique(c(tk[abs(tk) >= xc * 2.2], -xc, 0, xc)))
    brks <- c(xlim[1] + strip * 0.5, tk, xlim[2] - strip * 0.5)
    labs_x <- c(ex, .vk_fmt(tk), ex)
    sc <- classify_volcano(sub, p)
    cctx <- .vk_ctx(.vk_counts(sc), p)
    lab <- select_labels(sc, p)
    labelled <- c(labelled, lab$feature_id)
    lr <- strsplit(contrasts[i], "|", fixed = TRUE)[[1]]
    hdr <- p$panel_header %||% "Expressed higher in"; hs <- as.numeric(p$panel_header_size %||% 7)
    lw <- .lw(as.numeric(p$cutoff_width)); col <- p$cutoff_color
    pp <- p; if (i > 1) pp$legend <- "none"
    g <- ggplot() +
      geom_vline(xintercept = c(-xc, 0, xc), colour = col, linewidth = lw) + geom_hline(yintercept = c(0, yc), colour = col, linewidth = lw) +
      .vk_points(sc, pp, i == 1, cctx) + .vk_scales(p, lim, x_labels = labs_x, x_breaks = brks) + .vk_theme(p) + .vk_legend_theme(pp) +
      theme(axis.text.x = element_text(size = as.numeric(p$tick_size) * 0.92, lineheight = 0.85), plot.margin = margin(26, 6, 4, 22)) +
      labs(x = .vk_html(.vk_fill(p$xlab, ctx)), y = .vk_html(.vk_fill(p$ylab, ctx))) +
      annotate("text", x = xlim[1], y = lim$y[2], label = paste0(hdr, "\n", trimws(lr[1])), hjust = 0, vjust = -0.25, size = .ts(hs), lineheight = 0.95, family = p$font_family) +
      annotate("text", x = xlim[2], y = lim$y[2], label = paste0(hdr, "\n", trimws(lr[2] %||% "")), hjust = 1, vjust = -0.25, size = .ts(hs), lineheight = 0.95, family = p$font_family)
    yt <- .vk_fill(p$y_cutoff_text, ctx)
    if (nzchar(yt)) g <- g + annotate("text", x = xlim[1] - 0.012 * diff(xlim), y = yc, label = yt, hjust = 1, vjust = 0,
                                      size = .ts(as.numeric(p$tick_size) * 0.9), lineheight = 0.85, family = p$font_family)
    g <- g + .vk_repel(lab, p, lim, .vk_label_colors(lab, p))
    plots[[i]] <- g
  }
  list(plot = patchwork::wrap_plots(plots, ncol = as.integer(p$panel_ncol %||% 2)), labelled = labelled)
}

.vk_clinical <- function(d, p, ctx) {
  lim <- .vk_limits(d, p)
  gc <- p$group_colors
  gmap <- setNames(lapply(gc, function(e) .vk_color(e[[2]], p)), vapply(gc, function(e) e[[1]], ""))
  d$col <- vapply(d$group, function(g) gmap[[g]] %||% p$col_ns, "")
  d$tri <- tolower(trimws(d$shape)) %in% c("true", "t", "yes", "1")
  dd <- as.numeric(p$point_size)
  brks <- NULL; labs_x <- NULL
  if (isTRUE(p$x_ticks_ratio)) {
    cands <- c(0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100)
    tk <- cands[log10(cands) >= lim$x[1] & log10(cands) <= lim$x[2]]
    brks <- log10(tk); labs_x <- ifelse(tk >= 0.1, formatC(tk, format = "f", digits = 1), as.character(tk))
  }
  lab <- select_labels(d, p)
  g <- ggplot() + .vk_cutoffs(p) +
    geom_point(data = d[!d$tri, ], aes(x_val, neg_log10_y), colour = d$col[!d$tri], shape = 16, stroke = 0, size = .size_pt(dd), alpha = as.numeric(p$point_alpha)) +
    geom_point(data = d[d$tri, ], aes(x_val, neg_log10_y), colour = d$col[d$tri], shape = 17, stroke = 0, size = .size_pt(dd * 1.15), alpha = as.numeric(p$point_alpha)) +
    .vk_scales(p, lim, x_labels = labs_x, x_breaks = brks) + .vk_theme(p) +
    theme(legend.position = "none", plot.margin = margin((1 - as.numeric(p$margin_top %||% 0.78)) * as.numeric(p$height) * 72, 6, 4, 4)) +
    labs(x = .vk_html(.vk_fill(p$xlab, ctx)), y = .vk_html(.vk_fill(p$ylab, ctx)))
  dt <- p$direction_text; fs <- as.numeric(p$direction_size %||% 8)
  zf <- (0 - lim$x[1]) / diff(lim$x)
  ay <- lim$y[2] + 0.08 * diff(lim$y); ty <- lim$y[2] + 0.13 * diff(lim$y)
  if (!is.null(dt$left)) g <- g + annotate("text", x = .vk_ax(lim, zf / 2, 0)$x, y = ty, label = dt$left, vjust = 0, size = .ts(fs), lineheight = 0.95, family = p$font_family) +
    annotate("segment", x = .vk_ax(lim, max(zf - 0.05, 0.02), 0)$x, xend = lim$x[1], y = ay, yend = ay, colour = "#A0A0A0", linewidth = .lw(2.2),
             arrow = arrow(length = unit(5, "pt"), type = "closed"))
  if (!is.null(dt$right)) g <- g + annotate("text", x = .vk_ax(lim, (zf + 1) / 2, 0)$x, y = ty, label = dt$right, vjust = 0, size = .ts(fs), lineheight = 0.95, family = p$font_family) +
    annotate("segment", x = .vk_ax(lim, min(zf + 0.05, 0.98), 0)$x, xend = lim$x[2], y = ay, yend = ay, colour = "#A0A0A0", linewidth = .lw(2.2),
             arrow = arrow(length = unit(5, "pt"), type = "closed"))
  fsl <- as.numeric(p$legend_size %||% 7); x0 <- 0.70; y <- 0.50; dy <- 0.072
  g <- g + annotate("richtext", x = .vk_ax(lim, x0, 0)$x, y = .vk_ax(lim, 0, y)$y, label = .vk_html(p$group_legend_title %||% ""), hjust = 0, size = .ts(fsl),
                    fill = NA, label.colour = NA, label.padding = unit(0, "pt"), family = p$font_family)
  y <- y - dy
  entries <- c(lapply(gc, function(e) list(e[[1]], .vk_color(e[[2]], p))), list(list(p$group_other_label %||% "NA", p$col_ns)))
  for (e in entries) {
    a <- .vk_ax(lim, x0 + 0.03, y); b <- .vk_ax(lim, x0 + 0.07, y)
    g <- g + annotate("point", x = a$x, y = a$y, colour = e[[2]], size = .size_pt(fsl * 0.62), shape = 16) +
      annotate("text", x = b$x, y = b$y, label = e[[1]], hjust = 0, size = .ts(fsl), family = p$font_family)
    y <- y - dy
  }
  g <- g + annotate("richtext", x = .vk_ax(lim, x0 - 0.02, 0)$x, y = .vk_ax(lim, 0, y)$y, label = .vk_html(p$shape_legend_title %||% ""), hjust = 0, size = .ts(fsl),
                    fill = NA, label.colour = NA, label.padding = unit(0, "pt"), family = p$font_family)
  y <- y - dy
  sl <- unlist(p$shape_labels %||% list("False", "True"))
  for (k in 1:2) {
    a <- .vk_ax(lim, x0 + 0.03, y); b <- .vk_ax(lim, x0 + 0.07, y)
    g <- g + annotate("point", x = a$x, y = a$y, colour = "#111111", size = .size_pt(fsl * 0.62), shape = c(16, 17)[k]) +
      annotate("text", x = b$x, y = b$y, label = sl[k], hjust = 0, size = .ts(fsl), family = p$font_family)
    y <- y - dy
  }
  g <- g + .vk_repel(lab, p, lim, .vk_label_colors(lab, p))
  list(plot = g, labelled = lab$feature_id)
}

.vk_complex <- function(d, p, ctx) {
  gc <- p$group_colors
  gmap <- setNames(lapply(gc, function(e) .vk_color(e[[2]], p)), vapply(gc, function(e) e[[1]], ""))
  pal <- c("#4E79A7", "#F28E2B", "#59A14F", "#B07AA1", "#76B7B2", "#EDC948", "#FF9DA7", "#9C755F")
  for (gname in sort(unique(d$group[nzchar(d$group)]))) if (is.null(gmap[[gname]])) gmap[[gname]] <- pal[(length(gmap) %% length(pal)) + 1]
  bg_groups <- vapply(gc, function(e) e[[1]], "")[vapply(gc, function(e) .vk_color(e[[2]], p) == p$col_ns, TRUE)]
  lim <- .vk_limits(d, p)
  xc <- as.numeric(p$x_cutoff); yc <- as.numeric(p$y_cutoff)
  sh <- p$shade %||% list(); side <- sh$side %||% "none"
  dd <- as.numeric(p$point_size)
  g <- ggplot()
  if (side %in% c("left", "right")) {
    x0 <- if (side == "left") lim$x[1] + 0.004 * diff(lim$x) else xc
    x1 <- if (side == "left") -xc else lim$x[2]
    g <- g + annotate("rect", xmin = x0, xmax = x1, ymin = yc, ymax = lim$y[2] - 0.004 * diff(lim$y), fill = sh$color %||% "#E6E6E6", colour = NA)
    if (!is.null(sh$text)) g <- g + annotate("text", x = x0 + 0.01 * diff(lim$x), y = lim$y[2] - 0.012 * diff(lim$y), label = sh$text, hjust = 0, vjust = 1,
                                             size = .ts(as.numeric(p$label_size)), lineheight = 0.9, family = p$font_family)
  }
  g <- g + .vk_cutoffs(p)
  d$col <- vapply(d$group, function(x) if (nzchar(x)) gmap[[x]] else p$col_ns, "")
  d$bg <- d$group %in% bg_groups | !nzchar(d$group)
  g <- g + geom_point(data = d[d$bg, ], aes(x_val, neg_log10_y), colour = d$col[d$bg], shape = 16, stroke = 0, size = .size_pt(dd * as.numeric(p$ns_point_scale))) +
    geom_point(data = d[!d$bg, ], aes(x_val, neg_log10_y), colour = d$col[!d$bg], shape = 16, stroke = 0, size = .size_pt(dd))
  leg <- Filter(function(e) length(e) > 2 && !is.null(e[[3]]), gc)
  if (length(leg) && !identical(p$legend, "none")) {
    fsl <- as.numeric(p$legend_size); yy <- 0.96
    for (e in leg) {
      nl <- length(strsplit(e[[3]], "\n")[[1]])
      a <- .vk_ax(lim, 0.655, yy); b <- .vk_ax(lim, 0.685, yy)
      g <- g + annotate("point", x = a$x, y = a$y, colour = .vk_color(e[[2]], p), size = .size_pt(dd * 1.15), shape = 16) +
        annotate("text", x = b$x, y = b$y, label = e[[3]], hjust = 0, vjust = 0.75 / nl + 0.15, size = .ts(fsl), lineheight = 0.9, family = p$font_family)
      yy <- yy - 0.075 * nl - 0.01
    }
  }
  lab <- select_labels(d, p)
  g <- g + .vk_scales(p, lim) + .vk_theme(p) + theme(legend.position = "none") +
    labs(x = .vk_html(.vk_fill(p$xlab, ctx)), y = .vk_html(.vk_fill(p$ylab, ctx)), title = .vk_title_html(p, ctx)) + .vk_decor(p, ctx, lim) +
    .vk_repel(lab, p, lim, .vk_label_colors(lab, p, gmap))
  # gene boxes on the enriched (shaded) side, derived from the data
  box_groups <- Filter(function(e) length(e) > 3 && !is.null(e[[4]]), gc)
  if (!is.null(p$box_order)) {
    ord <- unlist(p$box_order)
    box_groups <- box_groups[order(match(vapply(box_groups, function(e) e[[1]], ""), ord, nomatch = 99))]
  }
  chunks <- list()
  if (side %in% c("left", "right") && length(box_groups)) {
    enr <- d[d$neg_log10_y > yc & (if (side == "left") d$x_val <= -xc else d$x_val >= xc), , drop = FALSE]
    maxr <- as.integer(p$box_max_rows %||% 6)
    for (e in box_groups) {
      gg <- enr[enr$group == e[[1]], , drop = FALSE]; genes <- gg$feature_id[order(-gg$neg_log10_y)]
      if (!length(genes)) next
      parts <- split(genes, ceiling(seq_along(genes) / maxr))
      for (j in seq_along(parts)) chunks[[length(chunks) + 1]] <- list(group = e[[1]], genes = parts[[j]], cap = if (j == length(parts)) e[[4]] else NULL)
    }
  }
  if (length(chunks)) {
    n <- length(chunks); w <- 1 / n
    bd <- do.call(rbind, lapply(seq_len(n), function(k) {
      colk <- gmap[[chunks[[k]]$group]] %||% "#999999"
      data.frame(k = k, xmin = (k - 1) * w + 0.008, xmax = k * w - 0.008, fill = .vk_lighten(colk, if (colk == p$col_highlight) 0.86 else 0.72),
                 txt = paste(chunks[[k]]$genes, collapse = "\n"), cap = chunks[[k]]$cap %||% "", capcol = if (colk == p$col_highlight) "#111111" else colk,
                 stringsAsFactors = FALSE)
    }))
    fsb <- as.numeric(p$label_size)
    gb <- ggplot(bd) + geom_rect(aes(xmin = xmin, xmax = xmax, ymin = 0.16, ymax = 0.84), fill = bd$fill) +
      geom_text(aes(x = (xmin + xmax) / 2, y = 0.5, label = txt), size = .ts(fsb * 0.92), lineheight = 0.95, family = p$font_family) +
      geom_text(aes(x = (xmin + xmax) / 2, y = 0.12, label = cap), colour = bd$capcol, vjust = 1, size = .ts(fsb * 0.88), family = p$font_family) +
      annotate("text", x = 0, y = 1.0, label = p$boxes_title %||% "", hjust = 0, vjust = 1, size = .ts(fsb * 0.95), family = p$font_family) +
      coord_cartesian(xlim = c(0, 1), ylim = c(0, 1), expand = FALSE, clip = "off") + theme_void(base_family = p$font_family %||% "Arial")
    g <- patchwork::wrap_plots(g, gb, ncol = 1, heights = c(3.1, 1.2))
  }
  list(plot = g, labelled = lab$feature_id)
}

.vk_nice_round <- function(v) { if (v <= 0) return(1); mag <- 10^floor(log10(v)); round(v / mag) * mag }

.vk_bubble <- function(d, p, ctx) {
  lim <- .vk_limits(d, p)
  s <- ifelse(is.na(d$size), 0, d$size); smax <- max(s); if (smax <= 0) smax <- 1
  dmax <- as.numeric(p$bubble_max_size %||% 12); dd <- as.numeric(p$point_size)
  m <- max(abs(lim$x))
  ramp <- grDevices::colorRamp(c(p$col_down, p$col_ns, p$col_up))
  t01 <- pmin(pmax((d$x_val + m * 0.85) / (2 * m * 0.85), 0), 1)
  rgbm <- ramp(t01)
  d$fillc <- grDevices::rgb(rgbm[, 1], rgbm[, 2], rgbm[, 3], maxColorValue = 255)
  d$diam <- pmax(dd, dmax * sqrt(pmax(s, 0) / smax))
  d <- d[order(-s), , drop = FALSE]
  lab <- select_labels(d, p)
  g <- ggplot() + .vk_cutoffs(p) +
    geom_point(data = d, aes(x_val, neg_log10_y, size = .size_pt(diam)), fill = d$fillc, shape = 21, colour = p$point_edge_color %||% "#666666",
               stroke = .lw(as.numeric(p$point_edge_width %||% 0.8)), alpha = as.numeric(p$point_alpha)) + scale_size_identity() +
    .vk_scales(p, lim) + .vk_theme(p) +
    theme(legend.position = "none", plot.margin = margin((1 - as.numeric(p$margin_top %||% 0.66)) * as.numeric(p$height) * 72, 6,
                                                         max(4, as.numeric(p$margin_bottom %||% 0.26) * as.numeric(p$height) * 72 - 2.6 * as.numeric(p$axis_title_size)), 4)) +
    labs(x = .vk_html(.vk_fill(p$xlab, ctx)), y = .vk_html(.vk_fill(p$ylab, ctx)))
  t <- .vk_fill(p$title, ctx)
  fs <- as.numeric(p$legend_size %||% 7)
  if (nzchar(t)) g <- g + annotate("richtext", x = .vk_ax(lim, -0.08, 0)$x, y = .vk_ax(lim, 0, 1.05)$y, label = .vk_html(t), hjust = 0, vjust = 0,
                                   size = .ts(as.numeric(p$title_size)), fill = NA, label.colour = NA, label.padding = unit(0, "pt"), family = p$font_family)
  step <- .vk_nice_round(smax / 4); brk <- step * 1:3
  g <- g + annotate("text", x = .vk_ax(lim, 0.32, 0)$x, y = .vk_ax(lim, 0, 1.36)$y, label = p$size_legend_title %||% "", hjust = 1, size = .ts(fs * 1.08), lineheight = 0.9, family = p$font_family)
  for (k in seq_along(brk)) {
    bx <- 0.38 + (k - 1) * 0.22
    g <- g + annotate("point", x = .vk_ax(lim, bx, 0)$x, y = .vk_ax(lim, 0, 1.36)$y, shape = 21, fill = NA, colour = "#6E6E6E", stroke = .lw(0.9),
                      size = .size_pt(dmax * sqrt(brk[k] / smax))) +
      annotate("text", x = .vk_ax(lim, bx + 0.045, 0)$x, y = .vk_ax(lim, 0, 1.36)$y, label = formatC(brk[k], big.mark = ",", format = "d"), hjust = 0,
               size = .ts(fs * 1.08), family = p$font_family)
  }
  dt <- p$direction_text
  if (!is.null(dt)) {
    fsd <- as.numeric(p$direction_size %||% 8)
    g <- g + annotate("segment", x = .vk_ax(lim, -0.1, 0)$x, xend = lim$x[2], y = .vk_ax(lim, 0, -0.27)$y, yend = .vk_ax(lim, 0, -0.27)$y,
                      colour = "#2C3E50", linewidth = .lw(1.0), arrow = arrow(ends = "both", length = unit(4, "pt"), type = "closed")) +
      annotate("text", x = .vk_ax(lim, -0.08, 0)$x, y = .vk_ax(lim, 0, -0.31)$y, label = dt$left %||% "", hjust = 0, vjust = 1, size = .ts(fsd), lineheight = 0.95, family = p$font_family) +
      annotate("text", x = .vk_ax(lim, 0.98, 0)$x, y = .vk_ax(lim, 0, -0.31)$y, label = dt$right %||% "", hjust = 1, vjust = 1, size = .ts(fsd), lineheight = 0.95, family = p$font_family)
  }
  g <- g + .vk_repel(lab, p, lim, .vk_label_colors(lab, p), point_pad_pt = dmax * 0.3)
  list(plot = g, labelled = lab$feature_id)
}

plot_volcano <- function(d, template_id, params = list(), demo = FALSE) {
  tid <- resolve_template_id(template_id)
  p <- resolve_params(tid, params, demo)
  d <- classify_volcano(d, p)
  counts <- .vk_counts(d)
  ctx <- .vk_ctx(counts, p)
  layout <- p$layout %||% "single"
  warn <- character(0)
  why <- .vk_layout_ok(d, p)
  if (nzchar(why)) { warn <- paste0(why, "；已退回为通用单面板火山图。"); layout <- "single"; p$layout <- "single" }
  r <- switch(layout, grid = .vk_grid(d, p, ctx), clinical = .vk_clinical(d, p, ctx), complex = .vk_complex(d, p, ctx),
              bubble = .vk_bubble(d, p, ctx), .vk_single(d, p, ctx))
  list(plot = r$plot, template_id = tid, layout = layout, counts = counts, labelled = r$labelled, warnings = warn,
       width = as.numeric(p$width), height = as.numeric(p$height), params = p)
}

save_volcano <- function(res, path, dpi = 300) {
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
  opt <- list(template = "volcano_65487", out = "volcano.pdf", dpi = "300", demo = FALSE)
  i <- 1
  while (i <= length(args)) {
    a <- sub("^--", "", args[i])
    if (a == "demo") { opt$demo <- TRUE; i <- i + 1; next }
    if (a == "list") { print(volcano_templates(), row.names = FALSE); quit(status = 0) }
    opt[[gsub("-", "_", a)]] <- args[i + 1]; i <- i + 2
  }
  if (is.null(opt$input)) stop("--input is required")
  params <- if (!is.null(opt$params)) jsonlite::fromJSON(if (file.exists(opt$params)) readLines(opt$params, warn = FALSE) else opt$params, simplifyVector = FALSE) else list()
  design <- if (!is.null(opt$n1) && !is.null(opt$n2)) list(n_group1 = as.integer(opt$n1), n_group2 = as.integer(opt$n2)) else NULL
  dat <- tryCatch(load_volcano_data(opt$input, opt$col_feature, opt$col_x, opt$col_y, opt$y_kind, design),
                  error = function(e) { message(conditionMessage(e)); quit(status = 2) })
  for (w in dat$diag$warnings) message("WARNING: ", w)
  res <- plot_volcano(dat$data, opt$template, params, demo = isTRUE(opt$demo))
  for (w in res$warnings) message("WARNING: ", w)
  save_volcano(res, opt$out, dpi = as.integer(opt$dpi))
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
