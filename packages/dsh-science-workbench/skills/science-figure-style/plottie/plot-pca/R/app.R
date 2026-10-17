# =============================================================================
# ds-science PCA Studio (R Shiny) — interactive adjustment of the 10 reference figure PCA templates
# Run:  shiny::runApp("<skill>/R")      (or Rscript -e 'shiny::runApp("R", launch.browser=TRUE)')
# Uses the same engine/spec as the Python side: R/pca_engine.R + spec/*.json
# =============================================================================
invisible(Sys.setlocale("LC_CTYPE", "en_US.UTF-8"))
options(pca.skill_dir = normalizePath(file.path(getwd(), ".."), mustWork = FALSE))
if (!file.exists(file.path(getOption("pca.skill_dir"), "spec", "templates.json"))) {
  options(pca.skill_dir = normalizePath(getwd(), mustWork = FALSE))
}
source(file.path(getOption("pca.skill_dir"), "R", "pca_engine.R"), local = FALSE)
suppressWarnings(suppressPackageStartupMessages({
  library(shiny)
  library(bslib)
}))

SKILL_DIR <- getOption("pca.skill_dir")
studio_assets <- file.path(SKILL_DIR, "..", "..", "..", "..", "src", "workspace")
studio_css <- paste(vapply(c("theme.css", "studio-theme.css"), function(name) paste(readLines(file.path(studio_assets, name), warn = FALSE), collapse = "\n"), character(1)), collapse = "\n")
TPL <- pca_templates()
choices <- setNames(TPL$id, sprintf("#%02d  %s %d · %s (♥%d)", TPL$rank, TPL$journal, TPL$year, TPL$name, TPL$likes))

txt <- function(id, label, ...) textInput(id, label, ...)

ui <- page_sidebar(
  title = "美图复现 · PCA交互调参",
  theme = bs_theme(version = 5, bg = "#ffffff", fg = "#0f1115", primary = "#55745d", secondary = "#f5f6f7", base_font = "system-ui"),
  tags$head(tags$style(HTML(studio_css)), tags$script(HTML(paste(readLines(file.path(studio_assets, "theme.js"), warn = FALSE), collapse = "\n")))),
  sidebar = sidebar(width = 380,
    accordion(open = c("模板与数据", "置信椭圆与散点"),
      accordion_panel("模板与数据",
        selectInput("tpl", "参考图模板（按归档收藏数排序）", choices = choices),
        fileInput("file", "上传 PCA 坐标表或表达矩阵（CSV / TSV；留空 = 模板示例数据）", accept = c(".csv", ".tsv", ".txt")),
        uiOutput("mapping_ui"),
        fluidRow(column(6, numericInput("n_samples", "总样本数", NA, min = 1)),
                 column(6, numericInput("min_group_n", "最小组重复数", NA, min = 1)))
      ),
      accordion_panel("置信椭圆与散点",
        fluidRow(column(6, checkboxInput("show_ellipse", "显示 95% 置信椭圆", TRUE)),
                 column(6, checkboxInput("ellipse_edge", "椭圆描边", TRUE))),
        fluidRow(column(6, checkboxInput("show_zero_lines", "原点虚线", FALSE)),
                 column(6, checkboxInput("grid", "背景网格", FALSE))),
        fluidRow(column(4, numericInput("ellipse_level", "置信水平", 0.95, min = 0.5, max = 0.99, step = 0.01)),
                 column(4, numericInput("ellipse_scale", "缩放系数", 1.0, step = 0.05)),
                 column(4, numericInput("ellipse_alpha", "填充透明", 0.16, min = 0, max = 1, step = 0.02))),
        sliderInput("point_size", "点直径 (pt)", 0.5, 14, 5.5, step = 0.2),
        sliderInput("point_alpha", "点透明度", 0.1, 1, 0.9, step = 0.05)
      ),
      accordion_panel("文字与标注（支持 {pc1_var} {pc2_var} {n_samples}）",
        txt("title", "标题"), txt("xlab", "X 轴标题"), txt("ylab", "Y 轴标题"),
        fluidRow(column(6, txt("legend_title", "图例标题")),
                 column(6, selectInput("legend", "图例位置", c("right", "top", "top_left_stack", "colorbar", "none")))),
        fluidRow(column(6, numericInput("top_n_labels", "自动标注 Top N", 0, min = 0, max = 200)),
                 column(6, txt("label_samples", "指定标注样本")))
      ),
      accordion_panel("字号、边框与尺寸",
        fluidRow(column(4, numericInput("tick_size", "刻度", 8, step = 0.2)),
                 column(4, numericInput("axis_title_size", "轴标题", 9.5, step = 0.2)),
                 column(4, numericInput("title_size", "标题", 10, step = 0.2))),
        fluidRow(column(6, selectInput("frame", "边框", c("box", "classic", "corner_axes"))),
                 column(6, numericInput("axis_line_width", "线宽 (pt)", 0.8, step = 0.1))),
        fluidRow(column(6, numericInput("width", "宽 (inch)", 4.2, step = 0.1)),
                 column(6, numericInput("height", "高 (inch)", 3.6, step = 0.1))),
        fluidRow(column(3, numericInput("xmin", "x 最小", NA)), column(3, numericInput("xmax", "x 最大", NA)),
                 column(3, numericInput("ymin", "y 最小", NA)), column(3, numericInput("ymax", "y 最大", NA)))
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
    tryCatch(.pca_read_table(src)$headers, error = function(e) character(0))
  })
  output$mapping_ui <- renderUI({
    h <- headers(); ch <- c("自动" = "", setNames(h, ifelse(nzchar(h), h, "(行名)")))
    tagList(
      fluidRow(column(4, selectInput("col_sample", "样本列", ch)), column(4, selectInput("col_pc1", "PC1 列", ch)), column(4, selectInput("col_pc2", "PC2 列", ch))),
      fluidRow(column(4, selectInput("col_group", "分组列", ch)), column(4, selectInput("col_score", "连续值列", ch)), column(4, selectInput("col_facet", "分面列", ch)))
    )
  })

  observeEvent(input$tpl, {
    p <- resolve_params(input$tpl, NULL, demo = FALSE)
    for (k in c("ellipse_level", "ellipse_scale", "ellipse_alpha", "top_n_labels", "tick_size", "axis_title_size", "title_size", "axis_line_width", "width", "height"))
      updateNumericInput(session, k, value = as.numeric(p[[k]]))
    for (k in c("point_size", "point_alpha")) updateSliderInput(session, k, value = as.numeric(p[[k]]))
    for (k in c("show_ellipse", "ellipse_edge", "show_zero_lines", "grid")) updateCheckboxInput(session, k, value = isTRUE(p[[k]]))
    for (k in c("title", "xlab", "ylab", "legend_title")) updateTextInput(session, k, value = p[[k]] %||% "")
    updateTextInput(session, "label_samples", value = "")
    for (k in c("legend", "frame")) updateSelectInput(session, k, selected = p[[k]])
    for (k in c("xmin", "xmax", "ymin", "ymax")) updateNumericInput(session, k, value = NA)
  }, priority = 10)

  dat <- reactive({
    src <- raw_text() %||% file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
    design <- list()
    if (!is.na(input$n_samples %||% NA)) design$n_samples <- input$n_samples
    if (!is.na(input$min_group_n %||% NA)) design$min_group_n <- input$min_group_n
    tryCatch(
      load_pca_data(
        src,
        col_sample = if (nzchar(input$col_sample %||% "")) input$col_sample else NULL,
        col_pc1 = if (nzchar(input$col_pc1 %||% "")) input$col_pc1 else NULL,
        col_pc2 = if (nzchar(input$col_pc2 %||% "")) input$col_pc2 else NULL,
        col_group = if (nzchar(input$col_group %||% "")) input$col_group else NULL,
        col_score = if (nzchar(input$col_score %||% "")) input$col_score else NULL,
        col_facet = if (nzchar(input$col_facet %||% "")) input$col_facet else NULL,
        design = if (length(design)) design else NULL
      ),
      error = function(e) list(error = conditionMessage(e))
    )
  })

  user_params <- reactive({
    base <- resolve_params(input$tpl, NULL)
    pr <- list(
      show_ellipse = input$show_ellipse, ellipse_edge = input$ellipse_edge,
      show_zero_lines = input$show_zero_lines, grid = input$grid,
      ellipse_level = input$ellipse_level, ellipse_scale = input$ellipse_scale, ellipse_alpha = input$ellipse_alpha,
      point_size = input$point_size, point_alpha = input$point_alpha,
      top_n_labels = input$top_n_labels,
      title = input$title, xlab = input$xlab, ylab = input$ylab, legend_title = input$legend_title, legend = input$legend,
      tick_size = input$tick_size, axis_title_size = input$axis_title_size, title_size = input$title_size,
      frame = input$frame, axis_line_width = input$axis_line_width, width = input$width, height = input$height
    )
    if (!is.na(input$xmin %||% NA) && !is.na(input$xmax %||% NA)) pr$xlim <- list(input$xmin, input$xmax)
    if (!is.na(input$ymin %||% NA) && !is.na(input$ymax %||% NA)) pr$ylim <- list(input$ymin, input$ymax)
    pr <- Filter(Negate(is.null), pr)
    pr[vapply(names(pr), function(k) !identical(pr[[k]], base[[k]]) && !(is.numeric(pr[[k]]) && is.numeric(base[[k]]) && isTRUE(all.equal(pr[[k]], base[[k]]))), TRUE)]
  })
  use_demo_axes <- reactive(is.null(input$file))

  result <- reactive({
    d <- dat(); if (!is.null(d$error)) return(list(error = d$error))
    tryCatch(plot_pca(d$data, input$tpl, user_params(), demo = use_demo_axes()), error = function(e) list(error = conditionMessage(e)))
  }) |> debounce(400)

  output$guard_banner <- renderUI({
    d <- dat()
    if (!is.null(d$error)) return(div(class = "alert alert-danger", strong("数据无法映射："), d$error))
    lvl <- d$diag$guardrail
    msgs <- c(unlist(d$diag$warnings), result()$warnings)
    cls <- if (identical(lvl, "block")) "alert-danger" else if (length(msgs)) "alert-warning" else "alert-success"
    if (!length(msgs)) return(div(class = "alert alert-success py-1", "数据检查通过。"))
    div(class = paste("alert py-1", cls), tags$ul(class = "mb-0", lapply(msgs, tags$li)))
  })

  output$preview <- renderImage({
    r <- result()
    f <- tempfile(fileext = ".png")
    if (!is.null(r$error)) { png(f, 600, 200); plot.new(); text(0.5, 0.5, r$error, cex = 0.8); dev.off() } else save_pca(r, f, dpi = 170)
    list(src = f, contentType = "image/png", style = "max-width:100%; height:auto;")
  }, deleteFile = TRUE)

  output$original <- renderImage({
    t <- get_template(input$tpl)
    f <- file.path(SKILL_DIR, "..", "..", "pca", paste0("plot_", t$plot_id), "figure.webp")
    if (file.exists(f)) list(src = f, contentType = "image/webp", style = "max-width:100%; height:auto;") else list(src = file.path(SKILL_DIR, "..", "reference-unavailable.svg"), contentType = "image/svg+xml", alt = "此安装包未附此预览，请按论文来源查看原图", style = "max-width:100%; height:auto;")
  }, deleteFile = FALSE)

  output$diag <- renderText({
    d <- dat(); r <- result(); t <- get_template(input$tpl)
    if (!is.null(d$error)) return(d$error)
    paste0(
      "来源: ", t$journal, " ", t$year, " ", t$figure_panel, "  doi:", t$doi, "\n",
      "复现方式: 数据=", t$provenance$data, "  样式=", t$provenance$style, "\n",
      "输入模式: ", d$diag$input_mode, "\n",
      "列映射: sample=", d$diag$mapped_columns$sample_id, "  pc1=", d$diag$mapped_columns$pc1, "  pc2=", d$diag$mapped_columns$pc2, "\n",
      "有效行: ", d$diag$n_rows, " / ", d$diag$n_input_rows, "\n",
      if (is.null(r$error)) paste0("统计: n_samples=", r$counts$n_samples, "  n_groups=", r$counts$n_groups, "  版式=", r$layout) else r$error
    )
  })

  make_dl <- function(ext) downloadHandler(
    filename = function() paste0(input$tpl, ".", ext),
    content = function(file) save_pca(result(), file, dpi = 300)
  )
  output$dl_pdf <- make_dl("pdf"); output$dl_png <- make_dl("png"); output$dl_svg <- make_dl("svg")
}

shinyApp(ui, server)
