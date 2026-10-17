# =============================================================================
# ds-science Volcano Studio (R Shiny) — interactive adjustment of the 12 reference figure templates
# Run:  shiny::runApp("<skill>/R")      (or Rscript -e 'shiny::runApp("R", launch.browser=TRUE)')
# Uses the same engine/spec as the Python side: R/volcano_engine.R + spec/*.json
# =============================================================================
options(volcano.skill_dir = normalizePath(file.path(getwd(), ".."), mustWork = FALSE))
if (!file.exists(file.path(getOption("volcano.skill_dir"), "spec", "templates.json"))) {
  options(volcano.skill_dir = normalizePath(getwd(), mustWork = FALSE))
}
source(file.path(getOption("volcano.skill_dir"), "R", "volcano_engine.R"), local = FALSE)
suppressWarnings(suppressPackageStartupMessages({
  library(shiny)
  library(bslib)
}))

SKILL_DIR <- getOption("volcano.skill_dir")
studio_assets <- file.path(SKILL_DIR, "..", "..", "..", "..", "src", "workspace")
studio_css <- paste(vapply(c("theme.css", "studio-theme.css"), function(name) paste(readLines(file.path(studio_assets, name), warn = FALSE), collapse = "\n"), character(1)), collapse = "\n")
TPL <- volcano_templates()
choices <- setNames(TPL$id, sprintf("#%02d  %s %d · %s (♥%d)", TPL$rank, TPL$journal, TPL$year, TPL$name, TPL$likes))

num_or_null <- function(x) if (is.null(x) || is.na(x)) NULL else x
txt <- function(id, label, ...) textInput(id, label, ...)

ui <- page_sidebar(
  title = "美图复现 · 火山图交互调参",
  theme = bs_theme(version = 5, bg = "#ffffff", fg = "#0f1115", primary = "#55745d", secondary = "#f5f6f7", base_font = "system-ui"),
  tags$head(tags$style(HTML(studio_css)), tags$script(HTML(paste(readLines(file.path(studio_assets, "theme.js"), warn = FALSE), collapse = "\n")))),
  sidebar = sidebar(width = 380,
    accordion(open = c("模板与数据"),
      accordion_panel("模板与数据",
        selectInput("tpl", "参考图模板（按归档收藏数排序）", choices = choices),
        fileInput("file", "上传差异分析结果（CSV / TSV；留空 = 模板示例数据）", accept = c(".csv", ".tsv", ".txt")),
        uiOutput("mapping_ui"),
        selectInput("y_kind", "纵轴列的含义", c("自动识别" = "", "P 值 / FDR（0–1）" = "p", "已是 −log10(P)" = "neglog10")),
        fluidRow(column(6, numericInput("n1", "组 1 样本数", NA, min = 1)), column(6, numericInput("n2", "组 2 样本数", NA, min = 1))),
        checkboxInput("paired", "配对设计", FALSE)
      ),
      accordion_panel("阈值与参考线",
        fluidRow(column(6, numericInput("x_cutoff", "|log2FC| 阈值", 1, step = 0.05)), column(6, numericInput("y_cutoff", "−log10(P) 阈值", 1.301, step = 0.1))),
        fluidRow(column(6, checkboxInput("show_vlines", "竖线 ±阈值", TRUE)), column(6, checkboxInput("show_hline", "横线 P 阈值", TRUE))),
        fluidRow(column(6, checkboxInput("vline_at_zero", "x = 0 竖线", FALSE)),
                 column(6, selectInput("cutoff_linetype", NULL, c("dashed", "longdash", "dotted", "solid"))))
      ),
      accordion_panel("颜色与散点",
        fluidRow(column(4, txt("col_up", "上调")), column(4, txt("col_down", "下调")), column(4, txt("col_ns", "非显著"))),
        fluidRow(column(6, txt("col_highlight", "高亮")), column(6, selectInput("highlight_style", "高亮样式", c("none", "ring", "diamond", "filled")))),
        sliderInput("point_size", "点直径 (pt)", 0.5, 14, 3, step = 0.1),
        fluidRow(column(6, sliderInput("point_alpha", "显著点透明度", 0.1, 1, 0.85, step = 0.05)),
                 column(6, sliderInput("ns_point_scale", "非显著点相对大小", 0.2, 1.5, 0.85, step = 0.05)))
      ),
      accordion_panel("基因标签",
        fluidRow(column(6, numericInput("top_n_labels", "自动标注 Top N", 10, min = 0, max = 300)),
                 column(6, numericInput("label_size", "标签字号 (pt)", 7, min = 3, max = 20, step = 0.2))),
        txt("label_genes", "额外标注的基因（逗号分隔）"),
        selectInput("label_style", "标签样式", c("引线文字" = "repel_text", "带框引线" = "repel_box", "紧贴点的文字" = "plain")),
        fluidRow(column(6, checkboxInput("label_italic", "斜体", FALSE)), column(6, checkboxInput("label_bold", "粗体", FALSE)))
      ),
      accordion_panel("文字（支持 _{下标} ^{上标} *斜体* 与 {n_up} {n_down} {n_total} 等占位符）",
        txt("title", "标题"), txt("xlab", "X 轴标题"), txt("ylab", "Y 轴标题"),
        fluidRow(column(4, txt("leg_up", "图例·上调")), column(4, txt("leg_down", "图例·下调")), column(4, txt("leg_ns", "图例·NS"))),
        fluidRow(column(6, txt("legend_title", "图例标题")), column(6, selectInput("legend", "图例位置", c("none", "right", "bottom", "inline_topright", "inline_bottomleft")))),
        fluidRow(column(6, txt("corner_left", "左上角组名")), column(6, txt("corner_right", "右上角组名"))),
        txt("footnote", "脚注（如 total = {n_total} variables）")
      ),
      accordion_panel("字号、边框与尺寸",
        fluidRow(column(4, numericInput("tick_size", "刻度", 7, step = 0.2)), column(4, numericInput("axis_title_size", "轴标题", 8, step = 0.2)),
                 column(4, numericInput("title_size", "标题", 9, step = 0.2))),
        fluidRow(column(6, selectInput("frame", "边框", c("classic", "box"))), column(6, numericInput("axis_line_width", "线宽 (pt)", 0.6, step = 0.1))),
        fluidRow(column(6, numericInput("width", "宽 (inch)", 3.4, step = 0.1)), column(6, numericInput("height", "高 (inch)", 2.9, step = 0.1))),
        fluidRow(column(3, numericInput("xmin", "x 最小", NA)), column(3, numericInput("xmax", "x 最大", NA)),
                 column(3, numericInput("ymin", "y 最小", NA)), column(3, numericInput("ymax", "y 最大", NA))),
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
    tryCatch(.vk_read_table(src)$headers, error = function(e) character(0))
  })
  output$mapping_ui <- renderUI({
    h <- headers(); ch <- c("自动" = "", setNames(h, ifelse(nzchar(h), h, "(行名)")))
    tagList(fluidRow(column(4, selectInput("col_feature", "基因列", ch)), column(4, selectInput("col_x", "效应量列", ch)), column(4, selectInput("col_y", "显著性列", ch))))
  })

  observeEvent(input$tpl, {
    p <- resolve_params(input$tpl, NULL, demo = FALSE)
    for (k in c("x_cutoff", "y_cutoff", "top_n_labels", "label_size", "tick_size", "axis_title_size", "title_size", "axis_line_width", "width", "height"))
      updateNumericInput(session, k, value = as.numeric(p[[k]]))
    for (k in c("point_size", "point_alpha", "ns_point_scale")) updateSliderInput(session, k, value = as.numeric(p[[k]]))
    for (k in c("show_vlines", "show_hline", "vline_at_zero", "label_italic", "label_bold")) updateCheckboxInput(session, k, value = isTRUE(p[[k]]))
    for (k in c("col_up", "col_down", "col_ns", "col_highlight", "title", "xlab", "ylab", "footnote", "legend_title")) updateTextInput(session, k, value = p[[k]] %||% "")
    updateTextInput(session, "label_genes", value = "")
    for (k in c("cutoff_linetype", "highlight_style", "label_style", "legend", "frame")) updateSelectInput(session, k, selected = p[[k]])
    ll <- p$legend_labels %||% list()
    updateTextInput(session, "leg_up", value = ll$up %||% ""); updateTextInput(session, "leg_down", value = ll$down %||% ""); updateTextInput(session, "leg_ns", value = ll$ns %||% "")
    cl <- p$corner_labels %||% list()
    updateTextInput(session, "corner_left", value = cl$left %||% ""); updateTextInput(session, "corner_right", value = cl$right %||% "")
    for (k in c("xmin", "xmax", "ymin", "ymax")) updateNumericInput(session, k, value = NA)
  }, priority = 10)

  dat <- reactive({
    src <- raw_text() %||% file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
    design <- if (!is.na(input$n1 %||% NA) && !is.na(input$n2 %||% NA)) list(n_group1 = input$n1, n_group2 = input$n2, paired = input$paired) else NULL
    tryCatch(load_volcano_data(src, col_feature = if (nzchar(input$col_feature %||% "")) input$col_feature else NULL,
                               col_x = if (nzchar(input$col_x %||% "")) input$col_x else NULL,
                               col_y = if (nzchar(input$col_y %||% "")) input$col_y else NULL,
                               y_kind = if (nzchar(input$y_kind %||% "")) input$y_kind else NULL, design = design),
             error = function(e) list(error = conditionMessage(e)))
  })

  user_params <- reactive({
    base <- resolve_params(input$tpl, NULL)
    ll <- list(); for (k in c("up", "down", "ns")) { v <- input[[paste0("leg_", k)]]; if (!is.null(v) && nzchar(v)) ll[[k]] <- v }
    cl <- base$corner_labels %||% list()
    if (!is.null(input$corner_left)) cl$left <- if (nzchar(input$corner_left)) input$corner_left else NULL
    if (!is.null(input$corner_right)) cl$right <- if (nzchar(input$corner_right)) input$corner_right else NULL
    pr <- list(
      x_cutoff = input$x_cutoff, y_cutoff = input$y_cutoff, show_vlines = input$show_vlines, show_hline = input$show_hline,
      vline_at_zero = input$vline_at_zero, cutoff_linetype = input$cutoff_linetype,
      col_up = input$col_up, col_down = input$col_down, col_ns = input$col_ns, col_highlight = input$col_highlight, highlight_style = input$highlight_style,
      point_size = input$point_size, point_alpha = input$point_alpha, ns_point_scale = input$ns_point_scale,
      top_n_labels = input$top_n_labels, label_size = input$label_size, label_genes = input$label_genes, label_style = input$label_style,
      label_italic = input$label_italic, label_bold = input$label_bold,
      title = input$title, xlab = input$xlab, ylab = input$ylab, legend_title = input$legend_title, legend = input$legend, footnote = input$footnote,
      tick_size = input$tick_size, axis_title_size = input$axis_title_size, title_size = input$title_size, frame = input$frame,
      axis_line_width = input$axis_line_width, width = input$width, height = input$height
    )
    if (length(ll)) pr$legend_labels <- ll
    if (length(cl)) pr$corner_labels <- cl
    if (!is.na(input$xmin %||% NA) && !is.na(input$xmax %||% NA)) pr$xlim <- list(input$xmin, input$xmax)
    if (!is.na(input$ymin %||% NA) && !is.na(input$ymax %||% NA)) pr$ylim <- list(input$ymin, input$ymax)
    pr <- Filter(Negate(is.null), pr)
    # keep only values that differ from the template (so exported scripts stay short)
    pr[vapply(names(pr), function(k) !identical(pr[[k]], base[[k]]) && !(is.numeric(pr[[k]]) && is.numeric(base[[k]]) && isTRUE(all.equal(pr[[k]], base[[k]]))), TRUE)]
  })
  use_demo_axes <- reactive(is.null(input$file))

  result <- reactive({
    d <- dat(); if (!is.null(d$error)) return(list(error = d$error))
    tryCatch(plot_volcano(d$data, input$tpl, user_params(), demo = use_demo_axes()), error = function(e) list(error = conditionMessage(e)))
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
    if (!is.null(r$error)) { png(f, 600, 200); plot.new(); text(0.5, 0.5, r$error, cex = 0.8); dev.off() } else save_volcano(r, f, dpi = 170)
    list(src = f, contentType = "image/png", style = "max-width:100%; height:auto;")
  }, deleteFile = TRUE)

  output$original <- renderImage({
    t <- get_template(input$tpl)
    f <- file.path(SKILL_DIR, "..", "..", "volcano", paste0("plot_", t$plot_id), "figure.webp")
    if (file.exists(f)) list(src = f, contentType = "image/webp", style = "max-width:100%; height:auto;") else list(src = file.path(SKILL_DIR, "..", "reference-unavailable.svg"), contentType = "image/svg+xml", alt = "此安装包未附此预览，请按论文来源查看原图", style = "max-width:100%; height:auto;")
  }, deleteFile = FALSE)

  output$diag <- renderText({
    d <- dat(); r <- result(); t <- get_template(input$tpl)
    if (!is.null(d$error)) return(d$error)
    paste0(
      "来源: ", t$journal, " ", t$year, " ", t$figure_panel, "  doi:", t$doi, "\n",
      "复现方式: 数据=", t$provenance$data, "  样式=", t$provenance$style, "\n",
      if (!is.null(t$provenance$code_repo)) paste0("代码仓库: ", t$provenance$code_repo, "\n") else "",
      "列映射: feature=", d$diag$mapped_columns$feature_id, "  x=", d$diag$mapped_columns$x_val, "  y=", d$diag$mapped_columns$y_val, " (", d$diag$y_kind, ")\n",
      "有效行: ", d$diag$n_rows, " / ", d$diag$n_input_rows, "\n",
      if (is.null(r$error)) paste0("计数: up=", r$counts$n_up, "  down=", r$counts$n_down, "  ns=", r$counts$n_ns, "   版式=", r$layout, "\n",
                                   "已标注: ", paste(utils::head(r$labelled, 30), collapse = ", ")) else r$error)
  })

  make_dl <- function(ext) downloadHandler(
    filename = function() paste0(input$tpl, ".", ext),
    content = function(file) save_volcano(result(), file, dpi = 300)
  )
  output$dl_pdf <- make_dl("pdf"); output$dl_png <- make_dl("png"); output$dl_svg <- make_dl("svg")
  output$dl_r <- downloadHandler(
    filename = function() paste0("reproduce_", input$tpl, ".R"),
    content = function(file) {
      data_name <- if (!is.null(input$file)) input$file$name else file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
      mapping <- list(col_feature = input$col_feature, col_x = input$col_x, col_y = input$col_y, y_kind = input$y_kind)
      mapping <- Filter(function(v) !is.null(v) && nzchar(v), mapping)
      design <- if (!is.na(input$n1 %||% NA) && !is.na(input$n2 %||% NA)) list(n_group1 = input$n1, n_group2 = input$n2, paired = input$paired) else list()
      p <- user_params(); if (use_demo_axes()) for (k in names(get_template(input$tpl)$demo_overrides)) if (is.null(p[[k]])) p[[k]] <- get_template(input$tpl)$demo_overrides[[k]]
      writeLines(generate_r_script_from_shiny(input$tpl, p, data_name, mapping, design), file, useBytes = TRUE)
    }
  )
}

# standalone script (engine + spec embedded), identical in structure to python generate_r_script()
generate_r_script_from_shiny <- function(tid, params, data_path, mapping, design) {
  t <- get_template(tid)
  eng <- paste(readLines(file.path(SKILL_DIR, "R", "volcano_engine.R"), encoding = "UTF-8", warn = FALSE), collapse = "\n")
  eng <- strsplit(eng, "# ==== END OF ENGINE ====", fixed = TRUE)[[1]][1]
  spec <- list(spec_version = volcano_spec()$spec_version, defaults = volcano_spec()$defaults, templates = list(t))
  q <- function(x) deparse(x, width.cutoff = 500L)
  js <- function(x) q(as.character(jsonlite::toJSON(x, auto_unbox = TRUE, null = "null", digits = NA)))
  map_args <- if (length(mapping)) paste0(", ", paste(sprintf("%s = %s", names(mapping), vapply(mapping, q, "")), collapse = ", ")) else ""
  paste0(
    "#!/usr/bin/env Rscript\n# Reproducible volcano plot — ds-science plot-volcano (spec ", volcano_spec()$spec_version, ")\n",
    "# Template : ", tid, " (rank ", t$rank, ", Source figure #", t$plot_id, ")\n# Source   : ", t$journal, " ", t$year, " ", t$figure_panel, "  https://doi.org/", t$doi, "\n",
    "# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork. Standalone: engine + spec embedded.\n\n",
    eng,
    "\n.VOLCANO_SPEC <- jsonlite::fromJSON(", js(spec), ", simplifyVector = FALSE)\n",
    ".VOLCANO_ALIASES <- jsonlite::fromJSON(", js(volcano_aliases()), ", simplifyVector = FALSE)\n\n",
    "DATA_PATH   <- ", q(data_path), "\nTEMPLATE_ID <- ", q(tid), "\n",
    "DESIGN      <- jsonlite::fromJSON(", js(if (length(design)) design else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n",
    "PARAMS      <- jsonlite::fromJSON(", js(if (length(params)) params else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n\n",
    "dat <- load_volcano_data(DATA_PATH", map_args, ", design = if (length(DESIGN)) DESIGN else NULL)\n",
    "for (w in dat$diag$warnings) message(\"WARNING: \", w)\n",
    "res <- plot_volcano(dat$data, TEMPLATE_ID, PARAMS)\n",
    "for (ext in c(\"pdf\", \"png\", \"svg\")) save_volcano(res, paste0(\"volcano_\", TEMPLATE_ID, \".\", ext))\n",
    "message(\"counts: up=\", res$counts$n_up, \" down=\", res$counts$n_down, \" ns=\", res$counts$n_ns)\n")
}

shinyApp(ui, server)
