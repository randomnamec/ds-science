#!/usr/bin/env Rscript
# =============================================================================
# ds-science publication WGCNA engine (R / ggplot2 + patchwork) — spec v2.0.0
# -----------------------------------------------------------------------------
# Single source of truth: ../spec/templates.json + ../spec/column_aliases.json
# (shared with ../python/wgcna_engine.py; same loader rules, same parameters,
#  same units: width/height in inches, fonts in pt).
#
# Public API
#   dat <- load_wgcna_data(path_or_text, col_module=NULL, col_trait=NULL,
#                          col_cor=NULL, col_pval=NULL, col_mm=NULL,
#                          col_gs=NULL, col_power=NULL, design=NULL)
#   res <- plot_wgcna(dat$data, "wgcna_49027", params=list(), demo=FALSE, design=NULL)
#   save_wgcna(res, "fig.pdf")     # pdf (cairo, embedded fonts) / png (ragg) / svg
#   wgcna_templates()              # data.frame of the 10 templates
#
# CLI: Rscript wgcna_engine.R --input moduleTraitCor.tsv --template wgcna_49027 --out fig.pdf [--demo]
# =============================================================================
suppressWarnings(suppressPackageStartupMessages({
  library(ggplot2)
  library(ggrepel)
  library(ggtext)
  library(jsonlite)
  library(patchwork)
  library(scales)
}))

if (!isTRUE(l10n_info()[["UTF-8"]])) {
  for (loc in c("en_US.UTF-8", "C.UTF-8", "zh_CN.UTF-8")) if (nzchar(suppressWarnings(Sys.setlocale("LC_CTYPE", loc)))) break
}

.wg_find_dir <- function() {
  o <- getOption("wgcna.skill_dir")
  if (!is.null(o)) return(o)
  e <- Sys.getenv("WGCNA_SKILL_DIR")
  if (nzchar(e)) return(e)
  for (i in rev(seq_len(sys.nframe()))) {
    of <- sys.frame(i)$ofile
    if (!is.null(of)) return(normalizePath(file.path(dirname(of), ".."), mustWork = FALSE))
  }
  f <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  if (length(f)) return(normalizePath(file.path(dirname(f[1]), ".."), mustWork = FALSE))
  getwd()
}
.WG_DIR <- .wg_find_dir()
.WGCNA_SPEC <- NULL
.WGCNA_ALIASES <- NULL

wgcna_spec <- function() {
  if (is.null(.WGCNA_SPEC)) .WGCNA_SPEC <<- jsonlite::fromJSON(file.path(.WG_DIR, "spec", "templates.json"), simplifyVector = FALSE)
  .WGCNA_SPEC
}
wgcna_aliases <- function() {
  if (is.null(.WGCNA_ALIASES)) .WGCNA_ALIASES <<- jsonlite::fromJSON(file.path(.WG_DIR, "spec", "column_aliases.json"), simplifyVector = FALSE)
  .WGCNA_ALIASES
}

`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a
.PT <- ggplot2::.pt                      # 2.845 (mm -> pt for text)
.size_pt <- function(d) d / (0.75 * .PT)  # point diameter (pt) -> ggplot size
.lw <- function(pt) pt / (.PT * 0.75)     # line width (pt) -> ggplot linewidth
.ts <- function(pt) pt / .PT              # font size (pt) -> geom_text size

wgcna_templates <- function() {
  tt <- wgcna_spec()$templates
  df <- data.frame(
    rank = vapply(tt, function(t) as.integer(t$rank), 1L),
    id = vapply(tt, function(t) t$id, ""),
    plot_id = vapply(tt, function(t) as.integer(t$plot_id), 1L),
    likes = vapply(tt, function(t) as.integer(t$likes), 1L),
    views = vapply(tt, function(t) as.integer(t$views %||% 0L), 1L),
    journal = vapply(tt, function(t) t$journal, ""),
    year = vapply(tt, function(t) as.integer(t$year), 1L),
    layout = vapply(tt, function(t) t$style$layout %||% "module_trait", ""),
    name = vapply(tt, function(t) t$name, ""),
    stringsAsFactors = FALSE
  )
  df[order(df$rank), ]
}

resolve_template_id <- function(id) {
  s <- as.character(id)
  for (t in wgcna_spec()$templates) {
    if (identical(s, t$id) || identical(s, as.character(t$plot_id)) || s %in% unlist(t$legacy_ids)) return(t$id)
  }
  stop(sprintf("未知模板 / unknown template: '%s'", s))
}

get_template <- function(id) {
  id <- resolve_template_id(id)
  Filter(function(t) t$id == id, wgcna_spec()$templates)[[1]]
}

.text_keys <- c("title", "subtitle", "xlab", "ylab", "footnote", "legend_title", "scale_text")
resolve_params <- function(id, params = NULL, demo = FALSE) {
  tpl <- get_template(id)
  p <- wgcna_spec()$defaults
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
# DataContract loader (identical rules to python/wgcna_engine.py)
# -----------------------------------------------------------------------------
.wg_norm <- function(s) gsub("[^a-z0-9]", "", tolower(as.character(s)))
.wg_is_num <- function(v) {
  s <- trimws(as.character(v))
  suppressWarnings(!is.na(as.numeric(s)) & is.finite(as.numeric(s)))
}

.WGCNA_COLOR_MAP <- c(
  turquoise = "#40E0D0", blue = "#2B6CB0", brown = "#8B4513", yellow = "#E6C229",
  green = "#2CA02C", red = "#D62728", black = "#222222", pink = "#F4A6C1",
  magenta = "#D81B60", purple = "#7B3294", greenyellow = "#A6D96A", tan = "#D2B48C",
  salmon = "#FA8072", cyan = "#00CED1", midnightblue = "#191970", lightcyan = "#B2EBF2",
  grey60 = "#999999", lightgreen = "#90EE90", lightyellow = "#FFF59D", royalblue = "#4169E1",
  darkred = "#8B0000", darkgreen = "#006400", darkturquoise = "#008B8B", darkgrey = "#555555",
  orange = "#F57C00", darkorange = "#E65100", white = "#F5F5F5", skyblue = "#87CEEB",
  saddlebrown = "#8B4513", steelblue = "#4682B4", paleturquoise = "#AFEEEE", violet = "#8E24AA",
  darkolivegreen = "#556B2F", darkmagenta = "#8B008B", sienna3 = "#CD6839", yellowgreen = "#9ACD32",
  skyblue3 = "#6CA6CD", mediumpurple3 = "#8968CD", lightsteelblue1 = "#CAE1FF", coral1 = "#FF7256",
  grey = "#9E9E9E", gray = "#9E9E9E", gold = "#FFD700", maroon = "#800000", navy = "#000080",
  teal = "#008080", olive = "#808000", lime = "#32CD32", indigo = "#4B0082", coral = "#FF7F50"
)

infer_module_color <- function(mod_name, explicit = NULL, default = "#40E0D0") {
  if (!is.null(explicit) && !is.na(explicit) && nzchar(trimws(explicit))) {
    e <- trimws(as.character(explicit))
    if (startsWith(e, "#")) return(e)
    el <- .wg_norm(e)
    if (el %in% names(.WGCNA_COLOR_MAP)) return(unname(.WGCNA_COLOR_MAP[[el]]))
  }
  if (is.null(mod_name) || is.na(mod_name) || !nzchar(trimws(mod_name))) return(default)
  s <- trimws(as.character(mod_name))
  if (startsWith(s, "#")) return(s)
  sl <- tolower(s)
  for (p in c("me_", "me-", "me ", "me", "module_", "module-", "module ")) {
    if (startsWith(sl, p) && nchar(sl) > nchar(p)) {
      sl <- trimws(substr(sl, nchar(p) + 1L, nchar(sl)))
      break
    }
  }
  sl_clean <- .wg_norm(sl)
  if (sl_clean %in% names(.WGCNA_COLOR_MAP)) return(unname(.WGCNA_COLOR_MAP[[sl_clean]]))
  for (cname in names(.WGCNA_COLOR_MAP)) {
    if (nchar(cname) >= 4 && grepl(cname, sl_clean, fixed = TRUE)) return(unname(.WGCNA_COLOR_MAP[[cname]]))
  }
  pal <- c("#40E0D0", "#2B6CB0", "#8B4513", "#E6C229", "#2CA02C", "#D62728", "#7B3294",
           "#F4A6C1", "#FA8072", "#D81B60", "#A6D96A", "#00CED1", "#D2B48C", "#F57C00")
  m <- regmatches(sl_clean, regexpr("[0-9]+", sl_clean))
  if (length(m) && nzchar(m)) {
    return(pal[(as.integer(m[1]) %% length(pal)) + 1L])
  }
  idx <- (sum(utf8ToInt(s)) %% length(pal)) + 1L
  pal[idx]
}

.wg_looks_like_module <- function(val) {
  s <- trimws(tolower(as.character(val)))
  if (!nzchar(s)) return(FALSE)
  if (startsWith(s, "me") && nchar(s) >= 3) return(TRUE)
  if (startsWith(s, "module") || startsWith(s, "gnmg") || grepl("^m[0-9]+$", s)) return(TRUE)
  sc <- gsub("^me[_-]?", "", s)
  sc <- .wg_norm(sc)
  sc %in% names(.WGCNA_COLOR_MAP)
}

.wg_read_table <- function(source) {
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
  if (nrow(body) == 0) stop("DataContractError: 输入表只有表头，没有数据行。")
  list(headers = headers, body = body)
}

.wg_match_exact <- function(headers, aliases, exclude = character(0)) {
  cand <- setdiff(headers, exclude)
  nm <- .wg_norm(cand)
  for (a in unlist(aliases)) {
    hit <- which(nm == .wg_norm(a))
    if (length(hit)) return(cand[hit[1]])
  }
  NULL
}

design_guardrail <- function(design) {
  if (is.null(design) || !length(design)) {
    return(list(
      level = "unknown",
      messages = "未提供总样本量 (n_samples)。WGCNA 官方指南 (Langfelder & Horvath) 要求至少 N >= 15 个生物学样本（推荐 N >= 20），请在 design 中提供 n_samples 以启用样本量检查。"
    ))
  }
  ns <- suppressWarnings(as.integer(design$n_samples %||% 0L))
  if ((is.na(ns) || ns <= 0L) && (!is.null(design$n_group1) || !is.null(design$n_group2))) {
    ns <- suppressWarnings(as.integer(design$n_group1 %||% 0L) + as.integer(design$n_group2 %||% 0L))
  }
  if (is.na(ns) || ns <= 0L) {
    return(list(level = "unknown", messages = "design 中的样本数缺失，已跳过样本量检查。"))
  }
  if (ns < 8L) {
    return(list(
      level = "block",
      messages = sprintf(paste0(
        "⛔ 样本量过少 (N = %d < 8)：WGCNA 官方作者 (Langfelder & Horvath) 明确指出，少于 8 个样本时基因共表达相关性充满随机假阳性噪声，",
        "无标度拓扑 (Scale-Free Topology) 无法收敛，严禁构建 WGCNA 网络。建议改用 DESeq2 / limma 差异表达分析配合普通层次聚类 (hclust)。"
      ), ns)
    ))
  }
  if (ns < 15L) {
    return(list(
      level = "caution",
      messages = sprintf(paste0(
        "⚠️ 样本量偏少 (N = %d < 15)：WGCNA 官方指南要求至少 N >= 15 个生物学样本（推荐 N >= 20）以获得稳定的模块特征基因 (Module Eigengene) 与模块-表型相关系数。",
        "请在图注中明确标注样本量并谨慎解释。"
      ), ns)
    ))
  }
  msgs <- if (ns < 20L) {
    sprintf("样本量 N = %d 满足 WGCNA 最低要求 (N >= 15)；若条件允许，N >= 20 可进一步提升模块稳健性。", ns)
  } else {
    sprintf("样本量 N = %d >= 20，满足 WGCNA 推荐样本量标准。", ns)
  }
  if (isTRUE(design$paired) || isTRUE(design$batch)) {
    msgs <- c(msgs, "配对/多批次设计：请确认在构建共表达矩阵前已用 limma::removeBatchEffect 或 ComBat 校正技术批次效应。")
  }
  list(level = "ok", messages = msgs)
}

.wg_map_columns <- function(headers, body, col_module = NULL, col_trait = NULL, col_cor = NULL,
                            col_pval = NULL, col_mm = NULL, col_gs = NULL, col_power = NULL) {
  al <- wgcna_aliases()
  for (nm in c("col_module", "col_trait", "col_cor", "col_pval", "col_mm", "col_gs", "col_power")) {
    v <- get(nm)
    if (!is.null(v) && nzchar(v) && !(v %in% headers)) {
      stop(sprintf("DataContractError: 指定的列 %s='%s' 不在表头中。当前表头：%s", nm, v, paste(headers, collapse = ", ")))
    }
  }
  used <- character(0)
  warn <- character(0)

  # 1. soft_power
  c_pow <- if (!is.null(col_power) && nzchar(col_power)) col_power else .wg_match_exact(headers, al$power, used)
  c_r2 <- .wg_match_exact(headers, al$sft_r2, used)
  c_mk <- .wg_match_exact(headers, al$mean_k, used)
  if (!is.null(c_pow) && !is.null(c_r2) && !is.null(c_mk)) {
    return(list(
      data_kind = "soft_power",
      mapped_columns = list(power = c_pow, sft_r2 = c_r2, mean_k = c_mk),
      optional = list(),
      warnings = warn
    ))
  }

  # 2. gs_mm
  c_mm <- if (!is.null(col_mm) && nzchar(col_mm)) col_mm else .wg_match_exact(headers, al$mm, used)
  c_gs <- if (!is.null(col_gs) && nzchar(col_gs)) col_gs else .wg_match_exact(headers, al$gs, used)
  if (!is.null(c_mm) && !is.null(c_gs)) {
    used <- c(used, c_mm, c_gs)
    c_gene <- .wg_match_exact(headers, al$gene, used) %||% (if ("" %in% headers) "" else NULL)
    if (!is.null(c_gene)) used <- c(used, c_gene)
    c_mod <- if (!is.null(col_module) && nzchar(col_module)) col_module else .wg_match_exact(headers, al$module, used)
    if (!is.null(c_mod)) used <- c(used, c_mod)
    c_pv <- if (!is.null(col_pval) && nzchar(col_pval)) col_pval else .wg_match_exact(headers, al$pval, used)
    c_mcol <- .wg_match_exact(headers, al$module_color, used)
    c_lab <- .wg_match_exact(headers, al$optional$label, used)
    return(list(
      data_kind = "gs_mm",
      mapped_columns = list(gene = c_gene, mm = c_mm, gs = c_gs, module = c_mod, pval = c_pv),
      optional = list(module_color = c_mcol, label = c_lab),
      warnings = warn
    ))
  }

  # 3. Module column
  c_mod <- if (!is.null(col_module) && nzchar(col_module)) col_module else .wg_match_exact(headers, al$module, used)
  if (is.null(c_mod) && ("" %in% headers) && nrow(body) > 0) {
    vals <- body[[1]][seq_len(min(20, nrow(body)))]
    if (length(vals) && sum(vapply(vals, .wg_looks_like_module, TRUE)) >= 0.5 * length(vals)) c_mod <- ""
  }
  if (!is.null(c_mod)) used <- c(used, c_mod)

  c_trait <- if (!is.null(col_trait) && nzchar(col_trait)) col_trait else .wg_match_exact(headers, al$trait, used)
  if (!is.null(c_trait)) used <- c(used, c_trait)
  c_cor <- if (!is.null(col_cor) && nzchar(col_cor)) col_cor else .wg_match_exact(headers, al$cor, used)
  if (!is.null(c_cor)) used <- c(used, c_cor)
  c_pval <- if (!is.null(col_pval) && nzchar(col_pval)) col_pval else .wg_match_exact(headers, al$pval, used)
  if (!is.null(c_pval)) used <- c(used, c_pval)
  c_nl10 <- .wg_match_exact(headers, al$neg_log10_p, used); if (!is.null(c_nl10)) used <- c(used, c_nl10)
  c_eg <- .wg_match_exact(headers, al$eigengene, used); if (!is.null(c_eg)) used <- c(used, c_eg)
  c_pw <- .wg_match_exact(headers, al$pathway, used); if (!is.null(c_pw)) used <- c(used, c_pw)
  c_gene <- .wg_match_exact(headers, al$gene, used); if (!is.null(c_gene)) used <- c(used, c_gene)
  c_ng <- .wg_match_exact(headers, al$n_genes, used); if (!is.null(c_ng)) used <- c(used, c_ng)
  c_mcol <- .wg_match_exact(headers, al$module_color, used); if (!is.null(c_mcol)) used <- c(used, c_mcol)

  opt <- list()
  for (k in names(al$optional)) {
    hit <- .wg_match_exact(headers, al$optional[[k]], used)
    if (!is.null(hit)) { opt[[k]] <- hit; used <- c(used, hit) }
  }
  if (!is.null(c_mcol)) opt$module_color <- c_mcol
  if (!is.null(c_ng)) opt$n_genes <- c_ng
  if (!is.null(c_pw)) opt$pathway <- c_pw
  if (!is.null(c_gene)) opt$gene <- c_gene
  if (!is.null(c_nl10)) opt$neg_log10_p <- c_nl10
  if (!is.null(c_eg)) opt$eigengene <- c_eg

  if (!is.null(c_mod) && !is.null(opt$x) && !is.null(opt$y) && is.null(c_cor)) {
    g_vals <- if (!is.null(opt$group)) body[[which(headers == opt$group)[1]]][seq_len(min(10, nrow(body)))] else character(0)
    dk <- if (!is.null(c_pw) || (length(g_vals) && any(!(g_vals %in% c("leaf", "branch"))))) "hub_network" else "dendrogram"
    return(list(
      data_kind = dk,
      mapped_columns = list(module = c_mod, gene = c_gene, x = opt$x, y = opt$y),
      optional = opt,
      warnings = warn
    ))
  }

  if (!is.null(c_mod) && !is.null(c_pw) && (!is.null(c_nl10) || !is.null(c_pval)) && is.null(c_cor)) {
    return(list(
      data_kind = "module_enrichment",
      mapped_columns = list(module = c_mod, pathway = c_pw, pval = c_pval %||% c_nl10),
      optional = opt,
      warnings = warn
    ))
  }

  if (!is.null(c_mod) && !is.null(c_eg) && is.null(c_cor)) {
    return(list(
      data_kind = "eigengene_bar",
      mapped_columns = list(module = c_mod, trait = c_trait, eigengene = c_eg),
      optional = opt,
      warnings = warn
    ))
  }

  if (!is.null(c_mod) && !is.null(c_cor)) {
    return(list(
      data_kind = "module_trait",
      mapped_columns = list(module = c_mod, trait = c_trait, cor = c_cor, pval = c_pval),
      optional = opt,
      warnings = warn
    ))
  }

  if (!is.null(c_mod) && nrow(body) > 0) {
    mod_idx <- which(headers == c_mod)[1]
    mod_vals <- trimws(as.character(body[[mod_idx]][seq_len(min(20, nrow(body)))]))
    mod_vals <- mod_vals[nzchar(mod_vals)]
    if (length(mod_vals) && (c_mod != "" || sum(vapply(mod_vals, .wg_looks_like_module, TRUE)) >= 0.5 * length(mod_vals))) {
      wide_traits <- character(0)
      for (h in headers) {
        if (identical(h, c_mod) || (h %in% used) || !nzchar(h)) next
        idx_h <- which(headers == h)[1]
        vals <- trimws(as.character(body[[idx_h]][seq_len(min(20, nrow(body)))]))
        vals <- vals[nzchar(vals)]
        if (length(vals) && sum(.wg_is_num(vals)) >= 0.8 * length(vals)) wide_traits <- c(wide_traits, h)
      }
      if (length(wide_traits) >= 2) {
        warn <- c(warn, sprintf("检测到宽表格式 WGCNA 模块x表型矩阵（模块列 '%s'，表型列 %s），已自动展开为长表。", c_mod, paste(wide_traits, collapse = ", ")))
        return(list(
          data_kind = "module_trait_wide",
          mapped_columns = list(module = c_mod, wide_traits = wide_traits),
          optional = opt,
          warnings = warn
        ))
      }
    }
  }

  stop(paste0(
    "DataContractError: 找不到 WGCNA 所需的核心列（无法识别为模块-表型相关表 [module, trait, cor]、",
    "GS-vs-MM 散点表 [mm/kME, gs]、模块特征基因表达表 [module, eigengeneExp] 或软阈值诊断表 [Power, SFT.R.sq, mean.k.]）。",
    "当前表头：", paste(headers, collapse = ", "), "。请检查输入表或手动指定列映射。"
  ))
}

load_wgcna_data <- function(source, col_module = NULL, col_trait = NULL, col_cor = NULL,
                            col_pval = NULL, col_mm = NULL, col_gs = NULL, col_power = NULL,
                            design = NULL) {
  tb <- .wg_read_table(source)
  headers <- tb$headers; body <- tb$body
  m <- .wg_map_columns(headers, body, col_module, col_trait, col_cor, col_pval, col_mm, col_gs, col_power)
  dk <- m$data_kind
  warn <- m$warnings
  opt <- m$optional
  mp <- m$mapped_columns

  col_v <- function(name, default = "") {
    if (is.null(name) || !(name %in% headers)) return(rep(default, nrow(body)))
    i <- which(headers == name)[1]
    trimws(as.character(body[[i]]))
  }
  num_v <- function(name, default = 0.0) {
    s <- col_v(name, "")
    v <- suppressWarnings(as.numeric(s))
    ifelse(is.na(v) | !is.finite(v), default, v)
  }

  dropped <- 0L
  if (dk == "soft_power") {
    ok <- .wg_is_num(col_v(mp$power)) & .wg_is_num(col_v(mp$sft_r2)) & .wg_is_num(col_v(mp$mean_k))
    dropped <- sum(!ok)
    d <- data.frame(
      data_kind = rep("soft_power", sum(ok)),
      power = num_v(mp$power)[ok],
      sft_r2 = num_v(mp$sft_r2)[ok],
      mean_k = num_v(mp$mean_k)[ok],
      stringsAsFactors = FALSE
    )
  } else if (dk == "gs_mm") {
    ok <- .wg_is_num(col_v(mp$mm)) & .wg_is_num(col_v(mp$gs))
    dropped <- sum(!ok)
    mods <- col_v(mp$module, "blue")[ok]
    mods[!nzchar(mods)] <- "blue"
    mcols_raw <- col_v(opt$module_color, "")[ok]
    mcols <- vapply(seq_along(mods), function(i) infer_module_color(mods[i], mcols_raw[i]), "")
    genes <- col_v(mp$gene, "")[ok]
    genes[!nzchar(genes)] <- paste0("Gene_", which(!nzchar(genes)))
    d <- data.frame(
      data_kind = rep("gs_mm", sum(ok)),
      gene = genes,
      mm = num_v(mp$mm)[ok],
      gs = num_v(mp$gs)[ok],
      module = mods,
      module_color = mcols,
      pval = num_v(mp$pval, 0.05)[ok],
      label = col_v(opt$label, "")[ok],
      stringsAsFactors = FALSE
    )
  } else if (dk == "module_trait_wide") {
    mods_all <- col_v(mp$module, "")
    mcol_all <- col_v(opt$module_color, "")
    ng_all <- as.integer(num_v(opt$n_genes, 150))
    rows_list <- list()
    for (i in seq_len(nrow(body))) {
      mod <- mods_all[i]
      if (!nzchar(mod)) { dropped <- dropped + 1L; next }
      mc <- infer_module_color(mod, mcol_all[i])
      for (tr in mp$wide_traits) {
        sv <- col_v(tr)[i]
        if (!.wg_is_num(sv)) next
        cv <- as.numeric(sv)
        t_stat <- abs(cv) * sqrt(22.0 / max(1e-6, 1.0 - min(0.9999, cv * cv)))
        pv <- max(1e-6, exp(-0.75 * t_stat * t_stat))
        rows_list[[length(rows_list) + 1L]] <- data.frame(
          data_kind = "module_trait", group = "heatmap", module = mod, trait = tr,
          cor = cv, pval = pv, neg_log10_p = -log10(pv), n_genes = ng_all[i],
          module_color = mc, label = "", eigengene = cv, replicates = "",
          stringsAsFactors = FALSE
        )
      }
    }
    d <- if (length(rows_list)) do.call(rbind, rows_list) else data.frame()
    dk <- "module_trait"
  } else if (dk == "module_enrichment") {
    mods <- col_v(mp$module, "")
    pws <- col_v(mp$pathway, "")
    ok <- nzchar(mods) & nzchar(pws)
    dropped <- sum(!ok)
    nlq <- num_v(opt$neg_log10_p, -1.0)[ok]
    pv <- num_v(mp$pval, 0.01)[ok]
    nlq <- ifelse(nlq < 0, ifelse(pv <= 1.0, -log10(pmax(pv, 1e-300)), pv), nlq)
    mcol_raw <- col_v(opt$module_color, "")[ok]
    mcols <- vapply(seq_along(mods[ok]), function(i) infer_module_color(mods[ok][i], mcol_raw[i]), "")
    d <- data.frame(
      data_kind = rep("module_enrichment", sum(ok)),
      module = mods[ok],
      pathway = pws[ok],
      neg_log10_p = nlq,
      pval = pv,
      module_color = mcols,
      stringsAsFactors = FALSE
    )
  } else if (dk == "eigengene_bar") {
    ok <- .wg_is_num(col_v(mp$eigengene))
    dropped <- sum(!ok)
    mods <- col_v(mp$module, "Module 1")[ok]
    mods[!nzchar(mods)] <- "Module 1"
    trs <- col_v(mp$trait, "")[ok]
    trs[!nzchar(trs)] <- sprintf("S%02d", which(!nzchar(trs)))
    mcol_raw <- col_v(opt$module_color, "")[ok]
    mcols <- vapply(seq_along(mods), function(i) infer_module_color(mods[i], mcol_raw[i], "#A6D9E7"), "")
    d <- data.frame(
      data_kind = rep("eigengene_bar", sum(ok)),
      module = mods,
      trait = trs,
      eigengene = num_v(mp$eigengene)[ok],
      sd = num_v(opt$sd, 0.0)[ok],
      replicates = col_v(opt$replicates, "")[ok],
      pathway = col_v(opt$pathway, "")[ok],
      module_color = mcols,
      stringsAsFactors = FALSE
    )
  } else if (dk %in% c("dendrogram", "hub_network")) {
    mods <- col_v(mp$module, "")
    mcol_raw <- col_v(opt$module_color, "")
    mcols <- vapply(seq_along(mods), function(i) infer_module_color(mods[i], mcol_raw[i]), "")
    grp <- col_v(opt$group, "leaf")
    grp[!nzchar(grp)] <- "leaf"
    genes <- col_v(mp$gene, "")
    genes[!nzchar(genes)] <- sprintf("G%04d", which(!nzchar(genes)))
    d <- data.frame(
      data_kind = rep(dk, nrow(body)),
      group = grp,
      gene = genes,
      module = mods,
      module_color = mcols,
      x = num_v(mp$x, 0.0),
      y = num_v(mp$y, 0.5),
      xend = num_v(opt$xend, 0.0),
      yend = num_v(opt$yend, 0.5),
      pathway = col_v(opt$pathway, ""),
      track2 = col_v(opt$track2, ""),
      track3 = col_v(opt$track3, ""),
      track4 = col_v(opt$track4, ""),
      stringsAsFactors = FALSE
    )
  } else {
    mods <- col_v(mp$module, "")
    ok <- nzchar(mods) & .wg_is_num(col_v(mp$cor))
    dropped <- sum(!ok)
    cv <- num_v(mp$cor)[ok]
    pv <- num_v(mp$pval, 0.05)[ok]
    nl10_raw <- col_v(opt$neg_log10_p, "")[ok]
    nl10 <- ifelse(.wg_is_num(nl10_raw), suppressWarnings(as.numeric(nl10_raw)), ifelse(pv > 0 & pv <= 1, -log10(pmax(pv, 1e-300)), 0.0))
    mcol_raw <- col_v(opt$module_color, "")[ok]
    mcols <- vapply(seq_along(mods[ok]), function(i) infer_module_color(mods[ok][i], mcol_raw[i]), "")
    grp <- col_v(opt$group, "heatmap")[ok]
    grp[!nzchar(grp)] <- "heatmap"
    trs <- col_v(mp$trait, "")[ok]
    trs[!nzchar(trs)] <- paste0("Trait_", which(!nzchar(trs)))
    d <- data.frame(
      data_kind = rep("module_trait", sum(ok)),
      group = grp,
      module = mods[ok],
      trait = trs,
      cor = cv,
      pval = pv,
      neg_log10_p = nl10,
      n_genes = as.integer(num_v(opt$n_genes, 150)[ok]),
      module_color = mcols,
      label = col_v(opt$label, "")[ok],
      eigengene = num_v(opt$eigengene, cv)[ok],
      replicates = col_v(opt$replicates, "")[ok],
      x = num_v(opt$x, 0.0)[ok],
      y = num_v(opt$y, 0.5)[ok],
      xend = num_v(opt$xend, 0.0)[ok],
      yend = num_v(opt$yend, 0.5)[ok],
      stringsAsFactors = FALSE
    )
  }

  if (nrow(d) == 0) {
    stop(sprintf("DataContractError: 输入表中没有任何有效数值行（共 %d 行）。请检查列映射。", nrow(body)))
  }
  if (dropped > 0 && !(dk %in% c("dendrogram", "hub_network"))) {
    warn <- c(warn, sprintf("剔除了 %d 行非数值或缺失行，保留 %d 行。", dropped, nrow(d)))
  }

  g <- design_guardrail(design)
  warn <- c(warn, g$messages)
  rownames(d) <- NULL
  list(
    data = d,
    diag = list(
      n_input_rows = nrow(body),
      n_rows = nrow(d),
      n_dropped = dropped,
      data_kind = dk,
      mapped_columns = mp,
      optional_columns = opt,
      available_columns = headers,
      warnings = warn,
      guardrail = g$level
    )
  )
}

load_demo <- function(template_id = "wgcna_49027") {
  tpl <- get_template(template_id)
  load_wgcna_data(file.path(.WG_DIR, "datasets", tpl$demo_dataset))
}

# -----------------------------------------------------------------------------
# Dynamic Statistics & Markup Helpers
# -----------------------------------------------------------------------------
.wg_pearson <- function(xs, ys) {
  ok <- !is.na(xs) & !is.na(ys) & is.finite(xs) & is.finite(ys)
  xs <- xs[ok]; ys <- ys[ok]
  n <- length(xs)
  if (n < 3 || stats::sd(xs) < 1e-12 || stats::sd(ys) < 1e-12) return(list(r = 0.0, p = 1.0))
  r <- stats::cor(xs, ys)
  r_clip <- max(-0.999999, min(0.999999, r))
  t_stat <- abs(r_clip) * sqrt((n - 2.0) / (1.0 - r_clip * r_clip))
  p <- 2.0 * stats::pnorm(-t_stat)
  list(r = r, p = max(p, 1e-300))
}

compute_summary_stats <- function(d, p) {
  dk <- if (nrow(d) > 0 && "data_kind" %in% names(d)) d$data_kind[1] else "module_trait"
  p_cut <- as.numeric(p$p_cutoff %||% 0.05)
  if (dk == "gs_mm") {
    pr <- .wg_pearson(d$mm, d$gs)
    mm_cut <- as.numeric(p$mm_cutoff %||% 0.8)
    gs_cut <- as.numeric(p$gs_cutoff %||% 0.2)
    n_sig <- sum(abs(d$mm) >= mm_cut & abs(d$gs) >= gs_cut, na.rm = TRUE)
    mods <- unique(d$module[nzchar(d$module)])
    return(list(n_modules = length(mods), n_genes = nrow(d), n_sig = n_sig,
                r = sprintf("%.2f", pr$r), p = sprintf("%.1e", pr$p)))
  }
  if (dk == "soft_power") {
    sft_cut <- as.numeric(p$sft_cutoff %||% 0.85)
    passing <- d[d$sft_r2 >= sft_cut, , drop = FALSE]
    best <- if (nrow(passing) > 0) passing[1, ] else d[which.max(d$sft_r2), ]
    return(list(n_modules = nrow(d), n_genes = as.integer(best$power), n_sig = nrow(passing),
                r = sprintf("%.2f", best$sft_r2), p = sprintf("%d", as.integer(best$power))))
  }
  if (dk == "module_enrichment") {
    mods <- unique(d$module[nzchar(d$module)])
    pws <- unique(d$pathway[nzchar(d$pathway)])
    return(list(n_modules = length(mods), n_genes = length(pws), n_sig = nrow(d), r = "0.00", p = "1e-10"))
  }
  if (dk == "eigengene_bar") {
    mods <- unique(d$module[nzchar(d$module)])
    return(list(n_modules = length(mods), n_genes = nrow(d),
                n_sig = sum(abs(d$eigengene) >= 0.1, na.rm = TRUE),
                r = sprintf("%.2f", max(abs(d$eigengene), 0.0, na.rm = TRUE)),
                p = sprintf("%g", p_cut)))
  }
  if (dk %in% c("dendrogram", "hub_network")) {
    leaves <- d[d$group != "branch", , drop = FALSE]
    mods <- unique(leaves$module[nzchar(leaves$module) & leaves$module != "tree"])
    return(list(n_modules = length(mods), n_genes = nrow(leaves), n_sig = length(mods), r = "0.85", p = "1e-5"))
  }
  hm <- d[d$group %in% c("heatmap", "trait_cor", "expression", ""), , drop = FALSE]
  if (nrow(hm) == 0) hm <- d
  mods <- unique(hm$module[nzchar(hm$module) & hm$module != "tree"])
  gmap <- hm[!duplicated(hm$module), , drop = FALSE]
  n_genes <- if ("n_genes" %in% names(gmap) && any(gmap$n_genes > 0)) sum(gmap$n_genes) else nrow(hm)
  n_sig <- sum(hm$pval <= p_cut | hm$label %in% c("*", "**", "***", "****"), na.rm = TRUE)
  best_idx <- if (nrow(hm) > 0) which.max(abs(hm$cor)) else 1L
  best_cor <- if (nrow(hm) > 0) hm$cor[best_idx] else 0.0
  best_p <- if (nrow(hm) > 0) hm$pval[best_idx] else 1.0
  list(n_modules = length(mods), n_genes = n_genes, n_sig = n_sig,
       r = sprintf("%.2f", best_cor), p = sprintf("%.2g", best_p))
}

.wg_ctx <- function(stats, p, design = NULL) {
  ctx <- lapply(stats, function(v) if (is.integer(v) || is.numeric(v)) formatC(as.integer(v), big.mark = ",", format = "d") else as.character(v))
  ns <- if (!is.null(design)) (design$n_samples %||% ((design$n_group1 %||% 0L) + (design$n_group2 %||% 0L))) else 24L
  if (is.null(ns) || ns <= 0L) ns <- 24L
  ctx$n_samples <- as.character(ns)
  ctx$p_cutoff <- sprintf("%g", as.numeric(p$p_cutoff %||% 0.05))
  ctx
}

.wg_fill <- function(text, ctx) {
  if (is.null(text) || !length(text)) return("")
  text <- as.character(text)
  for (k in names(ctx)) text <- gsub(paste0("{", k, "}"), as.character(ctx[[k]]), text, fixed = TRUE)
  text
}

.wg_clean_markup <- function(text) {
  if (is.null(text) || !length(text)) return("")
  x <- gsub("_\\{([^}]*)\\}", "\\1", as.character(text))
  x <- gsub("\\^\\{([^}]*)\\}", "^\\1", x)
  gsub("\\*([^*\n]+)\\*", "\\1", x)
}

format_cell_text <- function(cor_val, p_val, label, fmt_mode, p_cutoff = 0.05) {
  if (identical(fmt_mode, "none")) return("")
  if (identical(fmt_mode, "cor_pval")) {
    p_str <- if (p_val < 0.001) sprintf("%.1e", p_val) else sprintf("%.2g", p_val)
    return(sprintf("%.2f\n(%s)", cor_val, p_str))
  }
  if (identical(fmt_mode, "cor")) return(sprintf("%.2f", cor_val))
  if (identical(fmt_mode, "pval_4dec")) return(sprintf("%.4f", p_val))
  if (identical(fmt_mode, "stars")) {
    if (!is.null(label) && nzchar(label)) return(label)
    if (p_val <= 0.0001) return("****")
    if (p_val <= 0.001) return("***")
    if (p_val <= 0.01) return("**")
    if (p_val <= p_cutoff) return("*")
    return("")
  }
  label %||% ""
}

# -----------------------------------------------------------------------------
# Layout Renderers (10 reference figure Templates + 4 Core WGCNA Layouts)
# -----------------------------------------------------------------------------

# Rank #1 wgcna_49027: Module-pathway enrichment bubble plot (Nat Commun 2025 Fig 2b)
.wg_render_module_enrichment_dot <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  mods <- unique(d$module[nzchar(d$module)])
  pws <- unique(d$pathway[nzchar(d$pathway)])
  d$mod_f <- factor(d$module, levels = mods)
  d$pw_f <- factor(d$pathway, levels = rev(pws))
  base_d <- as.numeric(p$point_size %||% 7.5)
  d$pt_sz <- .size_pt(base_d * sqrt(pmax(d$neg_log10_p, 5.0) / 30.0))

  g <- ggplot(d, aes(x = mod_f, y = pw_f)) +
    geom_point(aes(size = pt_sz, colour = module_color), alpha = as.numeric(p$point_alpha %||% 1.0)) +
    scale_colour_identity() +
    scale_size_identity(
      name = .wg_clean_markup(.wg_fill(p$legend_title %||% "-log10(q-value)", ctx)),
      breaks = .size_pt(base_d * sqrt(c(75, 50, 25) / 30.0)),
      labels = c("75", "50", "25"),
      guide = "legend"
    ) +
    labs(title = if (nzchar(.wg_fill(p$title, ctx))) .wg_clean_markup(.wg_fill(p$title, ctx)) else NULL, x = NULL, y = NULL) +
    theme_bw(base_family = fam) +
    theme(
      plot.title = element_text(size = as.numeric(p$title_size %||% 9.5), face = "bold", hjust = 0.5),
      axis.text.x = element_text(size = as.numeric(p$tick_size %||% 7.5), angle = 45, hjust = 1, colour = "#111111"),
      axis.text.y = element_text(size = as.numeric(p$tick_size %||% 7.5), colour = "#111111"),
      panel.grid.major = element_line(colour = "#EBEBEB", linewidth = 0.35),
      panel.grid.minor = element_blank(),
      panel.border = element_rect(colour = p$frame_color %||% "#333333", fill = NA, linewidth = .lw(as.numeric(p$axis_line_width %||% 0.7))),
      legend.position = "bottom",
      legend.title = element_text(size = as.numeric(p$legend_size %||% 8.0)),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 8.0)),
      plot.margin = margin(6, 10, 6, 8)
    )
  list(plot = g, labelled = utils::head(mods, 10))
}

.wg_extract_dendrogram <- function(d) {
  leaves <- d[d$group == "leaf", , drop = FALSE]
  branches <- d[d$group == "branch", , drop = FALSE]
  if (nrow(leaves) > 0 && nrow(branches) > 0) return(list(leaves = leaves, branches = branches))
  mods <- unique(d$module[nzchar(d$module) & d$module != "tree"])
  if (!length(mods)) mods <- c("turquoise", "blue", "brown", "yellow", "green", "red")
  n_tot <- 200L
  xs <- (seq_len(n_tot) - 0.5) / n_tot
  m_vec <- mods[pmin(length(mods), floor(xs * length(mods)) + 1L)]
  col_vec <- vapply(m_vec, infer_module_color, "")
  ys <- 0.52 + 0.22 * abs(((xs * length(mods)) %% 1.0) - 0.5)
  leaves <- data.frame(x = xs, y = ys, module = m_vec, module_color = col_vec,
                       track2 = col_vec, track3 = col_vec, track4 = col_vec, stringsAsFactors = FALSE)
  branches <- data.frame(x = xs, y = ys, xend = xs, yend = pmin(0.95, ys + 0.18), stringsAsFactors = FALSE)
  list(leaves = leaves, branches = branches)
}

# Rank #2 wgcna_2759: Cluster dendrogram + Modules bar + 100 genes scale bar (Cell 2024 Fig 1a)
.wg_render_dendrogram <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  dd <- .wg_extract_dendrogram(d)
  leaves <- dd$leaves; branches <- dd$branches
  comb <- data.frame(x = leaves$x, y = leaves$y, xend = leaves$x, yend = pmin(0.84, leaves$y + 0.08))
  segs <- rbind(branches[, c("x", "y", "xend", "yend")], comb)
  vgrid <- data.frame(gx = seq(0.02, 0.98, length.out = 42))

  p_tree <- ggplot() +
    geom_segment(data = vgrid, aes(x = gx, xend = gx, y = 0.455, yend = 0.80),
                 colour = "#444444", linetype = "dotted", linewidth = 0.3) +
    geom_segment(data = segs, aes(x = x, y = y, xend = xend, yend = yend),
                 colour = "#000000", linewidth = 0.35) +
    scale_x_continuous(limits = c(-0.02, 1.01), expand = c(0, 0)) +
    scale_y_continuous(limits = c(0.44, 1.02), breaks = seq(0.5, 1.0, by = 0.1), expand = c(0, 0)) +
    labs(x = NULL, y = .wg_fill(p$ylab %||% "Dissimilarity", ctx)) +
    theme_classic(base_family = fam) +
    theme(
      axis.line.x = element_blank(), axis.ticks.x = element_blank(), axis.text.x = element_blank(),
      axis.text.y = element_text(size = as.numeric(p$tick_size %||% 8.5), colour = "#111111"),
      axis.title.y = element_text(size = as.numeric(p$axis_title_size %||% 9.5)),
      plot.margin = margin(6, 8, 0, 8)
    )

  w <- 1.0 / max(nrow(leaves), 1L)
  leaves$x0 <- (seq_len(nrow(leaves)) - 0.5) * w
  p_bar <- ggplot(leaves, aes(x = x0, y = 1, fill = module_color)) +
    geom_tile(width = w * 1.05, height = 1.0) +
    scale_fill_identity() +
    scale_x_continuous(limits = c(-0.02, 1.01), expand = c(0, 0)) +
    scale_y_continuous(breaks = 1, labels = .wg_fill(p$xlab %||% "Modules", ctx)) +
    labs(x = paste0("Scale: ", .wg_fill(p$scale_text %||% "100 genes", ctx)), y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      panel.grid = element_blank(),
      axis.text.x = element_blank(),
      axis.text.y = element_text(size = as.numeric(p$axis_title_size %||% 9.5), colour = "#111111"),
      axis.title.x = element_text(size = as.numeric(p$tick_size %||% 8.5), hjust = 0.02),
      plot.margin = margin(0, 8, 6, 8)
    )

  g <- p_tree / p_bar + plot_layout(heights = c(4.2, 0.9))
  list(plot = g, labelled = unique(leaves$module))
}

# Rank #3 wgcna_5247: Composite module heatmap + modules strip + padj + genes bar plot (Nat Commun 2025 Fig 6a)
.wg_render_module_heatmap_composite <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  hm <- d[d$group != "branch", , drop = FALSE]
  mods <- rev(unique(hm$module))
  traits <- unique(hm$trait)
  hm$mod_f <- factor(hm$module, levels = mods)
  hm$tr_f <- factor(hm$trait, levels = traits)

  vmin <- as.numeric(p$cor_min %||% -2.0)
  vmax <- as.numeric(p$cor_max %||% 2.0)

  p_hm <- ggplot(hm, aes(x = tr_f, y = mod_f, fill = pmin(pmax(cor, vmin), vmax))) +
    geom_tile(colour = p$cell_border_color %||% "#444444", linewidth = 0.25) +
    scale_fill_gradient2(low = p$col_neg %||% "#053061", mid = p$col_mid %||% "#F7F7F7",
                         high = p$col_pos %||% "#67001F", midpoint = 0, limits = c(vmin, vmax),
                         name = "scaled\nmean expr.") +
    labs(x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      axis.text.x = element_text(size = as.numeric(p$tick_size %||% 7.8), angle = 90, hjust = 1, vjust = 0.5, colour = "#111111"),
      axis.text.y = element_blank(),
      panel.grid = element_blank(),
      plot.margin = margin(6, 1, 6, 6)
    )

  row_df <- hm[!duplicated(hm$module), , drop = FALSE]
  row_df$mod_f <- factor(row_df$module, levels = mods)
  row_df$pv_txt <- vapply(seq_len(nrow(row_df)), function(i) format_cell_text(row_df$cor[i], row_df$pval[i], "", p$cell_format %||% "pval_4dec"), "")

  p_mod <- ggplot(row_df, aes(x = "modules", y = mod_f, fill = module_color)) +
    geom_tile(colour = "#444444", linewidth = 0.25) +
    scale_fill_identity() +
    labs(x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      axis.text.x = element_text(size = as.numeric(p$axis_title_size %||% 8.5), angle = 90, face = "bold"),
      axis.text.y = element_blank(), panel.grid = element_blank(), plot.margin = margin(6, 1, 6, 1)
    )

  p_pv <- ggplot(row_df, aes(x = "padj", y = mod_f, fill = pval^0.28)) +
    geom_tile(colour = "#444444", linewidth = 0.25) +
    geom_text(aes(label = pv_txt, colour = pval < 0.02), size = .ts(as.numeric(p$tick_size %||% 7.5) * 0.9), family = fam) +
    scale_colour_manual(values = c("FALSE" = "#111111", "TRUE" = "#FFFFFF"), guide = "none") +
    scale_fill_gradient(low = "#3F007D", high = "#FFFFFF", limits = c(0, 1), name = "padj") +
    labs(x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      axis.text.x = element_text(size = as.numeric(p$axis_title_size %||% 8.5), face = "bold"),
      axis.text.y = element_blank(), panel.grid = element_blank(), plot.margin = margin(6, 1, 6, 1)
    )

  p_bar <- ggplot(row_df, aes(x = n_genes, y = mod_f)) +
    geom_col(fill = p$col_bar %||% "#808080", colour = "#444444", width = 0.68, linewidth = 0.25) +
    scale_y_discrete(position = "right") +
    labs(x = "genes", y = NULL) +
    theme_classic(base_family = fam) +
    theme(
      axis.text.y.right = element_text(size = as.numeric(p$tick_size %||% 7.8), colour = "#111111"),
      axis.text.x = element_text(size = as.numeric(p$tick_size %||% 7.5) * 0.9, angle = 90, vjust = 0.5),
      axis.title.x = element_text(size = as.numeric(p$axis_title_size %||% 8.5), face = "bold"),
      plot.margin = margin(6, 6, 6, 1)
    )

  g <- (p_hm | p_mod | p_pv | p_bar) + plot_layout(widths = c(3.5, 0.3, 0.9, 1.3), guides = "collect")
  list(plot = g, labelled = rev(mods))
}

# Rank #4 wgcna_23589: WGCNA 16-module co-expression network with compartment halos & GO callouts (Nat Genet 2024 Fig 3a)
.wg_render_hub_network <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  n <- nrow(d)
  # Build k-NN edges
  ex <- numeric(0); ey <- numeric(0); exend <- numeric(0); eyend <- numeric(0)
  for (i in seq_len(n)) {
    d2 <- (d$x - d$x[i])^2 + (d$y - d$y[i])^2
    d2[i] <- 999.0
    nbrs <- order(d2)[seq_len(min(5L, n))]
    for (j in nbrs) {
      if (j > i && d2[j] < 0.0085) {
        ex <- c(ex, d$x[i]); ey <- c(ey, d$y[i])
        exend <- c(exend, d$x[j]); eyend <- c(eyend, d$y[j])
      }
    }
  }
  edges <- data.frame(x = ex, y = ey, xend = exend, yend = eyend)

  # Compartment centroids and label anchors matching Fig 3a
  comp_pos <- list(
    "Nucleus" = c(0.58, 0.91),
    "Endoplasmic reticulum" = c(0.14, 0.74),
    "Nuclear periphery" = c(0.43, 0.69),
    "Nucleolus" = c(0.28, 0.52),
    "Peroxisome" = c(0.22, 0.43),
    "Mitochondria" = c(0.09, 0.19),
    "Proteasome" = c(0.87, 0.64),
    "Vacuole" = c(0.75, 0.40),
    "Ribosome" = c(0.69, 0.32),
    "Cytoplasm" = c(0.67, 0.02)
  )
  cgroups <- unique(d$group[nzchar(d$group) & d$group != "leaf"])
  halos <- do.call(rbind, lapply(cgroups, function(cg) {
    sub <- d[d$group == cg, , drop = FALSE]
    lp <- comp_pos[[cg]] %||% c(mean(sub$x), mean(sub$y) + 0.075)
    lbl <- gsub("Endoplasmic reticulum", "Endoplasmic\nreticulum", gsub("Nuclear periphery", "Nuclear\nperiphery", cg))
    data.frame(group = lbl, cx = mean(sub$x), cy = mean(sub$y), lx = lp[1], ly = lp[2],
               col = sub$module_color[1], stringsAsFactors = FALSE)
  }))

  callouts <- d[nzchar(d$pathway), , drop = FALSE]
  callouts$pw_lbl <- gsub("\\|", "\n", callouts$pathway)

  g <- ggplot() +
    {if (!is.null(halos) && nrow(halos) > 0) geom_point(data = halos, aes(x = cx, y = cy, colour = col), size = 26, alpha = 0.12)} +
    {if (nrow(edges) > 0) geom_segment(data = edges, aes(x = x, y = y, xend = xend, yend = yend), colour = "#888888", linewidth = 0.2, alpha = 0.32)} +
    geom_point(data = d, aes(x = x, y = y, colour = module_color),
               size = .size_pt(as.numeric(p$point_size %||% 3.6)), alpha = as.numeric(p$point_alpha %||% 0.95)) +
    {if (!is.null(halos) && nrow(halos) > 0) geom_text(data = halos, aes(x = lx, y = ly, label = group, colour = col),
                                                       fontface = "bold", size = .ts(as.numeric(p$label_size %||% 6.8) * 1.25), lineheight = 0.9, family = fam)} +
    {if (nrow(callouts) > 0) geom_segment(data = callouts, aes(x = x, y = y, xend = xend, yend = yend), colour = "#555555", linewidth = 0.3)} +
    {if (nrow(callouts) > 0) geom_text(data = callouts, aes(x = xend, y = yend, label = pw_lbl),
                                       colour = "#555555", size = .ts(as.numeric(p$label_size %||% 6.8) * 0.9), lineheight = 0.9, family = fam)} +
    scale_colour_identity() +
    coord_cartesian(xlim = c(0.0, 1.0), ylim = c(0.0, 1.0), clip = "off") +
    theme_void(base_family = fam) +
    theme(plot.margin = margin(6, 6, 6, 6))

  list(plot = g, labelled = unique(d$module))
}

# Rank #5 wgcna_56156: Dendrogram + Module-MDD Diagnosis Correlation Strip (Neuron 2025 Fig 1b)
.wg_render_dendro_trait <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  dd <- .wg_extract_dendrogram(d)
  leaves <- dd$leaves; branches <- dd$branches
  trait_recs <- d[d$group %in% c("trait_cor", "heatmap", "") & d$module != "tree", , drop = FALSE]
  if (nrow(trait_recs) == 0) {
    mods <- unique(leaves$module)
    trait_recs <- data.frame(
      module = mods,
      cor = seq(0.4, -0.4, length.out = length(mods)),
      pval = ifelse(seq_along(mods) <= 3, 0.01, 0.3),
      label = ifelse(seq_along(mods) <= 3, "*", ""),
      stringsAsFactors = FALSE
    )
  }

  comb <- data.frame(x = leaves$x, y = leaves$y, xend = leaves$x, yend = pmin(0.97, leaves$y + 0.08))
  segs <- rbind(branches[, c("x", "y", "xend", "yend")], comb)

  p_tree <- ggplot(segs, aes(x = x, y = y, xend = xend, yend = yend)) +
    geom_segment(colour = "#000000", linewidth = 0.3) +
    scale_x_continuous(limits = c(-0.01, 1.01), expand = c(0, 0)) +
    scale_y_continuous(limits = c(0.30, 1.00), breaks = c(0.3, 0.5, 0.7, 0.9), expand = c(0, 0)) +
    labs(title = .wg_clean_markup(.wg_fill(p$title, ctx)), x = NULL, y = .wg_fill(p$ylab %||% "Height", ctx)) +
    theme_classic(base_family = fam) +
    theme(
      plot.title = element_text(size = as.numeric(p$title_size %||% 9.2), hjust = 0.5),
      axis.line.x = element_blank(), axis.ticks.x = element_blank(), axis.text.x = element_blank(),
      axis.text.y = element_text(size = as.numeric(p$tick_size %||% 7.0), colour = "#111111"),
      axis.title.y = element_text(size = as.numeric(p$axis_title_size %||% 8.0)),
      plot.margin = margin(4, 8, 0, 8)
    )

  w <- 1.0 / max(nrow(leaves), 1L)
  leaves$x0 <- (seq_len(nrow(leaves)) - 0.5) * w
  p_mb <- ggplot(leaves, aes(x = x0, y = 1, fill = module_color)) +
    geom_tile(width = w * 1.05, height = 1.0) +
    scale_fill_identity() +
    scale_x_continuous(limits = c(0, 1), expand = c(0, 0)) +
    labs(x = .wg_fill(p$xlab %||% "Gene Network Modules", ctx), y = NULL) +
    theme_void(base_family = fam) +
    theme(
      panel.border = element_rect(colour = "#000000", fill = NA, linewidth = 0.5),
      axis.title.x = element_text(size = as.numeric(p$axis_title_size %||% 8.0), margin = margin(t = 3)),
      plot.margin = margin(1, 8, 4, 8)
    )

  vmin <- as.numeric(p$cor_min %||% -0.5)
  vmax <- as.numeric(p$cor_max %||% 0.5)
  p_cut <- as.numeric(p$p_cutoff %||% 0.05)
  fmt_mode <- p$cell_format %||% "stars"
  trait_recs$mod_f <- factor(trait_recs$module, levels = unique(trait_recs$module))
  trait_recs$txt <- vapply(seq_len(nrow(trait_recs)), function(i) format_cell_text(trait_recs$cor[i], trait_recs$pval[i], trait_recs$label[i], fmt_mode, p_cut), "")

  p_tr <- ggplot(trait_recs, aes(x = mod_f, y = 1, fill = pmin(pmax(cor, vmin), vmax))) +
    geom_tile(colour = "#D8E2E8", linewidth = 0.3) +
    geom_text(aes(label = txt, colour = abs(cor) > 0.25), fontface = "bold", size = .ts(as.numeric(p$title_size %||% 9.0)), family = fam) +
    scale_colour_manual(values = c("FALSE" = "#111111", "TRUE" = "#FFFFFF"), guide = "none") +
    scale_fill_gradient2(low = p$col_neg %||% "#08306B", mid = p$col_mid %||% "#F7F7F7",
                         high = p$col_pos %||% "#7F0000", midpoint = 0, limits = c(vmin, vmax),
                         name = .wg_fill(p$legend_title %||% "Pearson's Corr.", ctx)) +
    labs(title = .wg_fill(p$subtitle %||% "Correlation of Module expression with MDD diagnosis (*= p < 0.5)", ctx), x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      plot.title = element_text(size = as.numeric(p$axis_title_size %||% 8.0), hjust = 0.5),
      axis.text.x = element_text(size = as.numeric(p$tick_size %||% 7.0), angle = 90, hjust = 1, vjust = 0.5, colour = "#111111"),
      axis.text.y = element_blank(), panel.grid = element_blank(),
      legend.position = "top", legend.key.height = unit(5, "pt"), legend.key.width = unit(18, "pt"),
      legend.title = element_text(size = as.numeric(p$tick_size %||% 7.0)),
      legend.text = element_text(size = as.numeric(p$tick_size %||% 7.0)),
      plot.margin = margin(2, 8, 4, 8)
    )

  g <- p_tree / p_mb / p_tr + plot_layout(heights = c(2.6, 0.55, 1.5))
  list(plot = g, labelled = as.character(trait_recs$module))
}

# Rank #6 wgcna_25763: Clustered module expression heatmap + KEGG pathway matrix + gene count bar (Cell Reports 2024 Fig 4d)
.wg_render_module_pathway_heatmap <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  expr_recs <- d[d$group %in% c("expression", "heatmap", ""), , drop = FALSE]
  pw_recs <- d[d$group == "pathway", , drop = FALSE]
  if (nrow(expr_recs) == 0) expr_recs <- d
  if (nrow(pw_recs) == 0) pw_recs <- expr_recs

  mods <- rev(unique(expr_recs$module))
  clusters <- unique(expr_recs$trait)
  pws <- unique(pw_recs$trait)

  expr_recs$mod_f <- factor(expr_recs$module, levels = mods)
  expr_recs$cl_f <- factor(expr_recs$trait, levels = clusters)
  pw_recs$mod_f <- factor(pw_recs$module, levels = mods)
  pw_recs$pw_f <- factor(pw_recs$trait, levels = pws)

  vmin <- as.numeric(p$cor_min %||% -4.0)
  vmax <- as.numeric(p$cor_max %||% 4.0)

  p_e <- ggplot(expr_recs, aes(x = cl_f, y = mod_f, fill = pmin(pmax(cor, vmin), vmax))) +
    geom_tile() +
    scale_fill_gradientn(colours = c("#4B4B9E", "#4897B8", "#88CFA4", "#D9EF9B", "#F7E695", "#F5A662", "#D53E4F"),
                         limits = c(vmin, vmax), name = "Scaled value") +
    scale_x_discrete(position = "top") +
    labs(x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      axis.text.x.top = element_text(size = as.numeric(p$tick_size %||% 6.0), angle = 90, hjust = 0, vjust = 0.5, colour = "#111111"),
      axis.text.y = element_text(size = as.numeric(p$tick_size %||% 6.0), colour = "#111111"),
      panel.grid = element_blank(),
      legend.position = "bottom", legend.key.height = unit(5, "pt"), legend.key.width = unit(14, "pt"),
      plot.margin = margin(6, 2, 6, 6)
    )

  p_pw <- ggplot(pw_recs, aes(x = pw_f, y = mod_f, fill = pmin(pmax(neg_log10_p, 0), 3))) +
    geom_tile(colour = "#F2F2F2", linewidth = 0.2) +
    scale_fill_gradientn(colours = c("#E2E2E2", "#F5B378", "#E05258", "#87237F", "#2D1152", "#0D0814"),
                         limits = c(0, 3), name = "Scaled -log10P") +
    labs(x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      axis.text.x = element_text(size = as.numeric(p$tick_size %||% 6.0) * 0.9, angle = 45, hjust = 1, colour = "#111111"),
      axis.text.y = element_blank(),
      panel.grid = element_blank(),
      legend.position = "bottom", legend.key.height = unit(5, "pt"), legend.key.width = unit(14, "pt"),
      plot.margin = margin(6, 2, 6, 2)
    )

  bar_df <- expr_recs[!duplicated(expr_recs$module), , drop = FALSE]
  bar_df$mod_f <- factor(bar_df$module, levels = mods)
  p_bar <- ggplot(bar_df, aes(x = n_genes, y = mod_f)) +
    geom_col(fill = "#A6A6A6", width = 0.64) +
    scale_x_continuous(position = "top", breaks = c(0, 500)) +
    labs(x = "Genes", y = NULL) +
    theme_classic(base_family = fam) +
    theme(
      axis.text.y = element_blank(), axis.ticks.y = element_blank(),
      axis.text.x.top = element_text(size = as.numeric(p$tick_size %||% 6.0)),
      axis.title.x.top = element_text(size = as.numeric(p$axis_title_size %||% 7.0)),
      plot.margin = margin(6, 6, 6, 2)
    )

  g <- (p_e | p_pw | p_bar) + plot_layout(widths = c(1.2, 3.8, 0.55))
  list(plot = g, labelled = rev(mods))
}

# Rank #7 wgcna_100665: Biclustered 27-module x 14-condition Z-score activity heatmap (Genome Medicine 2023 Fig 1f)
.wg_render_module_condition_heatmap <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  hm <- d[d$group != "branch", , drop = FALSE]
  mods <- rev(unique(hm$module))
  conds <- unique(hm$trait)
  hm$mod_f <- factor(hm$module, levels = mods)
  hm$cond_f <- factor(hm$trait, levels = conds)

  vmin <- as.numeric(p$cor_min %||% -3.0)
  vmax <- as.numeric(p$cor_max %||% 3.0)

  g <- ggplot(hm, aes(x = cond_f, y = mod_f, fill = pmin(pmax(cor, vmin), vmax))) +
    geom_tile(colour = p$cell_border_color %||% "#999999", linewidth = 0.22) +
    scale_fill_gradientn(
      colours = c(p$col_neg %||% "#4575B4", "#91BFDB", "#E0F3F8", p$col_mid %||% "#FFFFBF", "#FEE090", "#FC8D59", p$col_pos %||% "#D73027"),
      limits = c(vmin, vmax), name = NULL
    ) +
    scale_y_discrete(position = "right") +
    labs(x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      axis.text.x = element_text(size = as.numeric(p$tick_size %||% 7.5), angle = 270, hjust = 0, vjust = 0.5, colour = "#111111"),
      axis.text.y.right = element_text(size = as.numeric(p$tick_size %||% 7.5), colour = "#111111"),
      panel.grid = element_blank(),
      plot.background = element_rect(colour = p$frame_color %||% "#222222", fill = "white", linewidth = 0.8),
      plot.margin = margin(10, 10, 10, 10)
    )
  list(plot = g, labelled = rev(mods))
}

# Rank #8 wgcna_78510: Multi-cohort consensus WGCNA dendrogram with 4 module tracks (Cell Rep Med 2023 Fig 2a)
.wg_render_consensus_dendrogram <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  dd <- .wg_extract_dendrogram(d)
  leaves <- dd$leaves; branches <- dd$branches
  comb <- data.frame(x = leaves$x, y = leaves$y, xend = leaves$x, yend = pmin(0.99, leaves$y + 0.08))
  segs <- rbind(branches[, c("x", "y", "xend", "yend")], comb)

  p_tree <- ggplot(segs, aes(x = x, y = y, xend = xend, yend = yend)) +
    geom_segment(colour = "#000000", linewidth = 0.32) +
    scale_x_continuous(limits = c(-0.02, 1.01), expand = c(0, 0)) +
    scale_y_continuous(limits = c(0.50, 1.01), breaks = c(0.5, 0.7, 0.9), expand = c(0, 0)) +
    labs(title = .wg_clean_markup(.wg_fill(p$title %||% "Cluster Dendrogram", ctx)),
         x = NULL, y = .wg_fill(p$ylab %||% "Height", ctx)) +
    theme_classic(base_family = fam) +
    theme(
      plot.title = element_text(size = as.numeric(p$title_size %||% 9.2), face = "bold", hjust = 0.5),
      axis.line.x = element_blank(), axis.ticks.x = element_blank(), axis.text.x = element_blank(),
      axis.text.y = element_text(size = as.numeric(p$tick_size %||% 7.0), colour = "#111111"),
      axis.title.y = element_text(size = as.numeric(p$axis_title_size %||% 8.2)),
      plot.margin = margin(4, 8, 0, 8)
    )

  w <- 1.0 / max(nrow(leaves), 1L)
  xs <- (seq_len(nrow(leaves)) - 0.5) * w
  track_labels <- unlist(p$track_labels %||% list("SBC Training", "SBC Testing", "FCC Validation", "FCC Subthreshold"))
  t1 <- vapply(seq_len(nrow(leaves)), function(i) infer_module_color(leaves$module[i], leaves$module_color[i]), "")
  t2 <- vapply(seq_len(nrow(leaves)), function(i) infer_module_color(leaves$track2[i], default = t1[i]), "")
  t3 <- vapply(seq_len(nrow(leaves)), function(i) infer_module_color(leaves$track3[i], default = t1[i]), "")
  t4 <- vapply(seq_len(nrow(leaves)), function(i) infer_module_color(leaves$track4[i], default = t1[i]), "")

  tr_df <- rbind(
    data.frame(x = xs, track = track_labels[1], col = t1, stringsAsFactors = FALSE),
    data.frame(x = xs, track = track_labels[2], col = t2, stringsAsFactors = FALSE),
    data.frame(x = xs, track = track_labels[3], col = t3, stringsAsFactors = FALSE),
    data.frame(x = xs, track = track_labels[4], col = t4, stringsAsFactors = FALSE)
  )
  tr_df$track <- factor(tr_df$track, levels = rev(track_labels))

  p_tr <- ggplot(tr_df, aes(x = x, y = track, fill = col)) +
    geom_tile(width = w * 1.05, height = 0.92) +
    scale_fill_identity() +
    scale_x_continuous(limits = c(-0.02, 1.01), expand = c(0, 0)) +
    labs(x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      panel.grid = element_blank(),
      axis.text.x = element_blank(),
      axis.text.y = element_text(size = as.numeric(p$tick_size %||% 7.2) * 1.05, face = "bold", colour = "#111111"),
      plot.margin = margin(0, 8, 6, 8)
    )

  g <- p_tree / p_tr + plot_layout(heights = c(2.4, 1.6))
  list(plot = g, labelled = track_labels)
}

# Rank #9 wgcna_72180: Canonical WGCNA Module-Trait Matrix + ME Boxplots (Cell Metabolism 2023 Fig 2a)
.wg_render_module_trait_box <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  hm <- d[d$group %in% c("heatmap", "trait_cor", "expression", ""), , drop = FALSE]
  box_recs <- d[d$group == "boxplot", , drop = FALSE]
  if (nrow(hm) == 0) hm <- d

  mods <- rev(unique(hm$module))
  traits <- unique(hm$trait)
  hm$mod_f <- factor(hm$module, levels = mods)
  hm$tr_f <- factor(hm$trait, levels = traits)
  p_cut <- as.numeric(p$p_cutoff %||% 0.05)
  fmt_mode <- p$cell_format %||% "stars"
  hm$txt <- vapply(seq_len(nrow(hm)), function(i) format_cell_text(hm$cor[i], hm$pval[i], hm$label[i], fmt_mode, p_cut), "")

  me_df <- hm[!duplicated(hm$module), , drop = FALSE]
  me_df$mod_f <- factor(me_df$module, levels = mods)

  p_me <- ggplot(me_df, aes(x = "ME", y = mod_f, fill = module_color)) +
    geom_tile(colour = p$cell_border_color %||% "#6E6E6E", linewidth = 0.4) +
    scale_fill_identity() +
    scale_x_discrete(position = "top") +
    labs(x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      axis.text.x.top = element_text(size = as.numeric(p$axis_title_size %||% 8.5), colour = "#111111"),
      axis.text.y = element_blank(), panel.grid = element_blank(), plot.margin = margin(6, 0, 4, 8)
    )

  p_hm <- ggplot(hm, aes(x = tr_f, y = mod_f, fill = cor)) +
    geom_tile(colour = p$cell_border_color %||% "#6E6E6E", linewidth = 0.4) +
    geom_text(aes(label = txt), fontface = "bold", size = .ts(as.numeric(p$title_size %||% 9.2)), colour = "#000000", family = fam) +
    scale_fill_gradient2(low = "#526DB0", mid = "#F5EBEB", high = "#C85252", midpoint = 0, limits = c(-1, 1), name = NULL) +
    scale_x_discrete(position = "top") +
    labs(x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      axis.text.x.top = element_text(size = as.numeric(p$axis_title_size %||% 8.5), colour = "#111111"),
      axis.text.y = element_blank(), panel.grid = element_blank(), plot.margin = margin(6, 8, 4, 0)
    )

  if (nrow(box_recs) == 0) {
    top_mods <- utils::head(unique(hm$module), 3)
    box_list <- list()
    for (bm in top_mods) {
      mc <- infer_module_color(bm)
      box_list[[length(box_list) + 1L]] <- data.frame(module = bm, trait = "-", val = c(-0.35, -0.25, -0.15, -0.05), module_color = mc, stringsAsFactors = FALSE)
      box_list[[length(box_list) + 1L]] <- data.frame(module = bm, trait = "LA", val = c(0.10, 0.25, 0.35, 0.50), module_color = mc, stringsAsFactors = FALSE)
    }
    bx_long <- do.call(rbind, box_list)
  } else {
    bx_long <- do.call(rbind, lapply(seq_len(nrow(box_recs)), function(i) {
      r <- box_recs[i, ]
      vs <- suppressWarnings(as.numeric(strsplit(as.character(r$replicates), ";", fixed = TRUE)[[1]]))
      vs <- vs[!is.na(vs)]
      if (!length(vs)) vs <- c(-0.2, 0.0, 0.2)
      data.frame(module = r$module, trait = r$trait, val = vs, module_color = r$module_color, stringsAsFactors = FALSE)
    }))
  }
  bx_long$module <- factor(bx_long$module, levels = unique(bx_long$module))
  bx_long$trait <- factor(bx_long$trait, levels = unique(bx_long$trait))

  p_bx <- ggplot(bx_long, aes(x = trait, y = val, fill = trait)) +
    geom_boxplot(width = 0.55, outlier.size = 0.6, colour = "#111111", linewidth = 0.35) +
    scale_fill_manual(values = c("#969696", "#1A00FF", "#E64B35", "#4DBBD5"), guide = "none") +
    scale_y_continuous(limits = c(-1.05, 1.05), breaks = c(-1.0, -0.5, 0.0, 0.5, 1.0)) +
    facet_wrap(~module, nrow = 1) +
    labs(x = NULL, y = .wg_fill(p$ylab %||% "expression value", ctx)) +
    theme_classic(base_family = fam) +
    theme(
      strip.background = element_blank(),
      strip.text = element_text(size = as.numeric(p$axis_title_size %||% 8.5), face = "bold"),
      axis.text = element_text(size = as.numeric(p$tick_size %||% 7.5), colour = "#111111"),
      axis.title.y = element_text(size = as.numeric(p$axis_title_size %||% 8.5)),
      plot.margin = margin(2, 8, 6, 8)
    )

  top_row <- (p_me | p_hm) + plot_layout(widths = c(1, length(traits)))
  g <- top_row / p_bx + plot_layout(heights = c(3.2, 1.1))
  list(plot = g, labelled = rev(mods))
}

# Rank #10 wgcna_92584 & Core Layout 3: Module 2 eigengeneExp bar chart with replicate scatter & SD error bars (Cell 2023 Fig 3g)
.wg_render_eigengene_bar <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  traits <- unique(d$trait)
  bar_list <- list()
  pt_list <- list()
  for (i in seq_along(traits)) {
    t <- traits[i]
    sub <- d[d$trait == t, , drop = FALSE]
    if (nrow(sub) == 1 && nzchar(sub$replicates[1])) {
      reps <- suppressWarnings(as.numeric(strsplit(sub$replicates[1], ";", fixed = TRUE)[[1]]))
      reps <- reps[!is.na(reps)]
      mv <- sub$eigengene[1]
      sv <- if (sub$sd[1] > 0) sub$sd[1] else if (length(reps) > 1) stats::sd(reps) else 0.03
    } else {
      reps <- sub$eigengene
      mv <- mean(reps, na.rm = TRUE)
      sv <- if (sub$sd[1] > 0) sub$sd[1] else if (length(reps) > 1) stats::sd(reps) else abs(mv) * 0.2
    }
    bar_list[[i]] <- data.frame(idx = i, trait = t, mean_v = mv, sd_v = sv, pathway = sub$pathway[1] %||% "", stringsAsFactors = FALSE)
    if (length(reps)) pt_list[[i]] <- data.frame(idx = i, val = reps, stringsAsFactors = FALSE)
  }
  bdf <- do.call(rbind, bar_list)
  pdf_pts <- if (length(pt_list)) do.call(rbind, pt_list) else data.frame(idx = numeric(0), val = numeric(0))

  bar_col <- p$col_bar %||% "#A6D9E7"
  err_col <- p$col_pos %||% "#C44E52"
  dot_col <- p$col_neg %||% "#444444"
  ymax <- max(0.28, max(abs(bdf$mean_v) + bdf$sd_v, na.rm = TRUE) * 1.15)
  t_str <- .wg_clean_markup(.wg_fill(p$title %||% d$module[1] %||% "Module 2", ctx))
  pw_note <- bdf$pathway[nzchar(bdf$pathway)][1] %||% ""

  g <- ggplot(bdf, aes(x = idx, y = mean_v)) +
    geom_col(fill = bar_col, width = 0.78) +
    {if (nrow(pdf_pts) > 0) geom_point(data = pdf_pts, aes(x = idx, y = val), colour = dot_col, size = 1.4, alpha = 0.78)} +
    geom_errorbar(aes(ymin = mean_v - sd_v, ymax = mean_v + sd_v), width = 0, colour = err_col, linewidth = 0.45) +
    geom_point(colour = err_col, size = 1.4) +
    scale_y_continuous(limits = c(-ymax, ymax), breaks = c(-0.2, 0.0, 0.2)) +
    labs(title = t_str, subtitle = if (nzchar(pw_note)) pw_note else NULL,
         x = NULL, y = .wg_fill(p$ylab %||% "eigengeneExp", ctx)) +
    theme_minimal(base_family = fam) +
    theme(
      plot.title = element_text(size = as.numeric(p$title_size %||% 9.5), face = "bold", hjust = 0.5),
      plot.subtitle = element_text(size = as.numeric(p$tick_size %||% 7.5) * 0.9, hjust = 1),
      axis.text.x = element_blank(),
      axis.text.y = element_text(size = as.numeric(p$tick_size %||% 7.5), colour = "#333333"),
      axis.title.y = element_text(size = as.numeric(p$axis_title_size %||% 8.5), colour = "#333333"),
      panel.grid = element_blank(),
      plot.margin = margin(8, 12, 8, 8)
    )
  list(plot = g, labelled = t_str)
}

# Core Layout 1: Standard WGCNA Module-Trait Correlation Heatmap
.wg_render_module_trait_standard <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  hm <- d[d$group %in% c("heatmap", "trait_cor", "expression", ""), , drop = FALSE]
  if (nrow(hm) == 0) hm <- d
  mods <- rev(unique(hm$module))
  traits <- unique(hm$trait)
  hm$mod_f <- factor(hm$module, levels = mods)
  hm$tr_f <- factor(hm$trait, levels = traits)

  vmin <- as.numeric(p$cor_min %||% -1.0)
  vmax <- as.numeric(p$cor_max %||% 1.0)
  fmt_mode <- p$cell_format %||% "cor_pval"
  p_cut <- as.numeric(p$p_cutoff %||% 0.05)
  hm$txt <- vapply(seq_len(nrow(hm)), function(i) format_cell_text(hm$cor[i], hm$pval[i], hm$label[i], fmt_mode, p_cut), "")
  t_str <- .wg_clean_markup(.wg_fill(p$title %||% "Module-Trait Relationships ({n_modules} modules, {n_sig} significant)", ctx))

  g <- ggplot(hm, aes(x = tr_f, y = mod_f, fill = pmin(pmax(cor, vmin), vmax))) +
    geom_tile(colour = "white", linewidth = 0.35) +
    geom_text(aes(label = txt, colour = abs(cor) > 0.65), size = .ts(as.numeric(p$tick_size %||% 7.5) * 0.85), lineheight = 0.88, family = fam) +
    scale_colour_manual(values = c("FALSE" = "#111111", "TRUE" = "#FFFFFF"), guide = "none") +
    scale_fill_gradient2(low = p$col_neg %||% "#2166AC", mid = p$col_mid %||% "#FFFFFF",
                         high = p$col_pos %||% "#B2182B", midpoint = 0, limits = c(vmin, vmax),
                         name = .wg_fill(p$legend_title %||% "Correlation", ctx)) +
    labs(title = t_str, x = NULL, y = NULL) +
    theme_minimal(base_family = fam) +
    theme(
      plot.title = element_text(size = as.numeric(p$title_size %||% 9.5), face = "bold", hjust = 0.5),
      axis.text.x = element_text(size = as.numeric(p$tick_size %||% 7.5), angle = 45, hjust = 1, colour = "#111111"),
      axis.text.y = element_text(size = as.numeric(p$tick_size %||% 7.5), face = "bold", colour = "#111111"),
      panel.grid = element_blank(),
      plot.margin = margin(6, 10, 6, 8)
    )
  list(plot = g, labelled = rev(mods))
}

# Core Layout 2: GS vs MM Scatter with OLS Regression & Dynamic 'cor = {r}, p = {p}'
.wg_render_gs_mm <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  mod <- if (nrow(d) > 0 && nzchar(d$module[1])) d$module[1] else "blue"
  col <- if (nrow(d) > 0 && nzchar(d$module_color[1])) d$module_color[1] else infer_module_color(mod, p$col_accent %||% "#40E0D0")
  mm_cut <- as.numeric(p$mm_cutoff %||% 0.8)
  gs_cut <- as.numeric(p$gs_cutoff %||% 0.2)

  top_n <- as.integer(p$top_n_labels %||% 10L)
  d$score <- abs(d$mm) * abs(d$gs)
  ranked <- d[order(-d$score), , drop = FALSE]
  ranked <- utils::head(ranked, max(0L, top_n))
  ranked$lbl <- ifelse(nzchar(ranked$label), ranked$label, ranked$gene)

  t_default <- sprintf("Module membership vs. gene significance\ncor = %s, p = %s", ctx$r, ctx$p)
  t_str <- .wg_clean_markup(.wg_fill(p$title %||% t_default, ctx))
  if (!grepl("cor =", t_str, fixed = TRUE)) t_str <- paste0(t_str, sprintf("\ncor = %s, p = %s", ctx$r, ctx$p))

  g <- ggplot(d, aes(x = mm, y = gs)) +
    geom_vline(xintercept = mm_cut, colour = "#666666", linetype = "dashed", linewidth = 0.4) +
    geom_hline(yintercept = gs_cut, colour = "#666666", linetype = "dashed", linewidth = 0.4) +
    geom_point(fill = col, shape = 21, colour = "#222222", stroke = 0.25,
               size = .size_pt(as.numeric(p$point_size %||% 4.2)), alpha = as.numeric(p$point_alpha %||% 0.85)) +
    geom_smooth(method = "lm", formula = y ~ x, se = FALSE, colour = p$col_pos %||% "#B2182B", linewidth = 0.75) +
    {if (nrow(ranked) > 0) geom_text_repel(data = ranked, aes(label = lbl), size = .ts(as.numeric(p$label_size %||% 7.0)),
                                           family = fam, colour = "#111111", max.overlaps = 30, seed = 42)} +
    labs(
      title = t_str,
      x = .wg_clean_markup(.wg_fill(p$xlab %||% sprintf("Module Membership in %s module", mod), ctx)),
      y = .wg_clean_markup(.wg_fill(p$ylab %||% "Gene significance for trait", ctx))
    ) +
    theme_classic(base_family = fam) +
    theme(
      plot.title = element_text(size = as.numeric(p$title_size %||% 9.5), face = "bold", hjust = 0.5),
      axis.text = element_text(size = as.numeric(p$tick_size %||% 7.5), colour = "#111111"),
      axis.title = element_text(size = as.numeric(p$axis_title_size %||% 8.5)),
      plot.margin = margin(6, 10, 6, 8)
    )
  list(plot = g, labelled = as.character(ranked$lbl))
}

# Core Layout 4: Soft-Threshold Power Selection (Scale-free Topology R^2 + Mean Connectivity)
.wg_render_soft_power <- function(d, p, ctx) {
  fam <- p$font_family %||% "Arial"
  sft_cut <- as.numeric(p$sft_cutoff %||% 0.85)

  p1 <- ggplot(d, aes(x = power, y = sft_r2)) +
    geom_line(colour = "#CCCCCC", linewidth = 0.5) +
    geom_hline(yintercept = sft_cut, colour = "#E41A1C", linetype = "dashed", linewidth = 0.55) +
    geom_text(aes(label = as.integer(power)), colour = "#E41A1C", fontface = "bold",
              size = .ts(as.numeric(p$tick_size %||% 7.5)), family = fam) +
    scale_y_continuous(limits = c(min(0, min(d$sft_r2, na.rm = TRUE) - 0.05), 1.05)) +
    labs(title = "Scale independence", x = "Soft Threshold (power)",
         y = "Scale Free Topology Model Fit, signed R^2") +
    theme_bw(base_family = fam) +
    theme(
      plot.title = element_text(size = as.numeric(p$title_size %||% 9.5), face = "bold", hjust = 0.5),
      axis.text = element_text(size = as.numeric(p$tick_size %||% 7.5), colour = "#111111"),
      axis.title = element_text(size = as.numeric(p$axis_title_size %||% 8.5)),
      panel.grid.minor = element_blank()
    )

  p2 <- ggplot(d, aes(x = power, y = mean_k)) +
    geom_line(colour = "#CCCCCC", linewidth = 0.5) +
    geom_text(aes(label = as.integer(power)), colour = "#E41A1C", fontface = "bold",
              size = .ts(as.numeric(p$tick_size %||% 7.5)), family = fam) +
    labs(title = "Mean connectivity", x = "Soft Threshold (power)", y = "Mean Connectivity") +
    theme_bw(base_family = fam) +
    theme(
      plot.title = element_text(size = as.numeric(p$title_size %||% 9.5), face = "bold", hjust = 0.5),
      axis.text = element_text(size = as.numeric(p$tick_size %||% 7.5), colour = "#111111"),
      axis.title = element_text(size = as.numeric(p$axis_title_size %||% 8.5)),
      panel.grid.minor = element_blank()
    )

  g <- p1 | p2
  list(plot = g, labelled = paste0("beta=", ctx$p))
}

.wg_select_layout <- function(d, p) {
  dk <- if (nrow(d) > 0 && "data_kind" %in% names(d)) d$data_kind[1] else "module_trait"
  tpl_layout <- p$layout %||% "module_trait"
  warn <- character(0)
  if (dk == "soft_power" && tpl_layout != "soft_power") {
    warn <- c(warn, "输入数据为软阈值诊断表 (soft_power)，已自动切换为无标度拓扑 R^2 与平均连通度双面板视图。")
    return(list(layout = "soft_power", warnings = warn))
  }
  if (dk == "gs_mm" && !(tpl_layout %in% c("gs_mm", "module_scatter"))) {
    warn <- c(warn, "输入数据为 GS-vs-MM 模块成员度散点表 (gs_mm)，已自动切换为 GS vs MM 线性回归散点视图。")
    return(list(layout = "gs_mm", warnings = warn))
  }
  if (dk == "module_enrichment" && tpl_layout != "module_enrichment_dot") {
    return(list(layout = "module_enrichment_dot", warnings = warn))
  }
  if (dk == "eigengene_bar" && tpl_layout != "eigengene_bar") {
    warn <- c(warn, "输入数据为模块特征基因表达表 (eigengene_bar)，已切换为模块特征基因柱状散点视图。")
    return(list(layout = "eigengene_bar", warnings = warn))
  }
  if (tpl_layout == "module_enrichment_dot" && dk == "module_trait") {
    warn <- c(warn, "当前输入表为模块-表型相关性表（不含 pathway 列），已优雅降级为模块-表型相关性热图。")
    return(list(layout = "module_trait", warnings = warn))
  }
  list(layout = tpl_layout, warnings = warn)
}

plot_wgcna <- function(d, template_id = "wgcna_49027", params = list(), demo = FALSE, design = NULL) {
  tid <- resolve_template_id(template_id)
  p <- resolve_params(tid, params, demo)
  stats <- compute_summary_stats(d, p)
  ctx <- .wg_ctx(stats, p, design)
  sel <- .wg_select_layout(d, p)
  layout <- sel$layout
  warn <- sel$warnings

  r <- switch(
    layout,
    module_enrichment_dot = .wg_render_module_enrichment_dot(d, p, ctx),
    dendrogram = .wg_render_dendrogram(d, p, ctx),
    module_heatmap_composite = .wg_render_module_heatmap_composite(d, p, ctx),
    hub_network = .wg_render_hub_network(d, p, ctx),
    dendro_trait = .wg_render_dendro_trait(d, p, ctx),
    module_pathway_heatmap = .wg_render_module_pathway_heatmap(d, p, ctx),
    module_condition_heatmap = .wg_render_module_condition_heatmap(d, p, ctx),
    consensus_dendrogram = .wg_render_consensus_dendrogram(d, p, ctx),
    module_trait_box = .wg_render_module_trait_box(d, p, ctx),
    eigengene_bar = .wg_render_eigengene_bar(d, p, ctx),
    gs_mm = .wg_render_gs_mm(d, p, ctx),
    module_scatter = .wg_render_gs_mm(d, p, ctx),
    soft_power = .wg_render_soft_power(d, p, ctx),
    .wg_render_module_trait_standard(d, p, ctx)
  )

  list(
    plot = r$plot,
    template_id = tid,
    layout = layout,
    counts = stats,
    labelled = as.character(r$labelled),
    warnings = warn,
    width = as.numeric(p$width %||% 6.5),
    height = as.numeric(p$height %||% 4.8),
    params = p
  )
}

save_wgcna <- function(res, path, dpi = 300) {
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
  opt <- list(template = "wgcna_49027", out = "wgcna.pdf", dpi = "300", demo = FALSE)
  i <- 1
  while (i <= length(args)) {
    a <- sub("^--", "", args[i])
    if (a == "demo") { opt$demo <- TRUE; i <- i + 1; next }
    if (a == "list") { print(wgcna_templates(), row.names = FALSE); quit(status = 0) }
    opt[[gsub("-", "_", a)]] <- args[i + 1]; i <- i + 2
  }
  if (is.null(opt$input) && !isTRUE(opt$demo)) stop("--input is required (or pass --demo)")
  params <- if (!is.null(opt$params)) jsonlite::fromJSON(if (file.exists(opt$params)) paste(readLines(opt$params, warn = FALSE), collapse = "\n") else opt$params, simplifyVector = FALSE) else list()
  design <- if (!is.null(opt$n_samples)) list(n_samples = as.integer(opt$n_samples)) else NULL
  dat <- tryCatch(
    if (is.null(opt$input)) load_demo(opt$template) else load_wgcna_data(
      opt$input, opt$col_module, opt$col_trait, opt$col_cor, opt$col_pval,
      opt$col_mm, opt$col_gs, opt$col_power, design
    ),
    error = function(e) { message(conditionMessage(e)); quit(status = 2) }
  )
  for (w in dat$diag$warnings) message("WARNING: ", w)
  res <- plot_wgcna(dat$data, opt$template, params, demo = isTRUE(opt$demo), design = design)
  for (w in res$warnings) message("WARNING: ", w)
  save_wgcna(res, opt$out, dpi = as.integer(opt$dpi))
  message("wrote ", opt$out, " modules=", res$counts$n_modules, " genes=", res$counts$n_genes, " sig=", res$counts$n_sig)
  tryCatch({
    launcher <- file.path(dirname(SKILL_DIR), "shiny_launcher.py")
    if (file.exists(launcher) && Sys.getenv("PLOTTIE_INTERNAL_RENDER") != "1") {
      system2("python3", c(launcher, "--notify", "--skill", basename(SKILL_DIR), "--template", opt$template,
                           "--input", if (!is.null(opt$input)) opt$input else "", "--out", opt$out),
              stdout = FALSE, stderr = FALSE, wait = FALSE)
    }
  }, error = function(e) NULL)
}
