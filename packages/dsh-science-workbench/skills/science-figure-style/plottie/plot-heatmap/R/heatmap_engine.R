#!/usr/bin/env Rscript
# =============================================================================
# ds-science publication heatmap engine (R / ggplot2 + patchwork) — spec v2.0.0
# -----------------------------------------------------------------------------
# Single source of truth: ../spec/templates.json + ../spec/column_aliases.json
# (shared 1:1 with ../python/heatmap_engine.py).
# =============================================================================
invisible(suppressWarnings(Sys.setlocale("LC_CTYPE", "en_US.UTF-8")))

suppressWarnings(suppressPackageStartupMessages({
  library(ggplot2)
  library(ggtext)
  library(jsonlite)
  library(patchwork)
  library(scales)
}))

.hm_find_dir <- function() {
  o <- getOption("heatmap.skill_dir")
  if (!is.null(o)) return(o)
  e <- Sys.getenv("HEATMAP_SKILL_DIR")
  if (nzchar(e)) return(e)
  for (i in rev(seq_len(sys.nframe()))) {
    of <- sys.frame(i)$ofile
    if (!is.null(of)) return(normalizePath(file.path(dirname(of), ".."), mustWork = FALSE))
  }
  f <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
  if (length(f)) return(normalizePath(file.path(dirname(f[1]), ".."), mustWork = FALSE))
  getwd()
}
.HM_DIR <- .hm_find_dir()
.HEATMAP_SPEC <- NULL
.HEATMAP_ALIASES <- NULL

heatmap_spec <- function() {
  if (is.null(.HEATMAP_SPEC)) .HEATMAP_SPEC <<- jsonlite::fromJSON(file.path(.HM_DIR, "spec", "templates.json"), simplifyVector = FALSE)
  .HEATMAP_SPEC
}
heatmap_aliases <- function() {
  if (is.null(.HEATMAP_ALIASES)) .HEATMAP_ALIASES <<- jsonlite::fromJSON(file.path(.HM_DIR, "spec", "column_aliases.json"), simplifyVector = FALSE)
  .HEATMAP_ALIASES
}

`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a
.PT <- ggplot2::.pt
.size_pt <- function(d) d / (0.75 * .PT)
.lw <- function(pt) pt / (.PT * 0.75)
.ts <- function(pt) pt / .PT

heatmap_templates <- function() {
  tt <- heatmap_spec()$templates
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
  for (t in heatmap_spec()$templates) {
    if (identical(id, t$id) || id %in% unlist(t$legacy_ids)) return(t$id)
  }
  stop(sprintf("未知模板 / unknown template: '%s'", id))
}

get_template <- function(id) {
  id <- resolve_template_id(id)
  Filter(function(t) t$id == id, heatmap_spec()$templates)[[1]]
}

.text_keys <- c("title", "xlab", "ylab", "legend_title", "size_legend_title")
resolve_params <- function(id, params = NULL, demo = FALSE) {
  tpl <- get_template(id)
  p <- heatmap_spec()$defaults
  for (k in names(tpl$style)) p[k] <- list(tpl$style[[k]])
  if (demo && !is.null(tpl$demo_overrides)) {
    for (k in names(tpl$demo_overrides)) p[k] <- list(tpl$demo_overrides[[k]])
  }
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
  if (!is.null(params) && any(c("col_low", "col_mid", "col_high") %in% names(params)) && !("palette_hex" %in% names(params))) {
    p$palette_hex <- list(p$col_low, p$col_mid, p$col_high)
  }
  p
}

# -----------------------------------------------------------------------------
# DataContract loader (Format A Wide Matrix & Format B Tidy Long Table)
# -----------------------------------------------------------------------------
.hm_norm <- function(s) gsub("[^a-z0-9]", "", tolower(as.character(s %||% "")))
.hm_is_num <- function(v) {
  x <- suppressWarnings(as.numeric(v))
  !is.na(x) & is.finite(x)
}

.hm_read_table <- function(source) {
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

.hm_match_exact <- function(headers, aliases, exclude) {
  cand <- setdiff(headers, exclude)
  nm <- .hm_norm(cand)
  for (a in unlist(aliases)) {
    hit <- which(nm == .hm_norm(a))
    if (length(hit)) return(cand[hit[1]])
  }
  NULL
}

design_guardrail <- function(design = NULL, n_cols = NULL, scale = "none") {
  msgs <- character(0)
  level <- "ok"
  if (identical(tolower(as.character(scale %||% "none")), "row") && !is.null(n_cols) && n_cols < 3) {
    level <- "caution"
    msgs <- c(msgs, sprintf("⚠️ 行方向 Z-score 标准化 (scale='row') 在列数 < 3（当前仅 %d 列）时会退化为 ±0.707 或 ±1，完全丢失差异幅度信息；建议改用 scale='none' 直接展示原始表达量或 log2FC。", as.integer(n_cols)))
  }
  if (!is.null(design) && length(design)) {
    n1 <- suppressWarnings(as.integer(design$n_group1 %||% 0))
    n2 <- suppressWarnings(as.integer(design$n_group2 %||% 0))
    if (!is.na(n1) && !is.na(n2) && n1 > 0 && n2 > 0) {
      n <- min(n1, n2)
      if (n < 2) {
        level <- "block"
        msgs <- c(msgs, sprintf("⛔ 设计为 %d vs %d，无生物学重复：组内方差无法估计，热图单元格显著性星号 (* / **) 在统计上不成立。", n1, n2))
      } else if (n < 3) {
        if (!identical(level, "block")) level <- "caution"
        msgs <- c(msgs, sprintf("⚠️ 设计为 %d vs %d：每组仅 2 个生物学重复，统计功效较低，请在图注中注明样本量。", n1, n2))
      } else if (isTRUE(design$paired)) {
        msgs <- c(msgs, "配对设计：请确认上游检验或相关性模型已纳入配对协变量。")
      }
    }
  } else if (identical(level, "ok")) {
    level <- "unknown"
  }
  list(level = level, messages = msgs)
}

.hm_pval_to_stars <- function(val_vec, is_pval_col) {
  s <- trimws(as.character(val_vec %||% ""))
  s[toupper(s) == "NA"] <- ""
  if (!isTRUE(is_pval_col)) return(s)
  vapply(s, function(x) {
    if (!nzchar(x) || !.hm_is_num(x)) return(x)
    pv <- as.numeric(x)
    if (pv >= 0 && pv <= 1) {
      if (pv < 0.001) return("***")
      if (pv < 0.01) return("**")
      if (pv < 0.05) return("*")
      return("")
    }
    x
  }, "")
}

apply_scaling_df <- function(df, row_order = NULL, col_order = NULL, scale = "none") {
  mode <- tolower(as.character(scale %||% "none"))
  if (is.null(df$raw_value)) df$raw_value <- df$value
  if (!(mode %in% c("row", "col"))) return(list(data = df, warnings = character(0)))
  row_order <- row_order %||% unique(df$row_id)
  col_order <- col_order %||% unique(df$col_id)
  R <- length(row_order); C <- length(col_order)
  mat <- matrix(NA_real_, nrow = R, ncol = C, dimnames = list(row_order, col_order))
  ri <- match(df$row_id, row_order)
  ci <- match(df$col_id, col_order)
  mat[cbind(ri, ci)] <- df$raw_value
  warns <- character(0)
  zero_ids <- character(0)
  if (mode == "row") {
    for (i in seq_len(R)) {
      v <- mat[i, ]
      ok <- !is.na(v)
      if (sum(ok) < 2) {
        mat[i, ok] <- 0.0
        zero_ids <- c(zero_ids, row_order[i])
      } else {
        s <- stats::sd(v[ok])
        if (is.na(s) || s <= 1e-12) {
          mat[i, ok] <- 0.0
          zero_ids <- c(zero_ids, row_order[i])
        } else {
          mat[i, ok] <- (v[ok] - mean(v[ok])) / s
        }
      }
    }
    if (length(zero_ids)) {
      warns <- c(warns, sprintf("检测到 %d 行方差为 0（如 %s），行 Z-score 已安全置为 0.0（避免产生 NaN）。",
                                length(zero_ids), paste(utils::head(zero_ids, 3), collapse = ", ")))
    }
  } else if (mode == "col") {
    for (j in seq_len(C)) {
      v <- mat[, j]
      ok <- !is.na(v)
      if (sum(ok) < 2) {
        mat[ok, j] <- 0.0
        zero_ids <- c(zero_ids, col_order[j])
      } else {
        s <- stats::sd(v[ok])
        if (is.na(s) || s <= 1e-12) {
          mat[ok, j] <- 0.0
          zero_ids <- c(zero_ids, col_order[j])
        } else {
          mat[ok, j] <- (v[ok] - mean(v[ok])) / s
        }
      }
    }
    if (length(zero_ids)) {
      warns <- c(warns, sprintf("检测到 %d 列方差为 0（如 %s），列 Z-score 已安全置为 0.0（避免产生 NaN）。",
                                length(zero_ids), paste(utils::head(zero_ids, 3), collapse = ", ")))
    }
  }
  scaled_vals <- mat[cbind(ri, ci)]
  scaled_vals[is.na(scaled_vals)] <- 0.0
  df$value <- as.numeric(scaled_vals)
  list(data = df, warnings = warns)
}

load_heatmap_data <- function(source, col_row = NULL, col_col = NULL, col_value = NULL, col_size = NULL,
                              col_sig = NULL, col_row_group = NULL, col_col_group = NULL,
                              scale = "none", design = NULL) {
  tb <- .hm_read_table(source)
  headers <- tb$headers; body <- tb$body
  if (!nrow(body)) stop(sprintf("DataContractError: 输入表没有数据行。当前表头：%s", paste(headers, collapse = ", ")))
  al <- heatmap_aliases()
  for (nm in c("col_row", "col_col", "col_value", "col_size", "col_sig", "col_row_group", "col_col_group")) {
    v <- get(nm)
    if (!is.null(v) && nzchar(v) && !(v %in% headers)) {
      stop(sprintf("DataContractError: %s='%s' 不在表头中。可用列：%s", nm, v, paste(headers, collapse = ", ")))
    }
  }
  used <- character(0)
  warnings <- character(0)

  cand_row <- if (!is.null(col_row) && nzchar(col_row)) col_row else .hm_match_exact(headers, al$row_id, character(0))
  cand_col <- if (!is.null(col_col) && nzchar(col_col)) col_col else .hm_match_exact(headers, al$col_id, cand_row %||% character(0))
  cand_val <- if (!is.null(col_value) && nzchar(col_value)) col_value else .hm_match_exact(headers, al$value, c(cand_row, cand_col))

  is_long <- (!is.null(col_col) && nzchar(col_col)) || (!is.null(col_value) && nzchar(col_value)) || (!is.null(cand_col) && !is.null(cand_val))

  col_vec <- function(df_sub, name) {
    if (is.null(name)) return(rep("", nrow(df_sub)))
    i <- which(headers == name)[1]
    if (is.na(i) || i > ncol(df_sub)) return(rep("", nrow(df_sub)))
    trimws(as.character(df_sub[[i]]))
  }

  if (is_long) {
    if (is.null(cand_row)) {
      if ("" %in% headers) cand_row <- "" else {
        cand_row <- headers[1]
        warnings <- c(warnings, sprintf("长表未匹配到标准 row_id 列名，已使用首列 '%s' 作为行标识。", cand_row))
      }
    }
    if (is.null(cand_col)) stop(sprintf("DataContractError: 长表模式缺少列标识 (col_id / sample / condition / cluster)。当前表头：%s", paste(headers, collapse = ", ")))
    if (is.null(cand_val)) stop(sprintf("DataContractError: 长表模式缺少数值列 (value / zscore / log2FC / cor)。当前表头：%s", paste(headers, collapse = ", ")))
    used <- c(cand_row, cand_col, cand_val)

    c_size <- if (!is.null(col_size) && nzchar(col_size)) col_size else .hm_match_exact(headers, al$optional$size, used)
    if (!is.null(c_size)) used <- c(used, c_size)
    c_sig <- if (!is.null(col_sig) && nzchar(col_sig)) col_sig else .hm_match_exact(headers, al$optional$sig_label, used)
    if (!is.null(c_sig)) used <- c(used, c_sig)
    c_rg <- if (!is.null(col_row_group) && nzchar(col_row_group)) col_row_group else .hm_match_exact(headers, al$optional$row_group, used)
    if (!is.null(c_rg)) used <- c(used, c_rg)
    c_cg <- if (!is.null(col_col_group) && nzchar(col_col_group)) col_col_group else .hm_match_exact(headers, al$optional$col_group, used)
    if (!is.null(c_cg)) used <- c(used, c_cg)
    c_rl <- .hm_match_exact(headers, al$optional$right_label, used)
    if (!is.null(c_rl)) used <- c(used, c_rl)
    c_geom <- .hm_match_exact(headers, al$optional$cell_geom, used)

    rids <- col_vec(body, cand_row)
    rids[!nzchar(rids)] <- paste0("Row_", which(!nzchar(rids)))
    cids <- col_vec(body, cand_col)
    vs_raw <- col_vec(body, cand_val)
    ok <- nzchar(cids) & .hm_is_num(vs_raw)
    if (!any(ok)) stop(sprintf("DataContractError: 长表列中没有有效数值行。当前表头：%s", paste(headers, collapse = ", ")))
    if (sum(!ok) > 0) warnings <- c(warnings, sprintf("长表已跳过 %d 行缺失或非数值记录，保留 %d 个有效单元格。", sum(!ok), sum(ok)))

    is_pval_sig <- !is.null(c_sig) && (.hm_norm(c_sig) %in% .hm_norm(unlist(al$p_value_columns)))
    sz_num <- suppressWarnings(as.numeric(col_vec(body, c_size)[ok]))
    df <- data.frame(
      row_id = rids[ok],
      col_id = cids[ok],
      value = as.numeric(vs_raw[ok]),
      raw_value = as.numeric(vs_raw[ok]),
      size = sz_num,
      sig_label = if (!is.null(c_sig)) .hm_pval_to_stars(col_vec(body, c_sig)[ok], is_pval_sig) else "",
      row_group = col_vec(body, c_rg)[ok],
      col_group = col_vec(body, c_cg)[ok],
      right_label = col_vec(body, c_rl)[ok],
      cell_geom = if (!is.null(c_geom)) col_vec(body, c_geom)[ok] else "tile",
      col_callout = "",
      stringsAsFactors = FALSE
    )
    row_order <- unique(df$row_id)
    col_order <- unique(df$col_id)
    mapped_columns <- list(format = "long", row_id = cand_row, col_id = cand_col, value = cand_val)
    opt_cols <- Filter(Negate(is.null), list(size = c_size, sig_label = c_sig, row_group = c_rg, col_group = c_cg, right_label = c_rl, cell_geom = c_geom))
  } else {
    # Format A: Wide Matrix
    if (is.null(cand_row)) {
      if ("" %in% headers) cand_row <- "" else {
        for (h in headers) {
          v <- col_vec(body[seq_len(min(50, nrow(body))), , drop = FALSE], h)
          v <- v[nzchar(v)]
          if (length(v) && sum(.hm_is_num(v)) < 0.5 * length(v)) { cand_row <- h; break }
        }
      }
    }
    if (is.null(cand_row)) cand_row <- headers[1]
    used <- c(used, cand_row)
    c_rg <- if (!is.null(col_row_group) && nzchar(col_row_group)) col_row_group else .hm_match_exact(headers, al$optional$row_group, used)
    if (!is.null(c_rg)) used <- c(used, c_rg)
    c_rl <- .hm_match_exact(headers, al$optional$right_label, used)
    if (!is.null(c_rl)) used <- c(used, c_rl)

    cg_keys <- .hm_norm(unlist(al$wide_meta_row_keys$col_group))
    cc_keys <- .hm_norm(unlist(al$wide_meta_row_keys$col_callout))
    first_col <- col_vec(body, cand_row)
    is_cg_row <- (.hm_norm(first_col) %in% cg_keys) | startsWith(first_col, "#col_group")
    is_cc_row <- (.hm_norm(first_col) %in% cc_keys) | startsWith(first_col, "#col_callout")
    data_rows <- body[!(is_cg_row | is_cc_row), , drop = FALSE]
    if (!nrow(data_rows)) stop(sprintf("DataContractError: 宽表除去元数据行后没有有效数据行。当前表头：%s", paste(headers, collapse = ", ")))

    meta_cg <- list(); meta_cc <- list()
    if (any(is_cg_row)) {
      r_cg <- body[which(is_cg_row)[1], , drop = FALSE]
      for (h in setdiff(headers, used)) meta_cg[[h]] <- col_vec(r_cg, h)
    }
    if (any(is_cc_row)) {
      r_cc <- body[which(is_cc_row)[1], , drop = FALSE]
      for (h in setdiff(headers, used)) meta_cc[[h]] <- col_vec(r_cc, h)
    }

    val_cols <- character(0)
    for (h in headers) {
      if (h %in% used || !nzchar(h)) next
      v <- col_vec(data_rows[seq_len(min(60, nrow(data_rows))), , drop = FALSE], h)
      v <- v[nzchar(v) & toupper(v) != "NA"]
      if (length(v) && sum(.hm_is_num(v)) >= 0.6 * length(v)) val_cols <- c(val_cols, h)
    }
    if (length(val_cols) < 2) {
      stop(sprintf("DataContractError: 无法将该表识别为有效的热图数据（找不到足够的数值样本列或长表值列；当前识别到的数值列仅有 [%s]）。当前表头：%s",
                   paste(val_cols, collapse = ", "), paste(headers, collapse = ", ")))
    }

    rids <- col_vec(data_rows, cand_row)
    rids[!nzchar(rids)] <- paste0("Row_", which(!nzchar(rids)))
    if (any(duplicated(rids))) rids <- make.unique(rids, sep = "_")
    rgs <- if (!is.null(c_rg)) col_vec(data_rows, c_rg) else rep("", nrow(data_rows))
    rls <- if (!is.null(c_rl)) col_vec(data_rows, c_rl) else rep("", nrow(data_rows))

    chunks <- lapply(val_cols, function(cid) {
      vs <- suppressWarnings(as.numeric(col_vec(data_rows, cid)))
      data.frame(
        row_id = rids,
        col_id = cid,
        value = vs,
        raw_value = vs,
        size = NA_real_,
        sig_label = "",
        row_group = rgs,
        col_group = meta_cg[[cid]] %||% "",
        right_label = rls,
        cell_geom = "tile",
        col_callout = meta_cc[[cid]] %||% "",
        stringsAsFactors = FALSE
      )
    })
    df <- do.call(rbind, chunks)
    df <- df[!is.na(df$value) & is.finite(df$value), , drop = FALSE]
    row_order <- rids[rids %in% df$row_id]
    col_order <- val_cols
    mapped_columns <- list(format = "wide", row_id = cand_row, value_columns = val_cols)
    opt_cols <- Filter(Negate(is.null), list(row_group = c_rg, right_label = c_rl))
  }

  sc_res <- apply_scaling_df(df, row_order, col_order, scale = scale)
  df <- sc_res$data
  warnings <- c(warnings, sc_res$warnings)
  guard <- design_guardrail(design, n_cols = length(col_order), scale = scale)
  warnings <- c(warnings, guard$messages)

  diag <- list(
    input_format = mapped_columns$format,
    n_input_rows = nrow(body),
    n_rows = length(row_order),
    n_cols = length(col_order),
    n_cells = nrow(df),
    row_order = row_order,
    col_order = col_order,
    mapped_columns = mapped_columns,
    optional_columns = opt_cols,
    available_columns = headers,
    warnings = warnings,
    guardrail = guard$level
  )
  list(data = df, diag = diag)
}

# -----------------------------------------------------------------------------
# Matrix preparation, clustering & markup helpers
# -----------------------------------------------------------------------------
.hm_html <- function(text, bold = FALSE, italic = FALSE) {
  if (is.null(text) || !nzchar(text)) return("")
  s <- as.character(text)
  s <- gsub("\\*([^*]+)\\*", "<i>\\1</i>", s)
  s <- gsub("_\\{([^}]*)\\}", "<sub>\\1</sub>", s)
  s <- gsub("\\^\\{([^}]*)\\}", "<sup>\\1</sup>", s)
  s <- gsub("\n", "<br>", s, fixed = TRUE)
  if (italic) s <- paste0("<i>", s, "</i>")
  if (bold) s <- paste0("<b>", s, "</b>")
  s
}

.hm_prepare <- function(df, p) {
  row_order <- unique(df$row_id)
  col_order <- unique(df$col_id)
  warnings <- character(0)
  sc_mode <- tolower(as.character(p$scale %||% "none"))
  if (sc_mode %in% c("row", "col")) {
    sc_res <- apply_scaling_df(df, row_order, col_order, scale = sc_mode)
    df <- sc_res$data
    warnings <- c(warnings, sc_res$warnings)
    g <- design_guardrail(NULL, n_cols = length(col_order), scale = sc_mode)
    warnings <- c(warnings, g$messages)
  }

  R <- length(row_order); C <- length(col_order)
  mat <- matrix(0.0, nrow = R, ncol = C, dimnames = list(row_order, col_order))
  ri <- match(df$row_id, row_order)
  ci <- match(df$col_id, col_order)
  mat[cbind(ri, ci)] <- df$value

  rgs <- vapply(row_order, function(r) df$row_group[match(r, df$row_id)] %||% "", "")
  cgs <- vapply(col_order, function(c) df$col_group[match(c, df$col_id)] %||% "", "")

  if (isTRUE(p$cluster_rows) && R > 2) {
    if (any(nzchar(rgs))) {
      ord <- unlist(lapply(unique(rgs), function(g) {
        idx <- which(rgs == g)
        if (length(idx) > 2) idx[stats::hclust(stats::dist(mat[idx, , drop = FALSE]), method = "average")$order] else idx
      }))
    } else {
      ord <- stats::hclust(stats::dist(mat), method = "average")$order
    }
    row_order <- row_order[ord]
  }
  if (isTRUE(p$cluster_cols) && C > 2) {
    if (any(nzchar(cgs))) {
      ord <- unlist(lapply(unique(cgs), function(g) {
        idx <- which(cgs == g)
        if (length(idx) > 2) idx[stats::hclust(stats::dist(t(mat[, idx, drop = FALSE])), method = "average")$order] else idx
      }))
    } else {
      ord <- stats::hclust(stats::dist(t(mat)), method = "average")$order
    }
    col_order <- col_order[ord]
  }

  vmin <- p$vmin; vmax <- p$vmax
  if (is.null(vmin) || is.null(vmax)) {
    lo <- min(df$value, na.rm = TRUE); hi <- max(df$value, na.rm = TRUE)
    if (lo < 0 && hi > 0) {
      m <- max(abs(lo), abs(hi))
      vmin <- as.numeric(vmin %||% -m); vmax <- as.numeric(vmax %||% m)
    } else {
      vmin <- as.numeric(vmin %||% lo); vmax <- as.numeric(vmax %||% ifelse(hi > lo, hi, lo + 1))
    }
  } else {
    vmin <- as.numeric(vmin); vmax <- as.numeric(vmax)
  }

  df$x <- match(df$col_id, col_order)
  df$y <- length(row_order) - match(df$row_id, row_order) + 1
  df$val_clamped <- pmin(pmax(df$value, vmin), vmax)
  list(df = df, row_order = row_order, col_order = col_order, vmin = vmin, vmax = vmax, warnings = warnings)
}

.hm_layout_ok <- function(df, p) {
  for (req in unlist(p$requires)) {
    if (identical(req, "size") && all(is.na(df$size))) return("该模板的点阵版式需要 size 列（如表达细胞比例 pct_exp）")
    if (identical(req, "row_group") && length(unique(df$row_group[nzchar(df$row_group)])) < 2) return("该模板的分块版式需要 row_group 列（至少 2 个行分组）")
    if (identical(req, "col_group") && length(unique(df$col_group[nzchar(df$col_group)])) < 2) return("该模板需要 col_group 列（至少 2 个列分组）")
  }
  ""
}

# -----------------------------------------------------------------------------
# Renderers for the 10 reference figure Templates
# -----------------------------------------------------------------------------
.hm_tile <- function(prep, p) {
  d <- prep$df; ro <- prep$row_order; co <- prep$col_order
  R <- length(ro); C <- length(co)
  pal <- unlist(p$palette_hex)
  bcol <- if (identical(tolower(as.character(p$cell_border_color %||% "none")), "none")) NA else p$cell_border_color
  bw <- .lw(as.numeric(p$cell_border_width %||% 0.5))

  g <- ggplot(d, aes(x = x, y = y, fill = val_clamped)) +
    geom_tile(colour = bcol, linewidth = if (is.na(bcol)) 0 else bw) +
    scale_fill_gradientn(colours = pal, limits = c(prep$vmin, prep$vmax), oob = scales::squish,
                         name = p$legend_title %||% "") +
    scale_x_continuous(breaks = if (isTRUE(p$show_col_names)) seq_len(C) else NULL,
                       labels = if (isTRUE(p$show_col_names)) co else NULL, expand = c(0, 0)) +
    scale_y_continuous(breaks = if (isTRUE(p$show_row_names)) seq_len(R) else NULL,
                       labels = if (isTRUE(p$show_row_names)) rev(ro) else NULL, expand = c(0, 0)) +
    coord_cartesian(clip = "off") +
    theme_minimal(base_family = p$font_family %||% "Arial") +
    theme(
      panel.grid = element_blank(),
      axis.title = element_blank(),
      axis.text.y = element_text(size = as.numeric(p$row_label_size %||% 8), face = if (isTRUE(p$row_italic)) "italic" else "plain", colour = "#111111"),
      axis.text.x = element_text(size = as.numeric(p$col_label_size %||% 7.2), angle = as.numeric(p$col_names_angle %||% 45), hjust = 1, vjust = 1, colour = "#111111"),
      legend.title = element_text(size = as.numeric(p$legend_size %||% 7.5), hjust = 0.5),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 7.5)),
      legend.key.height = unit(0.42, "in"),
      legend.key.width = unit(0.11, "in"),
      plot.margin = margin(10, 14, 10, 10)
    )
  if (isTRUE(p$show_cell_text) && any(nzchar(d$sig_label))) {
    g <- g + geom_text(data = d[nzchar(d$sig_label), ], aes(label = sig_label),
                       size = .ts(as.numeric(p$cell_text_size %||% 7.5)), colour = p$cell_text_color %||% "#111111")
  }
  if (nzchar(p$title %||% "")) {
    g <- g + labs(title = p$title) + theme(plot.title = element_text(size = as.numeric(p$title_size %||% 9.5), hjust = 0.5))
  }
  g
}

.hm_annotated_tile <- function(prep, p) {
  d <- prep$df; ro <- prep$row_order; co <- prep$col_order
  R <- length(ro); C <- length(co)
  pal <- unlist(p$palette_hex)
  cgs <- vapply(co, function(c) d$col_group[match(c, d$col_id)] %||% "", "")
  gpal <- unlist(p$top_group_palette)

  g <- ggplot(d, aes(x = x, y = y, fill = val_clamped)) +
    geom_tile(colour = NA) +
    annotate("rect", xmin = 0.5, xmax = C + 0.5, ymin = 0.5, ymax = R + 0.5, fill = NA, colour = "#111111", linewidth = .lw(0.9)) +
    scale_fill_gradientn(colours = pal, limits = c(prep$vmin, prep$vmax), oob = scales::squish, name = "") +
    scale_x_continuous(breaks = NULL, expand = c(0, 0)) +
    scale_y_continuous(breaks = seq_len(R), labels = rev(ro), expand = c(0, 0)) +
    coord_cartesian(xlim = c(0.5, C + 0.5), ylim = c(0.5, R + 0.5), clip = "off") +
    theme_void(base_family = p$font_family %||% "Arial") +
    theme(
      axis.text.y = element_text(size = as.numeric(p$row_label_size %||% 9.8), face = "italic", hjust = 1, margin = margin(r = 5), colour = "#111111"),
      legend.position = "right",
      legend.text = element_text(size = as.numeric(p$legend_size %||% 7.5)),
      legend.key.height = unit(0.32, "in"),
      legend.key.width = unit(0.14, "in"),
      plot.margin = margin(36, 12, 10, 14)
    )
  if (any(nzchar(cgs))) {
    for (j in seq_len(C)) {
      cg <- cgs[j]
      if (nzchar(cg)) {
        col_b <- if (cg %in% names(gpal)) gpal[[cg]] else "#8ECAE6"
        g <- g + annotate("rect", xmin = j - 0.5, xmax = j + 0.5, ymin = R + 0.65, ymax = R + 0.88, fill = col_b, colour = NA)
      }
    }
    for (ug in unique(cgs[nzchar(cgs)])) {
      js <- which(cgs == ug)
      g <- g + annotate("text", x = mean(js), y = R + 1.12, label = ug, size = .ts(as.numeric(p$col_label_size %||% 10.5)), family = p$font_family %||% "Arial")
    }
  }
  g
}

.hm_split_blocks <- function(prep, p) {
  d <- prep$df; ro <- prep$row_order; co <- prep$col_order
  C <- length(co)
  pal <- unlist(p$palette_hex)
  gpal <- unlist(p$top_group_palette)
  cgs <- vapply(co, function(c) d$col_group[match(c, d$col_id)] %||% "", "")
  b_ord <- unlist(p$block_order) %||% unique(d$row_group[nzchar(d$row_group)])

  plist <- list()
  for (bi in seq_along(b_ord)) {
    bname <- b_ord[bi]
    sub <- d[d$row_group == bname, , drop = FALSE]
    sub_ro <- unique(sub$row_id)
    nb <- length(sub_ro)
    sub$yb <- nb - match(sub$row_id, sub_ro) + 1
    gb <- ggplot(sub, aes(x = x, y = yb, fill = val_clamped)) +
      geom_tile(colour = "#1A1A1A", linewidth = .lw(0.15)) +
      scale_fill_gradientn(colours = pal, limits = c(prep$vmin, prep$vmax), oob = scales::squish, name = "") +
      coord_cartesian(xlim = c(0.5, C + 0.5), ylim = c(0.5, nb + 0.5), expand = FALSE, clip = "off") +
      labs(y = bname) +
      theme_void(base_family = p$font_family %||% "Arial") +
      theme(
        axis.title.y = element_text(angle = 90, size = as.numeric(p$row_label_size %||% 10), vjust = 0.5, margin = margin(r = 6)),
        legend.position = if (bi == length(b_ord)) "bottom" else "none",
        legend.key.width = unit(0.32, "in"),
        legend.key.height = unit(0.12, "in"),
        legend.text = element_text(size = as.numeric(p$legend_size %||% 9.5)),
        plot.margin = margin(if (bi == 1) 24 else 10, 6, 4, 8)
      )
    for (j in seq_len(C)) {
      cg <- cgs[j]
      if (nzchar(cg)) {
        col_b <- if (cg %in% names(gpal)) gpal[[cg]] else "#8ECAE6"
        gb <- gb + annotate("rect", xmin = j - 0.5, xmax = j + 0.5, ymin = nb + 0.7, ymax = nb + 1.35, fill = col_b, colour = NA)
      }
    }
    if (bi == 1) {
      for (ug in unique(cgs[nzchar(cgs)])) {
        js <- which(cgs == ug)
        gb <- gb + annotate("text", x = mean(js), y = nb + 2.5, label = ug, size = .ts(as.numeric(p$col_label_size %||% 10)), family = p$font_family %||% "Arial")
      }
    }
    plist[[bi]] <- gb
  }
  patchwork::wrap_plots(plist, ncol = 1)
}

.hm_dot_matrix <- function(prep, p) {
  d <- prep$df; ro <- prep$row_order; co <- prep$col_order
  R <- length(ro); C <- length(co)
  pal <- unlist(p$palette_hex)
  smax <- max(c(d$size, 75), na.rm = TRUE)
  dmin <- as.numeric(p$dot_min_size %||% 1.4); dmax <- as.numeric(p$dot_max_size %||% 8.6)
  d$sz <- ifelse(is.na(d$size), 20, d$size)
  d$diam <- dmin + (dmax - dmin) * sqrt(pmax(d$sz, 0) / smax)

  g <- ggplot(d, aes(x = x, y = y)) +
    geom_point(aes(size = .size_pt(diam), colour = val_clamped), shape = 16) +
    scale_size_identity() +
    scale_colour_gradientn(colours = pal, limits = c(prep$vmin, prep$vmax), oob = scales::squish, name = p$legend_title %||% "Avg. exp.") +
    scale_x_continuous(breaks = seq_len(C), labels = gsub("\\^\\{([^}]*)\\}", "\\1", co), expand = c(0.02, 0.02)) +
    scale_y_continuous(breaks = seq_len(R), labels = rev(ro), expand = c(0.02, 0.02)) +
    coord_cartesian(xlim = c(0.5, C + 0.5), ylim = c(0.5, R + 0.5), clip = "off") +
    theme_classic(base_family = p$font_family %||% "Arial") +
    theme(
      axis.title = element_blank(),
      axis.text.y = element_text(size = as.numeric(p$row_label_size %||% 7.2), colour = "#111111"),
      axis.text.x = element_text(size = as.numeric(p$col_label_size %||% 7.0), angle = 90, hjust = 1, vjust = 0.5, colour = "#3A6899"),
      legend.title = element_text(size = as.numeric(p$legend_size %||% 7.8)),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 7.8)),
      plot.margin = margin(10, 16, 48, 28)
    )

  rgs <- vapply(ro, function(r) d$row_group[match(r, d$row_id)] %||% "", "")
  for (bx in p$dashed_row_boxes %||% list()) {
    idxs <- which(rgs == bx$group)
    if (!length(idxs)) next
    y0 <- R - max(idxs) + 0.52; y1 <- R - min(idxs) + 1.48
    g <- g + annotate("rect", xmin = -3.2, xmax = C + 0.45, ymin = y0, ymax = y1, fill = NA, colour = "#111111", linetype = "dashed", linewidth = .lw(0.8)) +
      annotate("text", x = -3.7, y = (y0 + y1) / 2, label = bx$label, angle = 90, colour = bx$color %||% "#333333",
               size = .ts(as.numeric(p$row_label_size %||% 7.2) * 1.15), family = p$font_family %||% "Arial")
  }
  cgs <- vapply(co, function(c) d$col_group[match(c, d$col_id)] %||% "", "")
  for (brk in p$bottom_col_brackets %||% list()) {
    idxs <- which(cgs == brk$group)
    if (!length(idxs)) next
    c0 <- min(idxs) - 0.35; c1 <- max(idxs) + 0.35
    g <- g + annotate("segment", x = c0, xend = c1, y = -5.5, yend = -5.5, colour = "#666666", linewidth = .lw(0.9)) +
      annotate("text", x = (c0 + c1) / 2, y = -6.6, label = brk$label, size = .ts(8.2), family = p$font_family %||% "Arial")
  }
  g
}

.hm_faceted_time <- function(prep, p) {
  d <- prep$df; co <- prep$col_order; C <- length(co)
  pal <- unlist(p$palette_hex)
  uniq_g <- unique(d$row_group[nzchar(d$row_group)])
  plist <- list()
  for (gi in seq_along(uniq_g)) {
    g_raw <- uniq_g[gi]
    parts <- strsplit(g_raw, "|", fixed = TRUE)[[1]]
    g_title <- parts[1]
    sub <- d[d$row_group == g_raw, , drop = FALSE]
    sub_ro <- unique(sub$row_id); nb <- length(sub_ro)
    g_sub <- if (length(parts) > 1) parts[2] else paste(nb, "accessions")
    sub$yb <- nb - match(sub$row_id, sub_ro) + 1

    m_df <- stats::aggregate(value ~ x, data = sub, FUN = mean)
    pk <- m_df$x[which.max(m_df$value)]; pky <- max(m_df$value)
    g_top <- ggplot(m_df, aes(x = x, y = value)) +
      geom_line(colour = "#111111", linewidth = .lw(1.0)) +
      geom_point(colour = "#111111", size = 1.4) +
      annotate("segment", x = pk, xend = pk, y = pky + 0.65, yend = pky + 0.14, colour = "#2C3E50",
               linewidth = .lw(0.9), arrow = arrow(length = unit(4, "pt"), type = "closed")) +
      annotate("text", x = 1.1, y = -1.25, label = g_title, hjust = 0, vjust = 0, size = .ts(8.8), family = p$font_family %||% "Arial") +
      scale_x_continuous(breaks = seq_len(C), labels = NULL, limits = c(0.5, C + 0.5), expand = c(0, 0)) +
      scale_y_continuous(breaks = c(-1, 0, 1), limits = c(-1.45, 1.75)) +
      theme_classic(base_family = p$font_family %||% "Arial") +
      theme(axis.title = element_blank(), axis.text.y = element_text(size = 8.0), plot.margin = margin(4, 6, 2, 6))

    g_bot <- ggplot(sub, aes(x = x, y = yb, fill = val_clamped)) +
      geom_tile() +
      scale_fill_stepsn(colours = pal, breaks = c(-0.75, -0.25, 0.25, 0.75), limits = c(-1.25, 1.25), name = p$legend_title %||% "Normalized\nFPKM") +
      scale_x_continuous(breaks = seq_len(C), labels = co, expand = c(0, 0)) +
      scale_y_continuous(breaks = NULL, expand = c(0, 0)) +
      labs(y = g_sub) +
      theme_bw(base_family = p$font_family %||% "Arial") +
      theme(
        panel.grid = element_blank(),
        axis.title.x = element_blank(),
        axis.title.y = element_text(size = 8.5, angle = 90),
        axis.text.x = element_text(size = 8.0, angle = 45, hjust = 1, vjust = 1),
        legend.position = if (gi == 1) "left" else "none",
        plot.margin = margin(2, 6, 6, 6)
      )
    plist[[gi]] <- g_top / g_bot + patchwork::plot_layout(heights = c(1, 1.65))
  }
  patchwork::wrap_plots(plist, ncol = length(plist)) +
    patchwork::plot_annotation(title = gsub("\\*", "", p$title %||% ""),
                               theme = theme(plot.title = element_text(hjust = 0.5, size = as.numeric(p$title_size %||% 10.5), family = p$font_family %||% "Arial")))
}

.hm_composite_cor <- function(prep, p) {
  d <- prep$df; ro <- prep$row_order; co <- prep$col_order
  R <- length(ro); C <- length(co)
  pal <- unlist(p$palette_hex)
  d$ri <- match(d$row_id, ro)
  d$ci <- match(d$col_id, co)

  # Separate tiles vs circles
  d_tile <- d[d$cell_geom == "tile", , drop = FALSE]
  d_circ <- d[d$cell_geom != "tile" & !(d$col_group == "KO_self" & d$ci > d$ri) & abs(d$value) > 0.05, , drop = FALSE]
  d_grid <- d[!(d$col_group == "KO_self" & d$ci > d$ri), , drop = FALSE]
  d_circ$diam <- 2.5 + 8.5 * sqrt(pmin(pmax(abs(d_circ$value), 0.12), 1.0))

  rls <- vapply(ro, function(r) d$right_label[match(r, d$row_id)] %||% "", "")
  rl_df <- data.frame(x = C + 0.7, y = rev(seq_len(R)), label = rls, stringsAsFactors = FALSE)

  ggplot() +
    geom_tile(data = d_grid, aes(x = x, y = y), fill = "white", colour = "#BDBDBD", linewidth = .lw(0.5)) +
    geom_tile(data = d_tile, aes(x = x, y = y, fill = val_clamped), colour = "#BDBDBD", linewidth = .lw(0.5)) +
    geom_point(data = d_circ, aes(x = x, y = y, size = .size_pt(diam), colour = val_clamped), shape = 16) +
    geom_text(data = d_tile[nzchar(d_tile$sig_label), ], aes(x = x, y = y, label = sig_label), size = .ts(10), fontface = "bold") +
    geom_text(data = rl_df, aes(x = x, y = y, label = label), hjust = 0, size = .ts(6.8), family = p$font_family %||% "Arial") +
    scale_size_identity() +
    scale_fill_gradientn(colours = pal, limits = c(-1, 1), name = p$legend_title %||% "Spearman r") +
    scale_colour_gradientn(colours = pal, limits = c(-1, 1), guide = "none") +
    scale_x_continuous(breaks = seq_len(C), labels = co, position = "top", limits = c(0.5, C + 11), expand = c(0, 0)) +
    scale_y_continuous(breaks = seq_len(R), labels = rev(ro), expand = c(0, 0)) +
    coord_cartesian(clip = "off") +
    theme_minimal(base_family = p$font_family %||% "Arial") +
    theme(
      panel.grid = element_blank(),
      axis.title = element_blank(),
      axis.text.x.top = element_text(angle = 90, hjust = 0, vjust = 0.5, size = 7.0, colour = "#111111"),
      axis.text.y = element_text(size = 6.8, colour = "#111111"),
      legend.position = "left",
      legend.title = element_text(size = 7.2, face = "bold"),
      legend.text = element_text(size = 6.8),
      plot.margin = margin(12, 16, 10, 8)
    )
}

.hm_dot_grouped <- function(prep, p) {
  d <- prep$df; ro <- prep$row_order; co <- prep$col_order
  R <- length(ro); C <- length(co)
  pal <- unlist(p$palette_hex)
  smax <- max(c(d$size, 100), na.rm = TRUE)
  dmin <- as.numeric(p$dot_min_size %||% 2.5); dmax <- as.numeric(p$dot_max_size %||% 14.5)
  d$sz <- ifelse(is.na(d$size), 50, d$size)
  d$diam <- dmin + (dmax - dmin) * sqrt(pmax(d$sz - 15, 2) / max(smax - 15, 1))
  disp_ro <- sub("^.*_", "", rev(ro))

  g <- ggplot(d, aes(x = x, y = y)) +
    geom_point(aes(size = .size_pt(diam), fill = val_clamped), shape = 21, colour = "#111111", stroke = .lw(0.9)) +
    scale_size_identity() +
    scale_fill_gradientn(colours = pal, limits = c(prep$vmin, prep$vmax), oob = scales::squish, name = p$legend_title %||% "Scaled expression") +
    scale_x_continuous(breaks = seq_len(C), labels = co, expand = c(0.05, 0.05)) +
    scale_y_continuous(breaks = seq_len(R), labels = disp_ro, expand = c(0.12, 0.12)) +
    labs(title = p$title %||% "Day 21") +
    theme_bw(base_family = p$font_family %||% "Arial") +
    theme(
      panel.grid = element_blank(),
      axis.title = element_blank(),
      plot.title = element_text(hjust = 0.5, size = as.numeric(p$title_size %||% 10.5)),
      axis.text.y = element_text(size = as.numeric(p$row_label_size %||% 9.5), colour = "#111111"),
      axis.text.x = element_text(size = as.numeric(p$col_label_size %||% 9.2), angle = 45, hjust = 1, vjust = 1, colour = "#111111"),
      legend.position = "bottom",
      legend.title = element_text(size = 8.2),
      legend.text = element_text(size = 7.8)
    )
  g
}

.hm_cor_stars <- function(prep, p) {
  d <- prep$df; ro <- prep$row_order; co <- prep$col_order
  R <- length(ro); C <- length(co)
  pal <- unlist(p$palette_hex)

  ggplot(d, aes(x = x, y = y, fill = val_clamped)) +
    geom_tile(colour = "#FFFFFF", linewidth = .lw(as.numeric(p$cell_border_width %||% 0.8))) +
    geom_text(data = d[nzchar(d$sig_label), ], aes(label = sig_label), size = .ts(as.numeric(p$cell_text_size %||% 7.5)), fontface = "bold") +
    scale_fill_gradientn(colours = pal, limits = c(prep$vmin, prep$vmax), name = paste0("* p < 0.05\n** p < 0.01\n\n", p$legend_title %||% "Correlation")) +
    scale_x_continuous(breaks = seq_len(C), labels = co, position = "top", expand = c(0, 0)) +
    scale_y_continuous(breaks = seq_len(R), labels = rev(ro), expand = c(0, 0)) +
    coord_cartesian(clip = "off") +
    theme_minimal(base_family = p$font_family %||% "Arial") +
    theme(
      panel.grid = element_blank(),
      axis.title = element_blank(),
      axis.text.y = element_text(size = as.numeric(p$row_label_size %||% 7.2), colour = "#111111"),
      axis.text.x.top = element_text(size = as.numeric(p$col_label_size %||% 7.2), angle = 45, hjust = 0, vjust = 0, colour = "#111111"),
      legend.title = element_text(size = as.numeric(p$legend_size %||% 7.5)),
      legend.text = element_text(size = as.numeric(p$legend_size %||% 7.5)),
      plot.margin = margin(42, 16, 8, 8)
    )
}

.hm_circular_pathway <- function(prep, p) {
  d <- prep$df; ro <- prep$row_order; co <- prep$col_order
  pal <- unlist(p$palette_hex)
  rgs <- vapply(ro, function(r) d$row_group[match(r, d$row_id)] %||% "", "")
  sectors <- unlist(p$sector_order) %||% unique(rgs[nzchar(rgs)])
  if (!length(sectors)) { sectors <- "All"; rgs <- rep("All", length(ro)) }

  sec_items <- Filter(function(x) length(x$idxs) > 0, lapply(sectors, function(s) list(name = s, idxs = which(rgs == s))))
  total_genes <- sum(vapply(sec_items, function(x) length(x$idxs), 1L))
  total_span <- 328.0; small_gap <- 3.2
  step_deg <- (total_span - small_gap * (length(sec_items) - 1)) / max(total_genes, 1)
  C <- length(co); r_outer <- 0.80; r_inner <- 0.51; ring_dr <- (r_outer - r_inner) / max(C, 1)

  polys <- list(); lbls <- list(); ticks <- list(); sec_lbls <- list()
  cur_ang <- 90.0
  pid <- 1L
  for (item in sec_items) {
    sec_start <- cur_ang
    for (i in item$idxs) {
      a0 <- cur_ang; a1 <- cur_ang - step_deg
      angs <- seq(a0, a1, length.out = 8) * pi / 180
      for (j in seq_len(C)) {
        rj_out <- r_outer - (j - 1) * ring_dr; rj_in <- rj_out - ring_dr
        v <- d$val_clamped[d$row_id == ro[i] & d$col_id == co[j]][1] %||% 0
        xs <- c(rj_out * cos(angs), rj_in * cos(rev(angs)))
        ys <- c(rj_out * sin(angs), rj_in * sin(rev(angs)))
        polys[[pid]] <- data.frame(id = pid, x = xs, y = ys, val = v)
        pid <- pid + 1L
      }
      mid_a <- (a0 + a1) / 2; rad <- mid_a * pi / 180
      na <- mid_a %% 360
      rot <- if (na > 90 && na < 270) na - 180 else na
      hj <- if (na > 90 && na < 270) 1 else 0
      lbls[[length(lbls) + 1L]] <- data.frame(x = (r_outer + 0.03) * cos(rad), y = (r_outer + 0.03) * sin(rad),
                                              label = ro[i], angle = rot, hjust = hj, stringsAsFactors = FALSE)
      cur_ang <- a1
    }
    sec_end <- cur_ang
    for (ba in c(sec_start, sec_end)) {
      br <- ba * pi / 180
      ticks[[length(ticks) + 1L]] <- data.frame(x = 0.44 * cos(br), y = 0.44 * sin(br), xend = 0.50 * cos(br), yend = 0.50 * sin(br))
    }
    mid_s <- (sec_start + sec_end) / 2; sr <- mid_s * pi / 180
    sn <- mid_s %% 360; srot <- sn - 90; if (sn > 180 && sn < 360) srot <- srot + 180
    sec_lbls[[length(sec_lbls) + 1L]] <- data.frame(x = 0.34 * cos(sr), y = 0.34 * sin(sr),
                                                    label = item$name, angle = srot, stringsAsFactors = FALSE)
    cur_ang <- cur_ang - small_gap
  }
  poly_df <- do.call(rbind, polys)
  lbl_df <- do.call(rbind, lbls)
  tick_df <- do.call(rbind, ticks)
  sec_df <- do.call(rbind, sec_lbls)
  cond_df <- data.frame(x = -0.04, y = r_outer - (seq_len(C) - 0.5) * ring_dr, label = co, stringsAsFactors = FALSE)

  ggplot() +
    geom_polygon(data = poly_df, aes(x = x, y = y, group = id, fill = val), colour = "white", linewidth = .lw(0.7)) +
    geom_segment(data = tick_df, aes(x = x, y = y, xend = xend, yend = yend), colour = "#111111", linewidth = .lw(1.2)) +
    geom_text(data = lbl_df, aes(x = x, y = y, label = label, angle = angle, hjust = hjust), size = .ts(as.numeric(p$row_label_size %||% 7.6)), family = p$font_family %||% "Arial") +
    geom_text(data = sec_df, aes(x = x, y = y, label = label, angle = angle), size = .ts(as.numeric(p$col_label_size %||% 8.0)), family = p$font_family %||% "Arial") +
    geom_text(data = cond_df, aes(x = x, y = y, label = label), hjust = 1, size = .ts(as.numeric(p$col_label_size %||% 8.0)), family = p$font_family %||% "Arial") +
    scale_fill_gradientn(colours = pal, limits = c(prep$vmin, prep$vmax), oob = scales::squish, name = "") +
    coord_fixed(xlim = c(-1.18, 1.18), ylim = c(-1.15, 1.15), clip = "off") +
    theme_void(base_family = p$font_family %||% "Arial") +
    theme(legend.position = c(0.5, 0.5), legend.key.height = unit(0.22, "in"), legend.key.width = unit(0.10, "in"),
          legend.text = element_text(size = as.numeric(p$legend_size %||% 7.8)))
}

.hm_cnv_chrom <- function(prep, p) {
  d <- prep$df; ro <- prep$row_order; co <- prep$col_order
  R <- length(ro); C <- length(co)
  pal <- unlist(p$palette_hex)
  lpal <- unlist(p$left_group_palette)
  cgs <- vapply(co, function(c) d$col_group[match(c, d$col_id)] %||% "", "")
  ccs <- vapply(co, function(c) d$col_callout[match(c, d$col_id)] %||% "", "")
  rgs <- vapply(ro, function(r) d$row_group[match(r, d$row_id)] %||% "", "")
  main_ro <- ro[!startsWith(ro, "Consensus_")]
  cons_ro <- ro[startsWith(ro, "Consensus_")]
  nr <- length(main_ro)

  d_main <- d[d$row_id %in% main_ro, , drop = FALSE]
  d_main$ym <- nr - match(d_main$row_id, main_ro) + 1
  d_cons <- d[d$row_id %in% cons_ro, , drop = FALSE]
  if (nrow(d_cons)) d_cons$ym <- -1.8 - (match(d_cons$row_id, cons_ro) - 1) * 2.2

  g <- ggplot() +
    geom_tile(data = d_main, aes(x = x, y = ym, fill = val_clamped)) +
    scale_fill_gradientn(colours = pal, limits = c(prep$vmin, prep$vmax), oob = scales::squish, name = "Gain\nlog (CN ratio)\nLoss") +
    coord_cartesian(xlim = c(-4, C + 1), ylim = c(-12.5, nr + 4.5), expand = FALSE, clip = "off") +
    theme_void(base_family = p$font_family %||% "Arial") +
    theme(legend.position = "right", legend.title = element_text(size = 8.0), legend.text = element_blank(),
          plot.margin = margin(18, 14, 18, 18))

  if (nrow(d_cons)) {
    g <- g + geom_tile(data = d_cons, aes(x = x, y = ym, fill = val_clamped), height = 2.0) +
      annotate("rect", xmin = -2.0, xmax = -0.3, ymin = -2.8, ymax = -0.8, fill = lpal[["Aneuploid"]] %||% "#1F77B4") +
      annotate("rect", xmin = -2.0, xmax = -0.3, ymin = -5.0, ymax = -3.0, fill = lpal[["Diploid"]] %||% "#FF7F0E") +
      annotate("text", x = -2.9, y = -2.9, label = "Consensus", angle = 90, size = .ts(8.2), family = p$font_family %||% "Arial")
  }

  uniq_ch <- unique(cgs[nzchar(cgs)])
  for (k in seq_along(uniq_ch)) {
    ch <- uniq_ch[k]; js <- which(cgs == ch)
    col_c <- if (k %% 2 == 1) "#080808" else "#7F7F7F"
    g <- g + annotate("rect", xmin = min(js) - 0.5, xmax = max(js) + 0.5, ymin = nr + 0.8, ymax = nr + 2.2, fill = col_c)
    if (ch %in% c("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "X")) {
      g <- g + annotate("text", x = mean(js), y = nr + 3.2, label = ch, size = .ts(8.2), family = p$font_family %||% "Arial")
    } else if (ch == "18") {
      g <- g + annotate("text", x = mean(js), y = nr + 3.2, label = "...", size = .ts(8.2), family = p$font_family %||% "Arial")
    }
  }
  main_rgs <- vapply(main_ro, function(r) d$row_group[match(r, d$row_id)] %||% "", "")
  for (ug in c("Aneuploid", "Diploid")) {
    idxs <- which(main_rgs == ug)
    if (length(idxs)) {
      y0 <- nr - max(idxs) + 0.5; y1 <- nr - min(idxs) + 1.5
      g <- g + annotate("rect", xmin = -2.0, xmax = -0.3, ymin = y0, ymax = y1, fill = lpal[[ug]] %||% "#1F77B4") +
        annotate("text", x = -2.9, y = (y0 + y1) / 2, label = ug, angle = 90, size = .ts(8.5), family = p$font_family %||% "Arial")
    }
  }
  call_js <- which(nzchar(ccs))
  if (length(call_js)) {
    txs <- seq(3, C - 3, length.out = length(call_js))
    for (ci_k in seq_along(call_js)) {
      j <- call_js[ci_k]
      g <- g + annotate("segment", x = j, xend = txs[ci_k], y = -5.3, yend = -9.2, colour = "#111111", linewidth = .lw(0.75)) +
        annotate("text", x = txs[ci_k], y = -10.6, label = ccs[j], size = .ts(8.0), family = p$font_family %||% "Arial")
    }
  }
  g
}

plot_heatmap <- function(df, template_id, params = list(), demo = FALSE) {
  tid <- resolve_template_id(template_id)
  p <- resolve_params(tid, params, demo)
  layout <- p$layout %||% "tile"
  warn <- character(0)
  why <- .hm_layout_ok(df, p)
  if (nzchar(why)) {
    warn <- paste0(why, "；已退回为通用标准热图版式 (tile)。")
    layout <- "tile"; p$layout <- "tile"
  }
  prep <- .hm_prepare(df, p)
  warn <- c(warn, prep$warnings)

  plt <- switch(layout,
    annotated_tile = .hm_annotated_tile(prep, p),
    split_blocks = .hm_split_blocks(prep, p),
    dot_matrix = .hm_dot_matrix(prep, p),
    faceted_time_profile = .hm_faceted_time(prep, p),
    composite_cor = .hm_composite_cor(prep, p),
    dot_grouped = .hm_dot_grouped(prep, p),
    cor_stars = .hm_cor_stars(prep, p),
    circular_pathway = .hm_circular_pathway(prep, p),
    cnv_chrom = .hm_cnv_chrom(prep, p),
    .hm_tile(prep, p)
  )
  summary_info <- list(
    n_rows = length(prep$row_order),
    n_cols = length(prep$col_order),
    n_cells = nrow(prep$df),
    n_starred = sum(nzchar(prep$df$sig_label)),
    val_min = round(min(prep$df$value, na.rm = TRUE), 3),
    val_max = round(max(prep$df$value, na.rm = TRUE), 3)
  )
  list(plot = plt, template_id = tid, layout = layout, summary = summary_info, counts = summary_info,
       row_ids = prep$row_order, col_ids = prep$col_order, warnings = warn,
       width = as.numeric(p$width), height = as.numeric(p$height), params = p)
}

save_heatmap <- function(res, path, dpi = 300) {
  ext <- tolower(tools::file_ext(path))
  dir.create(dirname(path), showWarnings = FALSE, recursive = TRUE)
  if (ext == "pdf") {
    ggsave(path, res$plot, width = res$width, height = res$height, device = grDevices::cairo_pdf, bg = "white")
  } else if (ext == "png") {
    dev <- if (requireNamespace("ragg", quietly = TRUE)) ragg::agg_png else grDevices::png
    ggsave(path, res$plot, width = res$width, height = res$height, dpi = dpi, device = dev, bg = "white")
  } else if (ext == "svg") {
    dev <- function(filename, ...) grDevices::svg(filename, ...)
    ggsave(path, res$plot, width = res$width, height = res$height, device = dev, bg = "white")
  } else {
    ggsave(path, res$plot, width = res$width, height = res$height, dpi = dpi, bg = "white")
  }
  invisible(path)
}

# ==== END OF ENGINE ====
# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------
if (sys.nframe() == 0L && !interactive()) {
  args <- commandArgs(trailingOnly = TRUE)
  opt <- list(template = "heatmap_6423", out = "heatmap.pdf", dpi = "300", demo = FALSE, scale = "none")
  i <- 1
  while (i <= length(args)) {
    a <- sub("^--", "", args[i])
    if (a == "demo") { opt$demo <- TRUE; i <- i + 1; next }
    if (a == "list") { print(heatmap_templates(), row.names = FALSE); quit(status = 0) }
    if (a == "output") a <- "out"
    opt[[gsub("-", "_", a)]] <- args[i + 1]; i <- i + 2
  }
  if (is.null(opt$input)) stop("--input is required")
  params <- if (!is.null(opt$params)) jsonlite::fromJSON(if (file.exists(opt$params)) paste(readLines(opt$params, warn = FALSE), collapse = "\n") else opt$params, simplifyVector = FALSE) else list()
  if (!is.null(opt$scale) && opt$scale != "none") params$scale <- opt$scale
  design <- if (!is.null(opt$n1) && !is.null(opt$n2)) list(n_group1 = as.integer(opt$n1), n_group2 = as.integer(opt$n2)) else NULL
  dat <- tryCatch(load_heatmap_data(opt$input, opt$col_row, opt$col_col, opt$col_value, opt$col_size, opt$col_sig,
                                    opt$col_row_group, opt$col_col_group, scale = params$scale %||% "none", design = design),
                  error = function(e) { message(conditionMessage(e)); quit(status = 2) })
  for (w in dat$diag$warnings) message("WARNING: ", w)
  res <- plot_heatmap(dat$data, opt$template, params, demo = isTRUE(opt$demo))
  for (w in res$warnings) message("WARNING: ", w)
  save_heatmap(res, opt$out, dpi = as.integer(opt$dpi))
  message("wrote ", opt$out, " rows=", res$summary$n_rows, " cols=", res$summary$n_cols)
  tryCatch({
    launcher <- file.path(dirname(SKILL_DIR), "shiny_launcher.py")
    if (file.exists(launcher) && Sys.getenv("PLOTTIE_INTERNAL_RENDER") != "1") {
      system2("python3", c(launcher, "--notify", "--skill", basename(SKILL_DIR), "--template", opt$template,
                           "--input", if (!is.null(opt$input)) opt$input else "", "--out", opt$out),
              stdout = FALSE, stderr = FALSE, wait = FALSE)
    }
  }, error = function(e) NULL)
}
