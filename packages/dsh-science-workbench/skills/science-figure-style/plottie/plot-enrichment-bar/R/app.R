# =============================================================================
# ds-science Enrichment Bar Studio (R Shiny) — interactive adjustment of the 10 reference figure templates
# Run:  shiny::runApp("<skill>/R")      (or Rscript -e 'shiny::runApp("R", launch.browser=TRUE)')
# Uses the same engine/spec as the Python side: R/enrichment_bar_engine.R + spec/*.json
# =============================================================================
invisible(tryCatch(Sys.setlocale("LC_CTYPE", "en_US.UTF-8"), error = function(e) NULL))
options(enrichment_bar.skill_dir = normalizePath(file.path(getwd(), ".."), mustWork = FALSE))
if (!file.exists(file.path(getOption("enrichment_bar.skill_dir"), "spec", "templates.json"))) {
  options(enrichment_bar.skill_dir = normalizePath(getwd(), mustWork = FALSE))
}
source(file.path(getOption("enrichment_bar.skill_dir"), "R", "enrichment_bar_engine.R"), local = FALSE)
suppressWarnings(suppressPackageStartupMessages({
  library(shiny)
  library(bslib)
}))

SKILL_DIR <- getOption("enrichment_bar.skill_dir")
studio_assets <- file.path(SKILL_DIR, "..", "..", "..", "..", "src", "workspace")
studio_css <- paste(vapply(c("theme.css", "studio-theme.css"), function(name) paste(readLines(file.path(studio_assets, name), warn = FALSE), collapse = "\n"), character(1)), collapse = "\n")
TPL <- enrichment_bar_templates()
choices <- setNames(TPL$id, sprintf("#%02d  %s %d · %s (♥%d)", TPL$rank, TPL$journal, TPL$year, TPL$name, TPL$likes))

txt <- function(id, label, ...) textInput(id, label, ...)

ui <- page_sidebar(
  title = "美图复现 · 富集条形图交互调参",
  theme = bs_theme(version = 5, bg = "#ffffff", fg = "#0f1115", primary = "#55745d", secondary = "#f5f6f7", base_font = "system-ui"),
  tags$head(tags$style(HTML(studio_css)), tags$script(HTML(paste(readLines(file.path(studio_assets, "theme.js"), warn = FALSE), collapse = "\n")))),
  sidebar = sidebar(width = 380,
    accordion(open = c("模板与数据"),
      accordion_panel("模板与数据",
        selectInput("tpl", "参考图模板（按归档收藏数排序）", choices = choices),
        fileInput("file", "上传富集分析结果（CSV / TSV；留空 = 模板示例数据）", accept = c(".csv", ".tsv", ".txt")),
        uiOutput("mapping_ui"),
        selectInput("x_kind", "横轴列的含义", c(
          "自动识别" = "",
          "已是 −log10(P)" = "neglog10",
          "P 值 / FDR（自动转 −log10P）" = "p_to_neglog10",
          "效应量 / NES / FoldEnrichment" = "score",
          "基因计数 Count" = "count"
        )),
        fluidRow(column(6, numericInput("n1", "组 1 样本数", NA, min = 1)), column(6, numericInput("n2", "组 2 样本数", NA, min = 1))),
        checkboxInput("paired", "配对设计", FALSE)
      ),
      accordion_panel("阈值与参考线",
        fluidRow(column(6, numericInput("x_cutoff", "横轴显著性阈值", 1.301, step = 0.05)),
                 column(6, selectInput("cutoff_linetype", "线型", c("dashed", "longdash", "dotted", "solid")))),
        fluidRow(column(6, checkboxInput("show_vline", "显示阈值竖线", TRUE)),
                 column(6, checkboxInput("vline_at_zero", "x = 0 基准竖线", FALSE)))
      ),
      accordion_panel("颜色与条形样式",
        fluidRow(column(3, txt("col_up", "主色/上调")), column(3, txt("col_down", "次色/下调")),
                 column(3, txt("col_mid", "中间色")), column(3, txt("col_ns", "非显著"))),
        fluidRow(column(4, sliderInput("bar_height", "条宽比例", 0.2, 1.0, 0.72, step = 0.02)),
                 column(4, sliderInput("bar_alpha", "透明度", 0.1, 1.0, 1.0, step = 0.05)),
                 column(4, numericInput("top_n_terms", "展示条目数", 30, min = 3, max = 100))),
        fluidRow(column(4, checkboxInput("show_counts", "末端基因数", FALSE)),
                 column(4, checkboxInput("show_genes", "条内基因", FALSE)),
                 column(4, checkboxInput("label_bold", "通路粗体", FALSE)))
      ),
      accordion_panel("文字（支持 _{下标} ^{上标} *斜体* 与 {n_up} {n_down} {n_total} 等占位符）",
        txt("title", "标题"), txt("subtitle", "副标题 / 对比说明"),
        fluidRow(column(6, txt("xlab", "X 轴标题")), column(6, txt("ylab", "Y 轴标题"))),
        fluidRow(column(6, txt("legend_title", "图例标题")),
                 column(6, selectInput("legend", "图例位置", c("none", "right", "bottom", "topright", "bottomright"))))
      ),
      accordion_panel("字号、边框与尺寸",
        fluidRow(column(3, numericInput("label_size", "通路", 7.5, step = 0.2)),
                 column(3, numericInput("tick_size", "刻度", 7.5, step = 0.2)),
                 column(3, numericInput("axis_title_size", "轴标题", 8.5, step = 0.2)),
                 column(3, numericInput("title_size", "标题", 9.5, step = 0.2))),
        fluidRow(column(6, selectInput("frame", "边框", c("classic", "box", "bottom_only", "none"))),
                 column(6, numericInput("axis_line_width", "线宽 (pt)", 0.7, step = 0.05))),
        fluidRow(column(6, numericInput("width", "宽 (inch)", 4.6, step = 0.1)),
                 column(6, numericInput("height", "高 (inch)", 3.8, step = 0.1))),
        fluidRow(column(4, numericInput("xmin", "x 最小", NA)),
                 column(4, numericInput("xmax", "x 最大", NA)),
                 column(4, numericInput("x_tick_step", "刻度步长", NA))),
        helpText("坐标范围留空 = 按数据自动；使用示例数据时默认采用原图的坐标范围。")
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
    tryCatch(.eb_read_table(src)$headers, error = function(e) character(0))
  })
  output$mapping_ui <- renderUI({
    h <- headers(); ch <- c("自动" = "", setNames(h, ifelse(nzchar(h), h, "(行名)")))
    tagList(fluidRow(column(4, selectInput("col_term", "通路列", ch)),
                     column(4, selectInput("col_x", "横轴分数列", ch)),
                     column(4, selectInput("col_p", "显著性列", ch))))
  })

  observeEvent(input$tpl, {
    p <- resolve_params(input$tpl, NULL, demo = FALSE)
    for (k in c("x_cutoff", "top_n_terms", "label_size", "tick_size", "axis_title_size", "title_size", "axis_line_width", "width", "height"))
      updateNumericInput(session, k, value = as.numeric(p[[k]]))
    for (k in c("bar_height", "bar_alpha")) updateSliderInput(session, k, value = as.numeric(p[[k]]))
    for (k in c("show_vline", "vline_at_zero", "show_counts", "show_genes", "label_bold")) updateCheckboxInput(session, k, value = isTRUE(p[[k]]))
    for (k in c("col_up", "col_down", "col_mid", "col_ns", "title", "subtitle", "xlab", "ylab", "legend_title")) updateTextInput(session, k, value = p[[k]] %||% "")
    for (k in c("cutoff_linetype", "legend", "frame")) updateSelectInput(session, k, selected = p[[k]])
    for (k in c("xmin", "xmax", "x_tick_step")) updateNumericInput(session, k, value = NA)
  }, priority = 10)

  dat <- reactive({
    src <- raw_text() %||% file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
    design <- if (!is.na(input$n1 %||% NA) && !is.na(input$n2 %||% NA)) list(n_group1 = input$n1, n_group2 = input$n2, paired = input$paired) else NULL
    tryCatch(load_enrichment_bar_data(src,
                                      col_term = if (nzchar(input$col_term %||% "")) input$col_term else NULL,
                                      col_x = if (nzchar(input$col_x %||% "")) input$col_x else NULL,
                                      col_p = if (nzchar(input$col_p %||% "")) input$col_p else NULL,
                                      x_kind = if (nzchar(input$x_kind %||% "")) input$x_kind else NULL,
                                      design = design),
             error = function(e) list(error = conditionMessage(e)))
  })

  user_params <- reactive({
    base <- resolve_params(input$tpl, NULL)
    pr <- list(
      x_cutoff = input$x_cutoff, show_vline = input$show_vline, vline_at_zero = input$vline_at_zero,
      cutoff_linetype = input$cutoff_linetype,
      col_up = input$col_up, col_down = input$col_down, col_mid = input$col_mid, col_ns = input$col_ns,
      bar_height = input$bar_height, bar_alpha = input$bar_alpha, top_n_terms = input$top_n_terms,
      show_counts = input$show_counts, show_genes = input$show_genes, label_bold = input$label_bold,
      title = input$title, subtitle = input$subtitle, xlab = input$xlab, ylab = input$ylab,
      legend_title = input$legend_title, legend = input$legend,
      label_size = input$label_size, tick_size = input$tick_size, axis_title_size = input$axis_title_size,
      title_size = input$title_size, frame = input$frame, axis_line_width = input$axis_line_width,
      width = input$width, height = input$height
    )
    if (!is.na(input$xmin %||% NA) && !is.na(input$xmax %||% NA)) pr$xlim <- list(input$xmin, input$xmax)
    if (!is.na(input$x_tick_step %||% NA)) pr$x_tick_step <- input$x_tick_step
    pr <- Filter(Negate(is.null), pr)
    pr[vapply(names(pr), function(k) !identical(pr[[k]], base[[k]]) && !(is.numeric(pr[[k]]) && is.numeric(base[[k]]) && isTRUE(all.equal(pr[[k]], base[[k]]))), TRUE)]
  })
  use_demo_axes <- reactive(is.null(input$file))

  result <- reactive({
    d <- dat(); if (!is.null(d$error)) return(list(error = d$error))
    tryCatch(plot_enrichment_bar(d$data, input$tpl, user_params(), demo = use_demo_axes()), error = function(e) list(error = conditionMessage(e)))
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
    if (!is.null(r$error)) { png(f, 600, 200); plot.new(); text(0.5, 0.5, r$error, cex = 0.8); dev.off() } else save_enrichment_bar(r, f, dpi = 170)
    list(src = f, contentType = "image/png", style = "max-width:100%; height:auto;")
  }, deleteFile = TRUE)

  output$original <- renderImage({
    t <- get_template(input$tpl)
    f <- file.path(SKILL_DIR, "..", "..", "enrichment_bar", paste0("plot_", t$plot_id), "figure.webp")
    if (file.exists(f)) list(src = f, contentType = "image/webp", style = "max-width:100%; height:auto;") else list(src = file.path(SKILL_DIR, "..", "reference-unavailable.svg"), contentType = "image/svg+xml", alt = "此安装包未附此预览，请按论文来源查看原图", style = "max-width:100%; height:auto;")
  }, deleteFile = FALSE)

  output$diag <- renderText({
    d <- dat(); r <- result(); t <- get_template(input$tpl)
    if (!is.null(d$error)) return(d$error)
    paste0(
      "来源: ", t$journal, " ", t$year, " ", t$figure_panel, "  doi:", t$doi, "\n",
      "复现方式: 数据=", t$provenance$data, "  样式=", t$provenance$style, "\n",
      if (!is.null(t$provenance$code_repo)) paste0("代码仓库: ", t$provenance$code_repo, "\n") else "",
      "列映射: term=", d$diag$mapped_columns$term, "  x=", d$diag$mapped_columns$x_val, "  p=", d$diag$mapped_columns$p_val, " (", d$diag$x_kind, ")\n",
      "有效行: ", d$diag$n_rows, " / ", d$diag$n_input_rows, "\n",
      if (is.null(r$error)) paste0("计数: up=", r$counts$n_up, "  down=", r$counts$n_down, "  ns=", r$counts$n_ns, "   版式=", r$layout, "\n",
                                   "已展示: ", paste(utils::head(r$labelled, 20), collapse = ", ")) else r$error)
  })

  make_dl <- function(ext) downloadHandler(
    filename = function() paste0(input$tpl, ".", ext),
    content = function(file) save_enrichment_bar(result(), file, dpi = 300)
  )
  output$dl_pdf <- make_dl("pdf"); output$dl_png <- make_dl("png"); output$dl_svg <- make_dl("svg")
  output$dl_r <- downloadHandler(
    filename = function() paste0("reproduce_", input$tpl, ".R"),
    content = function(file) {
      data_name <- if (!is.null(input$file)) input$file$name else file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
      mapping <- list(col_term = input$col_term, col_x = input$col_x, col_p = input$col_p, x_kind = input$x_kind)
      mapping <- Filter(function(v) !is.null(v) && nzchar(v), mapping)
      design <- if (!is.na(input$n1 %||% NA) && !is.na(input$n2 %||% NA)) list(n_group1 = input$n1, n_group2 = input$n2, paired = input$paired) else list()
      p <- user_params(); if (use_demo_axes()) for (k in names(get_template(input$tpl)$demo_overrides)) if (is.null(p[[k]])) p[[k]] <- get_template(input$tpl)$demo_overrides[[k]]
      writeLines(generate_r_script_from_shiny(input$tpl, p, data_name, mapping, design), file, useBytes = TRUE)
    }
  )
}

generate_r_script_from_shiny <- function(tid, params, data_path, mapping, design) {
  t <- get_template(tid)
  eng <- paste(readLines(file.path(SKILL_DIR, "R", "enrichment_bar_engine.R"), encoding = "UTF-8", warn = FALSE), collapse = "\n")
  eng <- strsplit(eng, "# ==== END OF ENGINE ====", fixed = TRUE)[[1]][1]
  spec <- list(spec_version = enrichment_bar_spec()$spec_version, defaults = enrichment_bar_spec()$defaults, templates = list(t))
  q <- function(x) deparse(x, width.cutoff = 500L)
  js <- function(x) q(as.character(jsonlite::toJSON(x, auto_unbox = TRUE, null = "null", digits = NA)))
  map_args <- if (length(mapping)) paste0(", ", paste(sprintf("%s = %s", names(mapping), vapply(mapping, q, "")), collapse = ", ")) else ""
  paste0(
    "#!/usr/bin/env Rscript\n# Reproducible enrichment bar plot — ds-science plot-enrichment-bar (spec ", enrichment_bar_spec()$spec_version, ")\n",
    "# Template : ", tid, " (rank ", t$rank, ", Source figure #", t$plot_id, ")\n# Source   : ", t$journal, " ", t$year, " ", t$figure_panel, "  https://doi.org/", t$doi, "\n",
    "# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork. Standalone: engine + spec embedded.\n\n",
    eng,
    "\n.ENRICHMENT_BAR_SPEC <- jsonlite::fromJSON(", js(spec), ", simplifyVector = FALSE)\n",
    ".ENRICHMENT_BAR_ALIASES <- jsonlite::fromJSON(", js(enrichment_bar_aliases()), ", simplifyVector = FALSE)\n\n",
    "DATA_PATH   <- ", q(data_path), "\nTEMPLATE_ID <- ", q(tid), "\n",
    "DESIGN      <- jsonlite::fromJSON(", js(if (length(design)) design else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n",
    "PARAMS      <- jsonlite::fromJSON(", js(if (length(params)) params else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n\n",
    "dat <- load_enrichment_bar_data(DATA_PATH", map_args, ", design = if (length(DESIGN)) DESIGN else NULL)\n",
    "for (w in dat$diag$warnings) message(\"WARNING: \", w)\n",
    "res <- plot_enrichment_bar(dat$data, TEMPLATE_ID, PARAMS)\n",
    "for (ext in c(\"pdf\", \"png\", \"svg\")) save_enrichment_bar(res, paste0(\"enrichment_bar_\", TEMPLATE_ID, \".\", ext))\n",
    "message(\"counts: up=\", res$counts$n_up, \" down=\", res$counts$n_down, \" ns=\", res$counts$n_ns)\n")
}

shinyApp(ui, server)
