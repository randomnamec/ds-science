#!/usr/bin/env Rscript
# =============================================================================
# ds-science publication PCA / Ordination engine (R / ggplot2) — spec v2.0.0
# -----------------------------------------------------------------------------
# Single source of truth: ../spec/templates.json + ../spec/column_aliases.json
# (shared with ../python/pca_engine.py; same loader rules, same Mode A / Mode B
#  SVD/prcomp behavior, same parameters, same units).
#
# Public API
#   dat <- load_pca_data(path_or_text, col_sample=NULL, col_pc1=NULL, col_pc2=NULL,
#                        col_group=NULL, col_score=NULL, col_shape=NULL, col_facet=NULL,
#                        scale_features=FALSE, design=NULL)   # list(data=, diag=)
#   res <- plot_pca(dat$data, "pca_11267", params=list(), demo=FALSE)
#   save_pca(res, "fig.pdf")   # pdf (cairo) / png (ragg) / svg
#   pca_templates()            # data.frame of the 10 templates
#
# CLI: Rscript pca_engine.R --input coords.tsv --template pca_11267 --out fig.pdf [--demo]
# =============================================================================
invisible(Sys.setlocale("LC_CTYPE", "en_US.UTF-8"))
suppressWarnings(suppressPackageStartupMessages({
  library(ggplot2)
  library(ggrepel)
  library(ggtext)
  library(jsonlite)
  library(patchwork)
  library(grid)
}))

.pca_find_dir <- function() {
  o <- getOption("pca.skill_dir")
  if (!is.null(o)) return(o)
  e <- Sys.getenv("PCA_SKILL_DIR")
  if (nzchar(e)) return(e)
  for (i in rev(seq_len(sys.nframe()))) {
    of <- sys.frame(i)$ofile
    if (!is.null(of)) return(normalizePath(file.path(dirname(of), ".."), mustWork = FALSE))
  }
  f <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  if (length(f)) return(normalizePath(file.path(dirname(f[1]), ".."), mustWork = FALSE))
  getwd()
}
.PCA_DIR <- .pca_find_dir()
.PCA_SPEC <- NULL
.PCA_ALIASES <- NULL

pca_spec <- function() {
  if (is.null(.PCA_SPEC)) .PCA_SPEC <<- jsonlite::fromJSON(file.path(.PCA_DIR, "spec", "templates.json"), simplifyVector = FALSE)
  .PCA_SPEC
}
pca_aliases <- function() {
  if (is.null(.PCA_ALIASES)) .PCA_ALIASES <<- jsonlite::fromJSON(file.path(.PCA_DIR, "spec", "column_aliases.json"), simplifyVector = FALSE)
  .PCA_ALIASES
}

`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a
.PT <- ggplot2::.pt
.size_pt <- function(d) d / (0.75 * .PT)
.lw <- function(pt) pt / (.PT * 0.75)
.ts <- function(pt) pt / .PT

pca_templates <- function() {
  tt <- pca_spec()$templates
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
  for (t in pca_spec()$templates) {
    if (identical(id, t$id) || id %in% unlist(t$legacy_ids)) return(t$id)
  }
  stop(sprintf("未知模板 / unknown template: '%s'", id))
}
get_template <- function(id) {
  id <- resolve_template_id(id)
  Filter(function(t) t$id == id, pca_spec()$templates)[[1]]
}

.text_keys <- c("title", "xlab", "ylab", "footnote", "legend_title", "cbar_label")
resolve_params <- function(id, params = NULL, demo = FALSE) {
  tpl <- get_template(id)
  p <- pca_spec()$defaults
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
# DataContract loader (Mode A: Coordinates Table & Mode B: Numeric Matrix SVD)
# -----------------------------------------------------------------------------
.pca_norm <- function(s) gsub("[^a-z0-9]", "", tolower(s %||% ""))
.pca_is_num <- function(v) {
  num <- suppressWarnings(as.numeric(v))
  !is.na(num) & is.finite(num)
}

.pca_read_table <- function(source) {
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

.pca_match_exact <- function(headers, aliases, exclude) {
  cand <- setdiff(headers, exclude)
  nm <- .pca_norm(cand)
  for (a in unlist(aliases)) {
    hit <- which(nm == .pca_norm(a))
    if (length(hit)) return(cand[hit[1]])
  }
  NULL
}

.pca_infer_group <- function(sample_name) {
  s <- trimws(sample_name)
  g <- sub("([_.\\-](rep|replicate|r|batch|sample|line|run)?[0-9]+)$", "", s, ignore.case = TRUE)
  ifelse(nzchar(g), g, s)
}

.pca_compute_svd <- function(mat, scale_features = FALSE) {
  pr <- stats::prcomp(mat, center = TRUE, scale. = isTRUE(scale_features))
  scores <- pr$x
  rot <- pr$rotation
  sdev <- pr$sdev
  tot_var <- sum(sdev^2)
  var_pct <- if (tot_var > 0) round(100 * (sdev^2) / tot_var, 1) else rep(0, length(sdev))
  if (length(var_pct) < 2) var_pct <- c(var_pct, rep(0, 2 - length(var_pct)))
  # Deterministic sign alignment matching Python _compute_svd_pca
  for (k in seq_len(min(3, ncol(rot)))) {
    idx_max <- which.max(abs(rot[, k]))
    if (rot[idx_max, k] < 0) scores[, k] <- -scores[, k]
  }
  if (ncol(scores) < 2) scores <- cbind(scores, 0)
  list(scores = scores, var_pct = var_pct)
}

design_guardrail <- function(design = NULL, d = NULL, show_ellipse = FALSE) {
  design <- design %||% list()
  n_total <- design$n_samples
  if (is.null(n_total) && !is.null(d) && nrow(d) > 0) {
    f0 <- sort(unique(d$facet))[1] %||% ""
    sub <- d[d$facet == f0 & d$layer != "grid", , drop = FALSE]
    n_total <- if (nrow(sub) > 0) nrow(sub) else nrow(d)
  }
  if (!is.null(n_total) && !is.na(as.integer(n_total)) && as.integer(n_total) < 3L) {
    return(list(
      level = "block",
      messages = sprintf("⛔ 样本量过少（总样本数 N = %d < 3）：PCA 在 1–2 个样本上退化为点或一维线段，无法进行有意义的主成分降维分析。请提供至少 3 个生物学样本。", as.integer(n_total))
    ))
  }
  min_group_n <- design$min_group_n
  small_groups <- character(0)
  if (!is.null(d) && nrow(d) > 0) {
    f0 <- sort(unique(d$facet))[1] %||% ""
    sub <- d[d$facet == f0 & d$layer != "grid", , drop = FALSE]
    eg <- ifelse(nzchar(sub$ellipse_group), sub$ellipse_group, sub$group)
    eg <- eg[nzchar(eg) & eg != "Reference"]
    if (length(eg)) {
      tb <- table(eg)
      small_groups <- sprintf("%s (n=%d)", names(tb)[tb < 3], as.integer(tb[tb < 3]))
      if (is.null(min_group_n)) min_group_n <- min(as.integer(tb))
    }
  }
  check_el <- isTRUE(show_ellipse) || isTRUE(design$show_ellipse) || !is.null(design$min_group_n)
  if (check_el && ((!is.null(min_group_n) && !is.na(as.integer(min_group_n)) && as.integer(min_group_n) < 3L) || length(small_groups) > 0)) {
    detail <- if (length(small_groups)) paste0("（", paste(small_groups, collapse = ", "), "）") else sprintf("（最小组样本数 n=%d）", as.integer(min_group_n))
    return(list(
      level = "caution",
      messages = paste0("⚠️ 分组重复数不足 3 ", detail, "：二维协方差 95% 置信椭圆要求每组至少 n ≥ 3 个样本；引擎已自动跳过样本数不足 3 的分组椭圆绘制。")
    ))
  }
  if (!length(design) && is.null(d)) {
    return(list(level = "unknown", messages = "未提供实验设计样本量信息；PCA 建议总样本数 ≥ 3，绘制 95% 置信椭圆建议每组 n ≥ 3。"))
  }
  if (isTRUE(design$batch_confounded)) {
    return(list(level = "caution", messages = "⚠️ 批次与实验条件完全混杂：建议在 PCA 中同时用颜色和形状映射 group 与 batch 以排查批次效应。"))
  }
  list(level = "ok", messages = character(0))
}

.pca_try_matrix_mode <- function(headers, body, scale_features = FALSE) {
  al <- pca_aliases()
  nh <- .pca_norm(headers)
  de_markers <- c("log2foldchange", "logfc", "avglog2fc", "padj", "fdr", "adjpval", "pvalue", "pval", "qvalue", "logrankp")
  if (any(nh %in% de_markers)) return(NULL)
  if (length(headers) < 4 || nrow(body) < 3) return(NULL)

  feat_aliases <- .pca_norm(unlist(al$feature_id_matrix))
  samp_aliases <- .pca_norm(unlist(al$sample_id))
  grp_aliases <- .pca_norm(unlist(al$optional$group))

  col_is_num <- function(j) {
    vals <- trimws(as.character(body[[j]]))
    vals <- vals[nzchar(vals)]
    length(vals) >= 3 && all(.pca_is_num(vals))
  }

  # Case 1: Samples x Features
  if (nh[1] %in% samp_aliases) {
    has_grp <- length(headers) >= 5 && (nh[2] %in% grp_aliases) && !col_is_num(2)
    fstart <- if (has_grp) 3L else 2L
    num_cols <- Filter(col_is_num, seq.int(fstart, length(headers)))
    if (length(num_cols) >= 3 && length(num_cols) == (length(headers) - fstart + 1L) && nrow(body) >= 3) {
      sids <- trimws(as.character(body[[1]]))
      sids[!nzchar(sids)] <- paste0("Sample_", which(!nzchar(sids)))
      grps <- if (has_grp) trimws(as.character(body[[2]])) else .pca_infer_group(sids)
      grps[!nzchar(grps)] <- "Group_1"
      mat <- do.call(cbind, lapply(num_cols, function(j) as.numeric(body[[j]])))
      svd_res <- .pca_compute_svd(mat, scale_features = scale_features)
      d <- data.frame(
        sample_id = sids, pc1 = as.numeric(svd_res$scores[, 1]), pc2 = as.numeric(svd_res$scores[, 2]),
        group = grps, ellipse_group = grps, shape = "", score = NA_real_, facet = "",
        pc1_var = svd_res$var_pct[1], pc2_var = svd_res$var_pct[2], label = "", layer = "sample",
        stringsAsFactors = FALSE
      )
      diag <- list(
        input_mode = "matrix_samples_x_features",
        mapped_columns = list(
          sample_id = headers[1],
          pc1 = sprintf("SVD_PC1 (%s%%)", svd_res$var_pct[1]),
          pc2 = sprintf("SVD_PC2 (%s%%)", svd_res$var_pct[2]),
          group = if (has_grp) headers[2] else "<inferred_from_sample_id>"
        ),
        n_input_rows = nrow(body), n_rows = nrow(d), n_features = length(num_cols),
        pc1_var = svd_res$var_pct[1], pc2_var = svd_res$var_pct[2],
        warnings = sprintf("检测到样本×特征数值矩阵（%d 个样本 × %d 个特征），已自动通过 SVD 计算主成分坐标：PC1 (%s%%), PC2 (%s%%)。",
                           nrow(d), length(num_cols), svd_res$var_pct[1], svd_res$var_pct[2])
      )
      return(list(data = d, diag = diag))
    }
  }

  # Case 2: Features x Samples
  if (nh[1] %in% feat_aliases || headers[1] == "") {
    num_cols <- Filter(col_is_num, seq.int(2L, length(headers)))
    if (length(num_cols) >= 3 && length(num_cols) == (length(headers) - 1L) && nrow(body) >= 3) {
      sids <- trimws(headers[num_cols])
      sids[!nzchar(sids)] <- paste0("Sample_", seq_along(sids))
      grps <- .pca_infer_group(sids)
      mat_fxs <- do.call(cbind, lapply(num_cols, function(j) as.numeric(body[[j]])))
      mat <- t(mat_fxs)
      svd_res <- .pca_compute_svd(mat, scale_features = scale_features)
      d <- data.frame(
        sample_id = sids, pc1 = as.numeric(svd_res$scores[, 1]), pc2 = as.numeric(svd_res$scores[, 2]),
        group = grps, ellipse_group = grps, shape = "", score = NA_real_, facet = "",
        pc1_var = svd_res$var_pct[1], pc2_var = svd_res$var_pct[2], label = "", layer = "sample",
        stringsAsFactors = FALSE
      )
      diag <- list(
        input_mode = "matrix_features_x_samples",
        mapped_columns = list(
          sample_id = "<matrix_columns>",
          pc1 = sprintf("SVD_PC1 (%s%%)", svd_res$var_pct[1]),
          pc2 = sprintf("SVD_PC2 (%s%%)", svd_res$var_pct[2]),
          group = "<inferred_from_sample_id>"
        ),
        n_input_rows = nrow(body), n_rows = nrow(d), n_features = nrow(body),
        pc1_var = svd_res$var_pct[1], pc2_var = svd_res$var_pct[2],
        warnings = sprintf("检测到特征×样本表达矩阵（%d 个特征 × %d 个样本），已自动通过 SVD 计算主成分坐标：PC1 (%s%%), PC2 (%s%%)。",
                           nrow(body), nrow(d), svd_res$var_pct[1], svd_res$var_pct[2])
      )
      return(list(data = d, diag = diag))
    }
  }
  NULL
}

.pca_map_columns <- function(headers, body, col_sample = NULL, col_pc1 = NULL, col_pc2 = NULL,
                             col_group = NULL, col_score = NULL, col_shape = NULL, col_facet = NULL) {
  al <- pca_aliases()
  for (nm in c("col_sample", "col_pc1", "col_pc2", "col_group", "col_score", "col_shape", "col_facet")) {
    v <- get(nm)
    if (!is.null(v) && nzchar(v) && !(v %in% headers)) {
      stop(sprintf("DataContractError: %s='%s' 不在表头中。可用列：%s", nm, v, paste(headers, collapse = ", ")))
    }
  }
  used <- character(0)
  warn <- character(0)

  c_pc1 <- if (!is.null(col_pc1) && nzchar(col_pc1)) col_pc1 else .pca_match_exact(headers, al$pc1, used)
  if (is.null(c_pc1)) {
    stop(paste0("DataContractError: 找不到主成分横轴坐标列（PC1 / Dim.1 / Axis.1 / PCoA1 / MDS1 / HARMONY_1），",
                "且输入表不是有效的表达矩阵（需 ≥3 个样本列 × ≥3 个特征行）。当前表头：", paste(headers, collapse = ", "), "。请在 col_pc1 中手动指定。"))
  }
  used <- c(used, c_pc1)

  c_pc2 <- if (!is.null(col_pc2) && nzchar(col_pc2)) col_pc2 else .pca_match_exact(headers, al$pc2, used)
  if (is.null(c_pc2)) c_pc2 <- .pca_match_exact(headers, al$pc2_fallback, used)
  if (is.null(c_pc2)) {
    stop(paste0("DataContractError: 找不到主成分纵轴坐标列（PC2 / Dim.2 / Axis.2 / PCoA2 / MDS2 / PC3 / HARMONY_2）。",
                "当前表头：", paste(headers, collapse = ", "), "。请在 col_pc2 中手动指定。"))
  }
  used <- c(used, c_pc2)

  c_sample <- if (!is.null(col_sample) && nzchar(col_sample)) col_sample else .pca_match_exact(headers, al$sample_id, used)
  if (is.null(c_sample) && "" %in% headers) c_sample <- ""
  if (is.null(c_sample) && nrow(body) > 0) {
    for (h in setdiff(headers, used)) {
      vals <- body[[which(headers == h)[1]]][seq_len(min(50, nrow(body)))]
      vals <- vals[nzchar(trimws(vals))]
      if (length(vals) && sum(.pca_is_num(vals)) < 0.5 * length(vals)) { c_sample <- h; break }
    }
  }
  if (is.null(c_sample)) warn <- c(warn, "未找到样本 ID 列，将自动按行号命名为 Sample_1, Sample_2 ...") else used <- c(used, c_sample)

  optional <- list()
  exp_opt <- list(group = col_group, score = col_score, shape = col_shape, facet = col_facet)
  for (key in names(al$optional)) {
    if (!is.null(exp_opt[[key]]) && nzchar(exp_opt[[key]])) {
      optional[[key]] <- exp_opt[[key]]
      used <- c(used, exp_opt[[key]])
    } else {
      hit <- .pca_match_exact(headers, al$optional[[key]], used)
      if (!is.null(hit)) {
        optional[[key]] <- hit
        used <- c(used, hit)
      }
    }
  }
  list(sample_id = c_sample, pc1 = c_pc1, pc2 = c_pc2, optional = optional, warnings = warn)
}

load_pca_data <- function(source, col_sample = NULL, col_pc1 = NULL, col_pc2 = NULL,
                          col_group = NULL, col_score = NULL, col_shape = NULL, col_facet = NULL,
                          scale_features = FALSE, design = NULL) {
  tb <- .pca_read_table(source)
  headers <- tb$headers; body <- tb$body

  if ((is.null(col_pc1) || !nzchar(col_pc1)) && (is.null(col_pc2) || !nzchar(col_pc2))) {
    al <- pca_aliases()
    p1 <- .pca_match_exact(headers, al$pc1, character(0))
    p2 <- if (!is.null(p1)) (.pca_match_exact(headers, al$pc2, p1) %||% .pca_match_exact(headers, al$pc2_fallback, p1)) else NULL
    if (is.null(p1) || is.null(p2)) {
      mat_res <- .pca_try_matrix_mode(headers, body, scale_features = scale_features)
      if (!is.null(mat_res)) {
        g <- design_guardrail(design, d = mat_res$data)
        mat_res$diag$guardrail <- g$level
        mat_res$diag$warnings <- c(mat_res$diag$warnings, g$messages)
        return(mat_res)
      }
    }
  }

  m <- .pca_map_columns(headers, body, col_sample, col_pc1, col_pc2, col_group, col_score, col_shape, col_facet)
  warn <- m$warnings
  col <- function(name) {
    if (is.null(name)) return(rep("", nrow(body)))
    i <- which(headers == name)[1]
    if (is.na(i) || i > ncol(body)) return(rep("", nrow(body)))
    trimws(as.character(body[[i]]))
  }
  xs <- suppressWarnings(as.numeric(col(m$pc1)))
  ys <- suppressWarnings(as.numeric(col(m$pc2)))
  ok <- !is.na(xs) & !is.na(ys) & is.finite(xs) & is.finite(ys)
  dropped <- sum(!ok)
  if (!any(ok)) stop(sprintf("DataContractError: 列 pc1='%s', pc2='%s' 中没有任何有效数值行（共 %d 行）。请检查列映射。", m$pc1, m$pc2, nrow(body)))
  if (dropped) warn <- c(warn, sprintf("已剔除 %d 行（PC1 或 PC2 为空 / NA / 非数值），保留 %d 行。", dropped, sum(ok)))

  opt <- m$optional
  sid <- col(m$sample_id); sid[!nzchar(sid)] <- paste0("Sample_", which(!nzchar(sid)))
  grp <- col(opt$group)
  egrp <- col(opt$ellipse_group); egrp[!nzchar(egrp)] <- grp[!nzchar(egrp)]
  lyr <- col(opt$layer); lyr[!nzchar(lyr)] <- "sample"

  d <- data.frame(
    sample_id = sid, pc1 = xs, pc2 = ys,
    group = grp, ellipse_group = egrp,
    shape = col(opt$shape),
    score = suppressWarnings(as.numeric(col(opt$score))),
    facet = col(opt$facet),
    pc1_var = suppressWarnings(as.numeric(col(opt$pc1_var))),
    pc2_var = suppressWarnings(as.numeric(col(opt$pc2_var))),
    label = col(opt$label),
    layer = lyr,
    stringsAsFactors = FALSE
  )[ok, , drop = FALSE]
  rownames(d) <- NULL

  v1_ok <- d$pc1_var[!is.na(d$pc1_var)]
  v2_ok <- d$pc2_var[!is.na(d$pc2_var)]
  if (length(v1_ok) && length(v2_ok)) {
    pc1_var <- v1_ok[1]; pc2_var <- v2_ok[1]
  } else {
    vx <- if (nrow(d) > 1) stats::var(d$pc1) else 1
    vy <- if (nrow(d) > 1) stats::var(d$pc2) else 1
    tot <- vx + vy
    pc1_var <- if (tot > 0) round(100 * vx / tot, 1) else 50.0
    pc2_var <- if (tot > 0) round(100 * vy / tot, 1) else 50.0
    d$pc1_var <- pc1_var; d$pc2_var <- pc2_var
  }

  g <- design_guardrail(design, d = d)
  warn <- c(warn, g$messages)
  mapped <- c(list(sample_id = m$sample_id, pc1 = m$pc1, pc2 = m$pc2), opt)
  list(data = d, diag = list(
    input_mode = "coordinates_table", mapped_columns = mapped,
    n_input_rows = nrow(body), n_rows = nrow(d), n_dropped = dropped,
    pc1_var = pc1_var, pc2_var = pc2_var,
    guardrail = g$level, warnings = as.list(warn)
  ))
}

# -----------------------------------------------------------------------------
# Statistical & Text Helpers (95% Confidence Ellipse & KDE & Markup)
# -----------------------------------------------------------------------------
.pca_fmt_num <- function(v) {
  if (is.null(v) || is.na(v)) return("")
  if (abs(v - round(v)) < 1e-6 && abs(v) >= 1.0) return(as.character(as.integer(round(v))))
  if (abs(v) < 1.0) sprintf("%.2f", v) else sprintf("%.1f", v)
}

.pca_summary_ctx <- function(d, p) {
  s_recs <- d[d$layer != "grid", , drop = FALSE]
  if (!nrow(s_recs)) s_recs <- d
  f0 <- sort(unique(s_recs$facet))[1] %||% ""
  sub <- s_recs[s_recs$facet == f0, , drop = FALSE]
  grps <- unique(sub$group[nzchar(sub$group) & sub$group != "Reference"])
  v1 <- if (nrow(sub) && !is.na(sub$pc1_var[1])) sub$pc1_var[1] else 0
  v2 <- if (nrow(sub) && !is.na(sub$pc2_var[1])) sub$pc2_var[1] else 0
  counts <- list(n_samples = nrow(sub), n_total_rows = nrow(d), n_groups = max(1L, length(grps)), pc1_var = v1, pc2_var = v2)
  ctx <- list(
    pc1_var = .pca_fmt_num(v1),
    pc2_var = .pca_fmt_num(v2),
    n_samples = formatC(nrow(sub), format = "d", big.mark = ","),
    n_groups = as.character(max(1L, length(grps)))
  )
  list(counts = counts, ctx = ctx)
}

.pca_fill <- function(s, ctx) {
  out <- s %||% ""
  for (k in names(ctx)) out <- gsub(paste0("{", k, "}"), as.character(ctx[[k]]), out, fixed = TRUE)
  out
}

.pca_to_sup <- function(s) {
  chartr("0123456789+-", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b", s)
}

.pca_plain_label <- function(s, ctx) {
  out <- .pca_fill(s, ctx)
  out <- gsub("\\*([^*]+)\\*", "\\1", out)
  out <- gsub("_\\{([^}]+)\\}", "\\1", out)
  while (grepl("\\^\\{([^}]+)\\}", out)) {
    m <- regexpr("\\^\\{([^}]+)\\}", out)
    raw <- regmatches(out, m)
    inner <- sub("^\\^\\{([^}]+)\\}$", "\\1", raw)
    regmatches(out, m) <- .pca_to_sup(inner)
  }
  out
}

.pca_html <- function(s, ctx) {
  out <- .pca_fill(s, ctx)
  if (!nzchar(out)) return("")
  out <- gsub("\\*([^*]+)\\*", "<i>\\1</i>", out)
  out <- gsub("_\\{([^}]+)\\}", "<sub>\\1</sub>", out)
  out <- gsub("\\^\\{([^}]+)\\}", "<sup>\\1</sup>", out)
  out <- gsub("\n", "<br>", out, fixed = TRUE)
  out
}

compute_confidence_ellipse <- function(xs, ys, level = 0.95, scale = 1.0, n_pts = 120L) {
  x <- as.numeric(xs); y <- as.numeric(ys)
  if (length(x) < 3L) return(NULL)
  mx <- mean(x); my <- mean(y)
  cv <- stats::cov(cbind(x, y))
  if (any(!is.finite(cv))) return(NULL)
  eig <- eigen(cv, symmetric = TRUE)
  max_ev <- max(c(eig$values, 1e-6))
  vals <- pmax(eig$values, max_ev * 0.14)
  lv <- min(max(as.numeric(level), 0.10), 0.999)
  chi2_df2 <- -2.0 * log(1.0 - lv)
  rad <- sqrt(chi2_df2) * as.numeric(scale)
  theta <- seq(0, 2 * pi, length.out = n_pts)
  uc <- rbind(cos(theta), sin(theta))
  tr <- eig$vectors %*% diag(sqrt(vals) * rad, 2, 2)
  pts <- t(tr %*% uc)
  data.frame(x = pts[, 1] + mx, y = pts[, 2] + my)
}

.pca_kde_1d <- function(vals, grid, bw_scale = 1.05) {
  v <- as.numeric(vals)
  n <- length(v)
  if (!n) return(rep(0, length(grid)))
  sdv <- if (n > 1) stats::sd(v) else 0.05
  iqr <- if (n > 2) diff(stats::quantile(v, c(0.25, 0.75), names = FALSE)) else sdv
  sigma <- if (iqr > 0) min(sdv, iqr / 1.34) else sdv
  if (sigma <= 1e-6) sigma <- max(sdv, 0.05)
  bw <- max(1.06 * sigma * (n^(-0.2)) * bw_scale, (max(grid) - min(grid)) / 60.0)
  vapply(grid, function(g) mean(exp(-0.5 * ((g - v) / bw)^2)) / (bw * sqrt(2 * pi)), 0.0)
}

.pca_ordered_groups <- function(d, p) {
  present <- unique(d$group[nzchar(d$group)])
  pref <- unlist(p$legend_order)
  c(intersect(pref, present), setdiff(present, pref))
}

.pca_group_colors <- function(groups, p) {
  gc <- p$group_colors %||% list()
  pal <- unlist(p$palette) %||% c("#1F77B4", "#FF7F0E", "#2CA02C", "#D62728", "#9467BD", "#8C564B")
  out <- character(length(groups))
  names(out) <- groups
  idx <- 1L
  for (g in groups) {
    if (!is.null(gc[[g]])) {
      out[g] <- gc[[g]]
    } else if (identical(g, "Reference")) {
      out[g] <- p$col_reference %||% "#D3D3D3"
    } else {
      out[g] <- pal[((idx - 1L) %% length(pal)) + 1L]
      idx <- idx + 1L
    }
  }
  out
}

.pca_limits <- function(d, p, pad_frac = 0.12) {
  if (!is.null(p$xlim) && length(p$xlim) == 2) {
    xl <- as.numeric(unlist(p$xlim))
  } else {
    rng <- range(d$pc1, na.rm = TRUE)
    sp <- max(diff(rng), 1e-3)
    xl <- c(rng[1] - sp * pad_frac, rng[2] + sp * pad_frac)
  }
  if (!is.null(p$ylim) && length(p$ylim) == 2) {
    yl <- as.numeric(unlist(p$ylim))
  } else {
    rng <- range(d$pc2, na.rm = TRUE)
    sp <- max(diff(rng), 1e-3)
    yl <- c(rng[1] - sp * pad_frac, rng[2] + sp * pad_frac)
  }
  list(x = xl, y = yl)
}

.pca_theme <- function(p) {
  ff <- p$font_family %||% "Arial"
  lw <- .lw(as.numeric(p$axis_line_width %||% 0.8))
  fc <- p$frame_color %||% "#111111"
  frame <- p$frame %||% "box"
  if (identical(frame, "corner_axes")) {
    return(theme_void(base_family = ff) + theme(
      plot.title = ggtext::element_markdown(size = as.numeric(p$title_size %||% 11), hjust = 0.5, margin = margin(b = 8)),
      plot.margin = margin(10, 12, 16, 16)
    ))
  }
  show_ticks <- isTRUE(p$show_ticks %||% TRUE)
  show_lbls <- isTRUE(p$show_tick_labels %||% TRUE)
  th <- theme_bw(base_family = ff) + theme(
    panel.grid.minor = element_blank(),
    panel.grid.major = if (isTRUE(p$grid)) element_line(colour = "#E2E2E2", linewidth = .lw(0.45)) else element_blank(),
    axis.title.x = ggtext::element_markdown(size = as.numeric(p$axis_title_size %||% 9.5), colour = "#111111", margin = margin(t = 5)),
    axis.title.y = ggtext::element_markdown(size = as.numeric(p$axis_title_size %||% 9.5), colour = "#111111", margin = margin(r = 5)),
    axis.text.x = if (show_lbls) element_text(size = as.numeric(p$tick_size %||% 8), colour = "#111111") else element_blank(),
    axis.text.y = if (show_lbls) element_text(size = as.numeric(p$tick_size %||% 8), colour = "#111111") else element_blank(),
    axis.ticks = if (show_ticks) element_line(colour = fc, linewidth = lw) else element_blank(),
    axis.ticks.length = unit(if (show_ticks) 3.2 else 0, "pt"),
    plot.title = ggtext::element_markdown(size = as.numeric(p$title_size %||% 10.5), hjust = 0.5, colour = p$title_color %||% "#111111", margin = margin(b = 6))
  )
  if (identical(frame, "classic")) {
    th <- th + theme(panel.border = element_blank(), axis.line = element_line(colour = fc, linewidth = lw))
  } else {
    th <- th + theme(panel.border = element_rect(colour = fc, fill = NA, linewidth = lw), axis.line = element_blank())
  }
  th
}

.pca_scales <- function(p, lim) {
  xb <- if (!is.null(p$x_tick_step)) {
    st <- as.numeric(p$x_tick_step)
    seq(ceiling(lim$x[1] / st) * st, lim$x[2] + 1e-6, by = st)
  } else waiver()
  yb <- if (!is.null(p$y_tick_step)) {
    st <- as.numeric(p$y_tick_step)
    seq(ceiling(lim$y[1] / st) * st, lim$y[2] + 1e-6, by = st)
  } else waiver()
  list(
    scale_x_continuous(breaks = xb, expand = c(0, 0)),
    scale_y_continuous(breaks = yb, expand = c(0, 0)),
    coord_cartesian(xlim = lim$x, ylim = lim$y, clip = "on")
  )
}

# -----------------------------------------------------------------------------
# Layout Renderers
# -----------------------------------------------------------------------------
.pca_render_ellipse <- function(d, p, ctx) {
  ff <- p$font_family %||% "Arial"
  lim <- .pca_limits(d, p, pad_frac = 0.12)
  warn <- character(0)
  if (!any(nzchar(d$group))) { d$group <- "Samples"; d$ellipse_group <- "Samples" }
  groups <- .pca_ordered_groups(d, p)
  gmap <- .pca_group_colors(groups, p)
  emap <- p$ellipse_colors %||% list()

  g <- ggplot()
  if (isTRUE(p$show_zero_lines)) {
    g <- g + geom_hline(yintercept = 0, linetype = "dashed", colour = "#888888", linewidth = .lw(0.5)) +
      geom_vline(xintercept = 0, linetype = "dashed", colour = "#888888", linewidth = .lw(0.5))
  }

  # 1. Confidence ellipses
  if (isTRUE(p$show_ellipse)) {
    eg_col <- ifelse(nzchar(d$ellipse_group), d$ellipse_group, d$group)
    egroups <- unique(eg_col[nzchar(eg_col) & eg_col != "Reference"])
    for (eg in egroups) {
      sub <- d[eg_col == eg, , drop = FALSE]
      if (nrow(sub) < 3L) {
        warn <- c(warn, sprintf("分组 '%s' 样本数 n=%d < 3，已跳过 95%% 置信椭圆绘制。", eg, nrow(sub)))
        next
      }
      el_df <- compute_confidence_ellipse(
        sub$pc1, sub$pc2,
        level = as.numeric(p$ellipse_level %||% 0.95),
        scale = as.numeric(p$ellipse_scale %||% 1.0)
      )
      if (!is.null(el_df)) {
        cfill <- emap[[eg]] %||% gmap[[eg]] %||% "#888888"
        cedge <- if (isTRUE(p$ellipse_edge %||% TRUE)) cfill else NA
        g <- g + geom_polygon(
          data = el_df, aes(x = x, y = y),
          fill = scales::alpha(cfill, as.numeric(p$ellipse_alpha %||% 0.16)),
          colour = cedge,
          linewidth = if (isTRUE(p$ellipse_edge %||% TRUE)) .lw(as.numeric(p$ellipse_line_width %||% 1.0)) else 0
        )
      }
    }
  }

  # 2. Scatter points
  dd <- as.numeric(p$point_size %||% 5.5)
  al <- as.numeric(p$point_alpha %||% 0.92)
  ec <- p$point_edge_color
  ew <- as.numeric(p$point_edge_width %||% 0)
  if ("Reference" %in% groups) {
    d_ref <- d[d$group == "Reference", , drop = FALSE]
    g <- g + geom_point(data = d_ref, aes(pc1, pc2), colour = gmap["Reference"], size = .size_pt(dd), alpha = 0.82, shape = 16)
  }
  d_fg <- d[d$group != "Reference", , drop = FALSE]
  d_fg$group <- factor(d_fg$group, levels = setdiff(groups, "Reference"))
  if (!is.null(ec) && nzchar(ec) && ew > 0) {
    g <- g + geom_point(data = d_fg, aes(pc1, pc2, fill = group), shape = 21, colour = ec, stroke = .lw(ew), size = .size_pt(dd), alpha = al) +
      scale_fill_manual(values = gmap[setdiff(groups, "Reference")], labels = function(x) vapply(x, function(k) .pca_plain_label((p$legend_labels %||% list())[[k]] %||% k, ctx), ""))
  } else {
    g <- g + geom_point(data = d_fg, aes(pc1, pc2, colour = group), shape = 16, size = .size_pt(dd), alpha = al) +
      scale_colour_manual(values = gmap[setdiff(groups, "Reference")], labels = function(x) vapply(x, function(k) .pca_plain_label((p$legend_labels %||% list())[[k]] %||% k, ctx), ""))
  }

  # 3. Trajectory arrows
  for (arr in (p$trajectory_arrows %||% list())) {
    ends_str <- if (isTRUE(arr$both)) "both" else "last"
    curv <- as.numeric(arr$curvature %||% 0)
    g <- g + geom_curve(
      data = data.frame(x0 = as.numeric(arr$x0), y0 = as.numeric(arr$y0), x1 = as.numeric(arr$x1), y1 = as.numeric(arr$y1)),
      aes(x = x0, y = y0, xend = x1, yend = y1),
      curvature = curv, colour = arr$color %||% "#111111", linewidth = .lw(as.numeric(arr$lw %||% 1.2)),
      arrow = arrow(ends = ends_str, length = unit(6, "pt"), type = "closed")
    )
  }

  # 4. Text annotations
  for (ann in (p$text_annotations %||% list())) {
    g <- g + annotate(
      "richtext",
      x = as.numeric(ann$x), y = as.numeric(ann$y),
      label = .pca_html(ann$text %||% "", ctx),
      hjust = 0, vjust = 0.5,
      size = .ts(as.numeric(ann$size %||% 9)),
      fontface = if (isTRUE(ann$bold)) "bold" else "plain",
      colour = ann$color %||% "#111111",
      fill = NA, label.colour = NA, label.padding = unit(0, "pt"),
      family = ff
    )
  }

  # 5. Corner L-bar axes if frame == "corner_axes"
  if (identical(p$frame, "corner_axes")) {
    x0 <- lim$x[1]; x1 <- lim$x[2]; y0 <- lim$y[1]; y1 <- lim$y[2]
    dx <- (x1 - x0) * 0.16; dy <- (y1 - y0) * 0.16
    bx <- x0 + (x1 - x0) * 0.03; by <- y0 + (y1 - y0) * 0.04
    g <- g +
      annotate("segment", x = bx, xend = bx + dx, y = by, yend = by, colour = "#000000", linewidth = .lw(2.4)) +
      annotate("segment", x = bx, xend = bx, y = by, yend = by + dy, colour = "#000000", linewidth = .lw(2.4)) +
      annotate("text", x = bx + dx * 0.5, y = by - dy * 0.28, label = .pca_plain_label(p$xlab %||% "PC1", ctx), size = .ts(as.numeric(p$axis_title_size %||% 10.5)), family = ff) +
      annotate("text", x = bx - dx * 0.25, y = by + dy * 0.5, label = .pca_plain_label(p$ylab %||% "PC2", ctx), angle = 90, size = .ts(as.numeric(p$axis_title_size %||% 10.5)), family = ff)
  }

  g <- g + .pca_scales(p, lim) + .pca_theme(p) +
    labs(
      title = if (nzchar(p$title %||% "")) .pca_html(p$title, ctx) else NULL,
      x = if (identical(p$frame, "corner_axes")) NULL else .pca_html(p$xlab %||% "", ctx),
      y = if (identical(p$frame, "corner_axes")) NULL else .pca_html(p$ylab %||% "", ctx),
      colour = .pca_plain_label(p$legend_title %||% "", ctx),
      fill = .pca_plain_label(p$legend_title %||% "", ctx)
    )

  leg_mode <- p$legend %||% "right"
  if (identical(leg_mode, "none")) {
    g <- g + theme(legend.position = "none")
  } else if (identical(leg_mode, "top") || identical(leg_mode, "top_left_stack")) {
    g <- g + theme(
      legend.position = "top",
      legend.direction = if (identical(leg_mode, "top_left_stack")) "vertical" else "horizontal",
      legend.justification = if (identical(leg_mode, "top_left_stack")) "left" else "center",
      legend.title = element_blank(),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 10), family = ff),
      legend.key.size = unit(10, "pt")
    )
  } else {
    g <- g + theme(
      legend.position = "right",
      legend.title = element_text(size = as.numeric(p$legend_size %||% 9) * 1.05, family = ff),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 9), family = ff)
    )
  }
  list(plot = g, labelled = character(0), warnings = warn)
}

.pca_render_continuous <- function(d, p, ctx) {
  ff <- p$font_family %||% "Arial"
  lim <- .pca_limits(d, p, pad_frac = 0.08)
  cols <- unlist(p$cmap_colors) %||% c("#053061", "#F7F7F7", "#67001F")
  clims <- if (!is.null(p$cbar_limits) && length(p$cbar_limits) == 2) as.numeric(unlist(p$cbar_limits)) else range(d$score, na.rm = TRUE)
  cbrks <- if (!is.null(p$cbar_ticks)) as.numeric(unlist(p$cbar_ticks)) else waiver()
  clbls <- if (!is.null(p$cbar_tick_labels)) vapply(unlist(p$cbar_tick_labels), function(x) .pca_plain_label(x, ctx), "") else waiver()

  g <- ggplot(d, aes(pc1, pc2, colour = score)) +
    geom_point(size = .size_pt(as.numeric(p$point_size %||% 3.2)), alpha = as.numeric(p$point_alpha %||% 0.88), shape = 16) +
    scale_colour_gradientn(colours = cols, limits = clims, breaks = cbrks, labels = clbls, name = .pca_plain_label(p$cbar_label %||% "", ctx)) +
    .pca_scales(p, lim) + .pca_theme(p) +
    labs(x = .pca_html(p$xlab %||% "", ctx), y = .pca_html(p$ylab %||% "", ctx))

  if (nzchar(p$title %||% "")) {
    if (isTRUE(p$title_inside)) {
      g <- g + annotate("richtext", x = lim$x[1] + diff(lim$x) * 0.03, y = lim$y[2] - diff(lim$y) * 0.02,
                        label = .pca_html(p$title, ctx), hjust = 0, vjust = 1,
                        size = .ts(as.numeric(p$title_size %||% 11)), colour = p$title_color %||% "#243746",
                        fill = NA, label.colour = NA, label.padding = unit(0, "pt"), family = ff)
    } else {
      g <- g + labs(title = .pca_html(p$title, ctx))
    }
  }
  list(plot = g, labelled = character(0), warnings = character(0))
}

.pca_render_facet_continuous <- function(d, p, ctx) {
  ff <- p$font_family %||% "Arial"
  present <- unique(d$facet[nzchar(d$facet)])
  pref <- unlist(p$facet_order)
  facets <- c(intersect(pref, present), setdiff(present, pref))
  if (!length(facets)) return(.pca_render_continuous(d, p, ctx))

  lim <- .pca_limits(d, p, pad_frac = 0.08)
  cols <- unlist(p$cmap_colors) %||% c("#053061", "#F7F7F7", "#67001F")
  vmax_map <- p$facet_vmax %||% list()

  plist <- lapply(facets, function(fn) {
    sub <- d[d$facet == fn, , drop = FALSE]
    sub <- sub[order(sub$score), , drop = FALSE]
    vmax <- as.numeric(vmax_map[[fn]] %||% max(sub$score, 0.1, na.rm = TRUE))
    ggplot(sub, aes(pc1, pc2, colour = score)) +
      geom_point(size = .size_pt(as.numeric(p$point_size %||% 2.8)), alpha = as.numeric(p$point_alpha %||% 0.95), shape = 16) +
      scale_colour_gradientn(colours = cols, limits = c(0, vmax), name = .pca_plain_label(p$cbar_label %||% "Norm. exp.", ctx)) +
      .pca_scales(p, lim) + .pca_theme(p) +
      labs(title = fn, x = .pca_html(p$xlab %||% "PC1", ctx), y = .pca_html(p$ylab %||% "PC2", ctx)) +
      theme(
        legend.position = "right",
        legend.key.width = unit(4, "pt"),
        legend.key.height = unit(28, "pt"),
        legend.title = element_text(size = 7, family = ff),
        legend.text = element_text(size = 6.8, family = ff)
      )
  })
  g <- patchwork::wrap_plots(plist, ncol = as.integer(p$panel_ncol %||% 2))
  list(plot = g, labelled = character(0), warnings = character(0))
}

.pca_render_biplot_density <- function(d, p, ctx) {
  ff <- p$font_family %||% "Arial"
  lim <- .pca_limits(d, p, pad_frac = 0.10)
  cols <- unlist(p$cmap_colors) %||% c("#440154", "#21918C", "#FDE725")
  g_recs <- d[d$layer == "grid", , drop = FALSE]
  s_recs <- d[d$layer != "grid", , drop = FALSE]

  g <- ggplot()
  if (nrow(g_recs) > 0) {
    g <- g + geom_point(data = g_recs, aes(pc1, pc2, colour = score), shape = 15, size = 1.65) +
      scale_colour_gradientn(colours = cols, limits = c(100, 2450), name = .pca_plain_label(p$cbar_label %||% "Pixel count", ctx))
  } else {
    g <- g + geom_bin2d(data = s_recs, aes(pc1, pc2), bins = 28) +
      scale_fill_gradientn(colours = cols, name = .pca_plain_label(p$cbar_label %||% "Pixel count", ctx))
  }

  if (nrow(s_recs) > 0) {
    d_open <- s_recs[s_recs$group == "Pantropical plots" | !nzchar(s_recs$group), , drop = FALSE]
    d_col <- s_recs[s_recs$group != "Pantropical plots" & nzchar(s_recs$group), , drop = FALSE]
    if (nrow(d_open)) {
      g <- g + geom_point(data = d_open, aes(pc1, pc2), shape = 21, fill = NA, colour = "#FFFFFF", stroke = 0.45, size = 1.8, alpha = 0.6)
    }
    if (nrow(d_col)) {
      gc <- p$group_colors %||% list()
      fcols <- vapply(d_col$group, function(k) gc[[k]] %||% "#F18F01", "")
      g <- g + geom_point(data = d_col, aes(pc1, pc2), shape = 21, fill = fcols, colour = "#FFFFFF", stroke = 0.45, size = 1.9)
    }
  }

  for (ld in (p$loadings %||% list())) {
    vx <- as.numeric(ld$x); vy <- as.numeric(ld$y)
    lx <- as.numeric(ld$lx %||% (vx * 1.18)); ly <- as.numeric(ld$ly %||% (vy * 1.18))
    g <- g +
      annotate("segment", x = 0, y = 0, xend = vx, yend = vy, colour = "#29C5D6", linewidth = .lw(1.05),
               arrow = arrow(length = unit(5, "pt"), type = "open")) +
      annotate("richtext", x = lx, y = ly, label = .pca_html(ld$name, ctx), colour = "#D90000", fontface = "bold",
               size = .ts(8.8), fill = scales::alpha("#FFFFFF", 0.65), label.colour = NA, label.padding = unit(0.8, "pt"), family = ff)
  }

  g <- g + .pca_scales(p, lim) + .pca_theme(p) +
    labs(x = .pca_html(p$xlab %||% "PC1", ctx), y = .pca_html(p$ylab %||% "PC3", ctx))
  list(plot = g, labelled = character(0), warnings = character(0))
}

.pca_render_marginal_kde <- function(d, p, ctx) {
  ff <- p$font_family %||% "Arial"
  lim <- .pca_limits(d, p, pad_frac = 0.12)
  if (!any(nzchar(d$group))) d$group <- "Cohort 1"
  groups <- .pca_ordered_groups(d, p)
  gmap <- .pca_group_colors(groups, p)

  p_main <- ggplot(d, aes(pc1, pc2, fill = group)) +
    geom_point(shape = 21, colour = p$point_edge_color %||% "#FFFFFF", stroke = .lw(as.numeric(p$point_edge_width %||% 0.5)),
               size = .size_pt(as.numeric(p$point_size %||% 4.8)), alpha = as.numeric(p$point_alpha %||% 0.96)) +
    scale_fill_manual(values = gmap) +
    .pca_scales(p, lim) + .pca_theme(p) +
    labs(x = .pca_html(p$xlab %||% "PC1", ctx), y = .pca_html(p$ylab %||% "PC2", ctx), fill = NULL) +
    theme(legend.position = "right", legend.text = element_text(size = as.numeric(p$legend_size %||% 9), family = ff))

  xg <- seq(lim$x[1], lim$x[2], length.out = 140)
  yg <- seq(lim$y[1], lim$y[2], length.out = 140)
  df_top <- do.call(rbind, lapply(groups, function(g) {
    xs <- d$pc1[d$group == g]
    data.frame(x = xg, d = .pca_kde_1d(xs, xg), group = factor(g, levels = groups))
  }))
  df_right <- do.call(rbind, lapply(groups, function(g) {
    ys <- d$pc2[d$group == g]
    data.frame(y = yg, d = .pca_kde_1d(ys, yg), group = factor(g, levels = groups))
  }))

  p_top <- ggplot(df_top, aes(x = x, y = d, fill = group, colour = group)) +
    geom_area(alpha = 0.22, position = "identity", linewidth = .lw(0.9)) +
    scale_fill_manual(values = gmap) + scale_colour_manual(values = gmap) +
    coord_cartesian(xlim = lim$x, expand = FALSE) +
    labs(title = p$title %||% "Cohort") +
    theme_classic(base_family = ff) +
    theme(legend.position = "none", axis.title = element_blank(), axis.text = element_blank(), axis.ticks.y = element_blank(),
          plot.title = element_text(hjust = 0.5, size = as.numeric(p$title_size %||% 11.5)))

  p_right <- ggplot(df_right, aes(x = d, y = y, fill = group, colour = group)) +
    geom_area(alpha = 0.22, position = "identity", orientation = "y", linewidth = .lw(0.9)) +
    scale_fill_manual(values = gmap) + scale_colour_manual(values = gmap) +
    coord_cartesian(ylim = lim$y, expand = FALSE) +
    theme_classic(base_family = ff) +
    theme(legend.position = "none", axis.title = element_blank(), axis.text = element_blank(), axis.ticks.x = element_blank())

  p_corner <- ggplot() +
    annotate("richtext", x = 0.02, y = 0.5, label = .pca_html(p$r2_text %||% "", ctx), hjust = 0, vjust = 0.5,
             size = .ts(8.8), fill = NA, label.colour = NA, label.padding = unit(0, "pt"), family = ff) +
    coord_cartesian(xlim = c(0, 1), ylim = c(0, 1), clip = "off") + theme_void(base_family = ff)

  g <- (p_top + p_corner + p_main + p_right) + patchwork::plot_layout(ncol = 2, widths = c(3.8, 1.3), heights = c(1.1, 3.6), guides = "collect")
  list(plot = g, labelled = character(0), warnings = character(0))
}

.pca_render_integration_grid <- function(d, p, ctx) {
  ff <- p$font_family %||% "Arial"
  gmap <- p$group_colors %||% list()
  panels <- c("Technology|PCA", "Technology|HARMONY", "Unique|PCA", "Unique|HARMONY", "Clusters|PCA", "Clusters|HARMONY")
  plist <- lapply(seq_along(panels), function(i) {
    fn <- panels[i]
    r_i <- (i - 1L) %/% 2L + 1L
    c_i <- (i - 1L) %% 2L + 1L
    sub <- d[d$facet == fn, , drop = FALSE]
    if (!nrow(sub)) sub <- d
    if (r_i == 2L) sub <- sub[order(sub$group != "no"), , drop = FALSE]
    cols <- vapply(sub$group, function(k) gmap[[k]] %||% "#3B7BBF", "")
    xl <- if (c_i == 1L) c(-14, 11.2) else c(-11, 8.2)
    ggplot(sub, aes(pc1, pc2)) +
      geom_point(colour = cols, size = .size_pt(as.numeric(p$point_size %||% 1.3)), alpha = as.numeric(p$point_alpha %||% 0.78), shape = 16) +
      coord_cartesian(xlim = xl, ylim = c(-11, 7.5)) +
      theme_bw(base_family = ff) +
      theme(
        panel.grid = element_blank(),
        axis.text = element_text(size = as.numeric(p$tick_size %||% 8)),
        axis.title = element_text(size = as.numeric(p$axis_title_size %||% 10))
      ) +
      labs(
        x = if (r_i == 3L) (if (c_i == 1L) (p$xlab %||% "PC1") else (p$xlab_right %||% "HARMONY_1")) else NULL,
        y = if (r_i == 2L) (if (c_i == 1L) (p$ylab %||% "PC2") else (p$ylab_right %||% "HARMONY_2")) else NULL
      )
  })
  g <- patchwork::wrap_plots(plist, ncol = 2)
  list(plot = g, labelled = character(0), warnings = character(0))
}

.pca_layout_ok <- function(d, p) {
  reqs <- unlist(p$requires)
  for (req in reqs) {
    if (identical(req, "facet") && !any(nzchar(d$facet))) return("当前数据缺少分面列 'facet'")
    if (identical(req, "score") && !any(!is.na(d$score))) return("当前数据缺少连续数值列 'score'")
  }
  ""
}

plot_pca <- function(d, template_id, params = list(), demo = FALSE) {
  tid <- resolve_template_id(template_id)
  p <- resolve_params(tid, params, demo)
  sc <- .pca_summary_ctx(d, p)
  counts <- sc$counts; ctx <- sc$ctx
  layout <- p$layout %||% "ellipse"
  warn <- character(0)
  why <- .pca_layout_ok(d, p)
  if (nzchar(why)) {
    warn <- paste0(why, "；已自动退回为通用分组 PCA 散点/置信椭圆图。")
    layout <- "ellipse"; p$layout <- "ellipse"
  }
  r <- switch(
    layout,
    continuous = .pca_render_continuous(d, p, ctx),
    facet_continuous = .pca_render_facet_continuous(d, p, ctx),
    biplot_density = .pca_render_biplot_density(d, p, ctx),
    marginal_kde = .pca_render_marginal_kde(d, p, ctx),
    integration_grid = .pca_render_integration_grid(d, p, ctx),
    .pca_render_ellipse(d, p, ctx)
  )
  warn <- c(warn, r$warnings)
  list(plot = r$plot, template_id = tid, layout = layout, counts = counts, labelled = r$labelled,
       warnings = warn, width = as.numeric(p$width), height = as.numeric(p$height), params = p)
}

save_pca <- function(res, path, dpi = 300) {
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
  opt <- list(template = "pca_11267", out = "pca.pdf", dpi = "300", demo = FALSE, scale_features = FALSE)
  i <- 1L
  while (i <= length(args)) {
    a <- sub("^--", "", args[i])
    if (a == "demo") { opt$demo <- TRUE; i <- i + 1L; next }
    if (a == "scale-features") { opt$scale_features <- TRUE; i <- i + 1L; next }
    if (a == "list") { print(pca_templates(), row.names = FALSE); quit(status = 0) }
    if (a == "output") a <- "out"
    opt[[gsub("-", "_", a)]] <- args[i + 1L]; i <- i + 2L
  }
  if (is.null(opt$input)) stop("--input is required")
  params <- if (!is.null(opt$params)) jsonlite::fromJSON(if (file.exists(opt$params)) paste(readLines(opt$params, warn = FALSE), collapse = "\n") else opt$params, simplifyVector = FALSE) else list()
  design <- list()
  if (!is.null(opt$n_samples)) design$n_samples <- as.integer(opt$n_samples)
  if (!is.null(opt$min_group_n)) design$min_group_n <- as.integer(opt$min_group_n)
  dat <- tryCatch(
    load_pca_data(
      opt$input,
      col_sample = opt$col_sample, col_pc1 = opt$col_pc1, col_pc2 = opt$col_pc2,
      col_group = opt$col_group, col_score = opt$col_score, col_shape = opt$col_shape, col_facet = opt$col_facet,
      scale_features = isTRUE(opt$scale_features),
      design = if (length(design)) design else NULL
    ),
    error = function(e) { message(conditionMessage(e)); quit(status = 2) }
  )
  for (w in dat$diag$warnings) message("WARNING: ", w)
  res <- plot_pca(dat$data, opt$template, params, demo = isTRUE(opt$demo))
  for (w in res$warnings) message("WARNING: ", w)
  save_pca(res, opt$out, dpi = as.integer(opt$dpi))
  message("wrote ", opt$out, " n_samples=", res$counts$n_samples, " n_groups=", res$counts$n_groups)
  tryCatch({
    launcher <- file.path(dirname(SKILL_DIR), "shiny_launcher.py")
    if (file.exists(launcher) && Sys.getenv("PLOTTIE_INTERNAL_RENDER") != "1") {
      system2("python3", c(launcher, "--notify", "--skill", basename(SKILL_DIR), "--template", opt$template,
                           "--input", if (!is.null(opt$input)) opt$input else "", "--out", opt$out),
              stdout = FALSE, stderr = FALSE, wait = FALSE)
    }
  }, error = function(e) NULL)
}
