# =============================================================================
# ds-science Heatmap Studio (R Shiny) — interactive adjustment of the 10 reference figure templates
# Run:  shiny::runApp("<skill>/R")      (or Rscript -e 'shiny::runApp("R", launch.browser=TRUE)')
# Uses the same engine/spec as the Python side: R/heatmap_engine.R + spec/*.json
# =============================================================================
tryCatch(Sys.setlocale("LC_CTYPE", "en_US.UTF-8"), error = function(e) NULL)
options(heatmap.skill_dir = normalizePath(file.path(getwd(), ".."), mustWork = FALSE))
if (!file.exists(file.path(getOption("heatmap.skill_dir"), "spec", "templates.json"))) {
  options(heatmap.skill_dir = normalizePath(getwd(), mustWork = FALSE))
}
source(file.path(getOption("heatmap.skill_dir"), "R", "heatmap_engine.R"), local = FALSE)
suppressWarnings(suppressPackageStartupMessages({
  library(shiny)
  library(bslib)
}))

SKILL_DIR <- getOption("heatmap.skill_dir")
studio_assets <- file.path(SKILL_DIR, "..", "..", "..", "..", "src", "workspace")
studio_css <- paste(vapply(c("theme.css", "studio-theme.css"), function(name) paste(readLines(file.path(studio_assets, name), warn = FALSE), collapse = "\n"), character(1)), collapse = "\n")
TPL <- heatmap_templates()
choices <- setNames(TPL$id, sprintf("#%02d  %s %d · %s (♥%d)", TPL$rank, TPL$journal, TPL$year, TPL$name, TPL$likes))

txt <- function(id, label, ...) textInput(id, label, ...)

ui <- page_sidebar(
  title = "美图复现 · 热图交互调参",
  theme = bs_theme(version = 5, bg = "#ffffff", fg = "#0f1115", primary = "#55745d", secondary = "#f5f6f7", base_font = "system-ui"),
  tags$head(tags$style(HTML(studio_css)), tags$script(HTML(paste(readLines(file.path(studio_assets, "theme.js"), warn = FALSE), collapse = "\n")))),
  sidebar = sidebar(width = 380,
    accordion(open = c("模板与数据"),
      accordion_panel("模板与数据",
        selectInput("tpl", "参考图模板（按归档收藏数排序）", choices = choices),
        fileInput("file", "上传矩阵或长表（CSV / TSV；留空 = 模板示例数据）", accept = c(".csv", ".tsv", ".txt")),
        uiOutput("mapping_ui"),
        fluidRow(column(6, numericInput("n1", "组 1 样本数", NA, min = 1)), column(6, numericInput("n2", "组 2 样本数", NA, min = 1)))
      ),
      accordion_panel("标准化与聚类",
        selectInput("scale", "标准化方式", c("不额外标准化 (none)" = "none", "按行 Z-score (row)" = "row", "按列 Z-score (col)" = "col")),
        fluidRow(column(6, checkboxInput("cluster_rows", "对行层次聚类", FALSE)),
                 column(6, checkboxInput("cluster_cols", "对列层次聚类", FALSE))),
        fluidRow(column(6, numericInput("vmin", "色阶下限 vmin", NA, step = 0.5)),
                 column(6, numericInput("vmax", "色阶上限 vmax", NA, step = 0.5)))
      ),
      accordion_panel("色带与网格外观",
        fluidRow(column(4, txt("col_low", "低值色")), column(4, txt("col_mid", "中间色")), column(4, txt("col_high", "高值色"))),
        fluidRow(column(6, txt("cell_border_color", "网格边框色")),
                 column(6, numericInput("cell_border_width", "边框线宽 (pt)", 0.5, min = 0, max = 3, step = 0.1))),
        fluidRow(column(6, numericInput("dot_min_size", "最小点径 (pt)", 1.5, min = 0.5, max = 10, step = 0.2)),
                 column(6, numericInput("dot_max_size", "最大点径 (pt)", 9.5, min = 2, max = 22, step = 0.5))),
        fluidRow(column(6, checkboxInput("show_cell_text", "显示格内星号/数值", FALSE)),
                 column(6, numericInput("cell_text_size", "格内文字字号", 7.5, min = 4, max = 18, step = 0.5)))
      ),
      accordion_panel("行列标签与标题",
        fluidRow(column(6, checkboxInput("show_row_names", "显示行名称", TRUE)),
                 column(6, checkboxInput("show_col_names", "显示列名称", TRUE))),
        fluidRow(column(6, checkboxInput("row_italic", "行名称斜体", FALSE)),
                 column(6, numericInput("col_names_angle", "列名旋转角 (°)", 45, min = 0, max = 90, step = 15))),
        txt("title", "主标题"),
        txt("legend_title", "色标标题")
      ),
      accordion_panel("字号与画布尺寸",
        fluidRow(column(4, numericInput("row_label_size", "行字号", 8.0, step = 0.2)),
                 column(4, numericInput("col_label_size", "列字号", 8.0, step = 0.2)),
                 column(4, numericInput("title_size", "标题字号", 9.5, step = 0.2))),
        fluidRow(column(4, numericInput("legend_size", "图例字号", 7.5, step = 0.2)),
                 column(4, numericInput("width", "宽 (inch)", 5.6, step = 0.2)),
                 column(4, numericInput("height", "高 (inch)", 4.4, step = 0.2)))
      )
    )
  ),
  layout_columns(col_widths = c(7, 5),
    card(card_header(div("实时预览（按导出尺寸渲染，所见即所得）",
                         div(class = "float-end", downloadButton("dl_pdf", "PDF", class = "btn-sm"), downloadButton("dl_png", "PNG", class = "btn-sm"),
                             downloadButton("dl_svg", "SVG", class = "btn-sm"), downloadButton("dl_r", "R 脚本", class = "btn-sm btn-success")))),
         uiOutput("guard_banner"), imageOutput("preview", height = "auto")),
    card(card_header("参考原图与诊断"), imageOutput("original", height = "auto"), verbatimTextOutput("diag"))
  )
)

server <- function(input, output, session) {
  raw_text <- reactive({
    if (!is.null(input$file)) paste(readLines(input$file$datapath, warn = FALSE, encoding = "UTF-8"), collapse = "\n") else NULL
  })
  headers <- reactive({
    src <- raw_text() %||% file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
    tryCatch(.hm_read_table(src)$headers, error = function(e) character(0))
  })
  output$mapping_ui <- renderUI({
    h <- headers(); ch <- c("自动" = "", setNames(h, ifelse(nzchar(h), h, "(行名)")))
    tagList(
      fluidRow(column(4, selectInput("col_row", "行标识列", ch)),
               column(4, selectInput("col_col", "列标识(长表)", ch)),
               column(4, selectInput("col_value", "数值列(长表)", ch))),
      fluidRow(column(4, selectInput("col_size", "点大小列", ch)),
               column(4, selectInput("col_sig", "显著性列", ch)),
               column(4, selectInput("col_row_group", "行分组列", ch)))
    )
  })

  observeEvent(input$tpl, {
    p <- resolve_params(input$tpl, NULL, demo = FALSE)
    for (k in c("cell_border_width", "dot_min_size", "dot_max_size", "cell_text_size", "col_names_angle",
                "row_label_size", "col_label_size", "title_size", "legend_size", "width", "height")) {
      updateNumericInput(session, k, value = as.numeric(p[[k]]))
    }
    for (k in c("vmin", "vmax")) {
      updateNumericInput(session, k, value = if (is.null(p[[k]])) NA else as.numeric(p[[k]]))
    }
    for (k in c("cluster_rows", "cluster_cols", "show_cell_text", "show_row_names", "show_col_names", "row_italic")) {
      updateCheckboxInput(session, k, value = isTRUE(p[[k]]))
    }
    for (k in c("col_low", "col_mid", "col_high", "cell_border_color", "title", "legend_title")) {
      updateTextInput(session, k, value = p[[k]] %||% "")
    }
    updateSelectInput(session, "scale", selected = p$scale %||% "none")
  }, priority = 10)

  dat <- reactive({
    src <- raw_text() %||% file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
    design <- if (!is.na(input$n1 %||% NA) && !is.na(input$n2 %||% NA)) list(n_group1 = input$n1, n_group2 = input$n2) else NULL
    tryCatch(load_heatmap_data(src,
                               col_row = if (nzchar(input$col_row %||% "")) input$col_row else NULL,
                               col_col = if (nzchar(input$col_col %||% "")) input$col_col else NULL,
                               col_value = if (nzchar(input$col_value %||% "")) input$col_value else NULL,
                               col_size = if (nzchar(input$col_size %||% "")) input$col_size else NULL,
                               col_sig = if (nzchar(input$col_sig %||% "")) input$col_sig else NULL,
                               col_row_group = if (nzchar(input$col_row_group %||% "")) input$col_row_group else NULL,
                               scale = "none", design = design),
             error = function(e) list(error = conditionMessage(e)))
  })

  user_params <- reactive({
    base <- resolve_params(input$tpl, NULL)
    pr <- list(
      scale = input$scale, cluster_rows = input$cluster_rows, cluster_cols = input$cluster_cols,
      col_low = input$col_low, col_mid = input$col_mid, col_high = input$col_high,
      cell_border_color = input$cell_border_color, cell_border_width = input$cell_border_width,
      dot_min_size = input$dot_min_size, dot_max_size = input$dot_max_size,
      show_cell_text = input$show_cell_text, cell_text_size = input$cell_text_size,
      show_row_names = input$show_row_names, show_col_names = input$show_col_names,
      row_italic = input$row_italic, col_names_angle = input$col_names_angle,
      title = input$title, legend_title = input$legend_title,
      row_label_size = input$row_label_size, col_label_size = input$col_label_size,
      title_size = input$title_size, legend_size = input$legend_size,
      width = input$width, height = input$height
    )
    if (!is.na(input$vmin %||% NA)) pr$vmin <- input$vmin
    if (!is.na(input$vmax %||% NA)) pr$vmax <- input$vmax
    if (!identical(pr$col_low, base$col_low) || !identical(pr$col_mid, base$col_mid) || !identical(pr$col_high, base$col_high)) {
      pr$palette_hex <- list(pr$col_low, pr$col_mid, pr$col_high)
    }
    pr <- Filter(Negate(is.null), pr)
    pr[vapply(names(pr), function(k) !identical(pr[[k]], base[[k]]) && !(is.numeric(pr[[k]]) && is.numeric(base[[k]]) && isTRUE(all.equal(pr[[k]], base[[k]]))), TRUE)]
  })
  use_demo <- reactive(is.null(input$file))

  result <- reactive({
    d <- dat(); if (!is.null(d$error)) return(list(error = d$error))
    tryCatch(plot_heatmap(d$data, input$tpl, user_params(), demo = use_demo()), error = function(e) list(error = conditionMessage(e)))
  }) |> debounce(400)

  output$guard_banner <- renderUI({
    d <- dat()
    if (!is.null(d$error)) return(div(class = "alert alert-danger", strong("数据无法映射："), d$error))
    lvl <- d$diag$guardrail
    msgs <- c(d$diag$warnings, result()$warnings)
    cls <- if (identical(lvl, "block")) "alert-danger" else if (length(msgs)) "alert-warning" else "alert-success"
    if (!length(msgs)) return(div(class = "alert alert-success py-1", "数据检查通过。"))
    div(class = paste("alert py-1", cls), tags$ul(class = "mb-0", lapply(msgs, tags$li)))
  })

  output$preview <- renderImage({
    r <- result()
    f <- tempfile(fileext = ".png")
    if (!is.null(r$error)) { png(f, 600, 200); plot.new(); text(0.5, 0.5, r$error, cex = 0.8); dev.off() } else save_heatmap(r, f, dpi = 170)
    list(src = f, contentType = "image/png", style = "max-width:100%; height:auto;")
  }, deleteFile = TRUE)

  output$original <- renderImage({
    t <- get_template(input$tpl)
    f <- file.path(SKILL_DIR, "..", "..", "heatmap", paste0("plot_", t$plot_id), "figure.webp")
    if (file.exists(f)) list(src = f, contentType = "image/webp", style = "max-width:100%; height:auto;") else list(src = file.path(SKILL_DIR, "..", "reference-unavailable.svg"), contentType = "image/svg+xml", alt = "此安装包未附此预览，请按论文来源查看原图", style = "max-width:100%; height:auto;")
  }, deleteFile = FALSE)

  output$diag <- renderText({
    d <- dat(); r <- result(); t <- get_template(input$tpl)
    if (!is.null(d$error)) return(d$error)
    paste0(
      "来源: ", t$journal, " ", t$year, " ", t$figure_panel, "  doi:", t$doi, "\n",
      "复现方式: 数据=", t$provenance$data, "  样式=", t$provenance$style, "\n",
      "输入格式: ", d$diag$input_format, "  行数=", d$diag$n_rows, "  列数=", d$diag$n_cols, "  单元格=", d$diag$n_cells, "\n",
      if (is.null(r$error)) paste0("版式=", r$layout, "  显著格=", r$summary$n_starred, "  范围=[", r$summary$val_min, ", ", r$summary$val_max, "]\n") else r$error
    )
  })

  make_dl <- function(ext) downloadHandler(
    filename = function() paste0(input$tpl, ".", ext),
    content = function(file) save_heatmap(result(), file, dpi = 300)
  )
  output$dl_pdf <- make_dl("pdf"); output$dl_png <- make_dl("png"); output$dl_svg <- make_dl("svg")
  output$dl_r <- downloadHandler(
    filename = function() paste0("reproduce_", input$tpl, ".R"),
    content = function(file) {
      data_name <- if (!is.null(input$file)) input$file$name else file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
      mapping <- list(col_row = input$col_row, col_col = input$col_col, col_value = input$col_value,
                      col_size = input$col_size, col_sig = input$col_sig, col_row_group = input$col_row_group)
      mapping <- Filter(function(v) !is.null(v) && nzchar(v), mapping)
      design <- if (!is.na(input$n1 %||% NA) && !is.na(input$n2 %||% NA)) list(n_group1 = input$n1, n_group2 = input$n2) else list()
      p <- user_params()
      writeLines(generate_r_script_from_shiny(input$tpl, p, data_name, mapping, design), file, useBytes = TRUE)
    }
  )
}

generate_r_script_from_shiny <- function(tid, params, data_path, mapping, design) {
  t <- get_template(tid)
  eng <- paste(readLines(file.path(SKILL_DIR, "R", "heatmap_engine.R"), encoding = "UTF-8", warn = FALSE), collapse = "\n")
  eng <- strsplit(eng, "# ==== END OF ENGINE ====", fixed = TRUE)[[1]][1]
  spec <- list(spec_version = heatmap_spec()$spec_version, defaults = heatmap_spec()$defaults, templates = list(t))
  q <- function(x) deparse(x, width.cutoff = 500L)
  js <- function(x) q(as.character(jsonlite::toJSON(x, auto_unbox = TRUE, null = "null", digits = NA)))
  map_args <- if (length(mapping)) paste0(", ", paste(sprintf("%s = %s", names(mapping), vapply(mapping, q, "")), collapse = ", ")) else ""
  paste0(
    "#!/usr/bin/env Rscript\n# Reproducible heatmap — ds-science plot-heatmap (spec ", heatmap_spec()$spec_version, ")\n",
    "# Template : ", tid, " (rank ", t$rank, ", Source figure #", t$plot_id, ")\n# Source   : ", t$journal, " ", t$year, " ", t$figure_panel, "  https://doi.org/", t$doi, "\n",
    "# Requires : R>=4.1, ggplot2, ggtext, jsonlite, patchwork, scales. Standalone: engine + spec embedded.\n\n",
    eng,
    "\n.HEATMAP_SPEC <- jsonlite::fromJSON(", js(spec), ", simplifyVector = FALSE)\n",
    ".HEATMAP_ALIASES <- jsonlite::fromJSON(", js(heatmap_aliases()), ", simplifyVector = FALSE)\n\n",
    "DATA_PATH   <- ", q(data_path), "\nTEMPLATE_ID <- ", q(tid), "\n",
    "DESIGN      <- jsonlite::fromJSON(", js(if (length(design)) design else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n",
    "PARAMS      <- jsonlite::fromJSON(", js(if (length(params)) params else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n\n",
    "dat <- load_heatmap_data(DATA_PATH", map_args, ", design = if (length(DESIGN)) DESIGN else NULL)\n",
    "for (w in dat$diag$warnings) message(\"WARNING: \", w)\n",
    "res <- plot_heatmap(dat$data, TEMPLATE_ID, PARAMS)\n",
    "for (ext in c(\"pdf\", \"png\", \"svg\")) save_heatmap(res, paste0(\"heatmap_\", TEMPLATE_ID, \".\", ext))\n",
    "message(\"rows=\", res$summary$n_rows, \" cols=\", res$summary$n_cols)\n")
}

shinyApp(ui, server)
