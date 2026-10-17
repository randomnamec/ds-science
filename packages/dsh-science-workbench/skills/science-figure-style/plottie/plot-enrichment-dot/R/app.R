# =============================================================================
# ds-science Enrichment Dot Studio (R Shiny) — interactive adjustment of the 10 reference figure templates
# Run:  shiny::runApp("<skill>/R")      (or Rscript -e 'shiny::runApp("R", launch.browser=TRUE)')
# Uses the same engine/spec as the Python side: R/enrichment_dot_engine.R + spec/*.json
# =============================================================================
options(enrichment_dot.skill_dir = normalizePath(file.path(getwd(), ".."), mustWork = FALSE))
if (!file.exists(file.path(getOption("enrichment_dot.skill_dir"), "spec", "templates.json"))) {
  options(enrichment_dot.skill_dir = normalizePath(getwd(), mustWork = FALSE))
}
source(file.path(getOption("enrichment_dot.skill_dir"), "R", "enrichment_dot_engine.R"), local = FALSE)
suppressWarnings(suppressPackageStartupMessages({
  library(shiny)
  library(bslib)
}))

SKILL_DIR <- getOption("enrichment_dot.skill_dir")
studio_assets <- file.path(SKILL_DIR, "..", "..", "..", "..", "src", "workspace")
studio_css <- paste(vapply(c("theme.css", "studio-theme.css"), function(name) paste(readLines(file.path(studio_assets, name), warn = FALSE), collapse = "\n"), character(1)), collapse = "\n")
TPL <- enrichment_dot_templates()
choices <- setNames(TPL$id, sprintf("#%02d  %s %d · %s (♥%d)", TPL$rank, TPL$journal, TPL$year, TPL$name, TPL$likes))

txt <- function(id, label, ...) textInput(id, label, ...)

ui <- page_sidebar(
  title = "美图复现 · 富集气泡图交互调参",
  theme = bs_theme(version = 5, bg = "#ffffff", fg = "#0f1115", primary = "#55745d", secondary = "#f5f6f7", base_font = "system-ui"),
  tags$head(tags$style(HTML(studio_css)), tags$script(HTML(paste(readLines(file.path(studio_assets, "theme.js"), warn = FALSE), collapse = "\n")))),
  sidebar = sidebar(width = 390,
    accordion(open = c("模板与数据"),
      accordion_panel("模板与数据",
        selectInput("tpl", "参考图模板（按归档收藏数排序）", choices = choices),
        fileInput("file", "上传富集/点图结果（CSV / TSV；留空 = 模板示例数据）", accept = c(".csv", ".tsv", ".txt")),
        uiOutput("mapping_ui"),
        fluidRow(
          column(4, numericInput("gene_list_size", "前景基因数", NA, min = 1)),
          column(4, numericInput("n1", "组 1 样本数", NA, min = 1)),
          column(4, numericInput("n2", "组 2 样本数", NA, min = 1))
        )
      ),
      accordion_panel("气泡大小与显著性",
        fluidRow(
          column(4, numericInput("size_min", "最小直径(pt)", 2.0, step = 0.2)),
          column(4, numericInput("size_max", "最大直径(pt)", 12.0, step = 0.2)),
          column(4, numericInput("top_n_terms", "Top N 通路", 45, min = 1))
        ),
        fluidRow(
          column(4, sliderInput("point_alpha", "透明度", 0.1, 1.0, 1.0, step = 0.05)),
          column(4, numericInput("point_edge_width", "描边宽(pt)", 0.6, step = 0.1)),
          column(4, txt("point_edge_color", "描边色", "#222222"))
        ),
        fluidRow(
          column(6, checkboxInput("size_invert", "反转大小映射", FALSE)),
          column(6, checkboxInput("size_legend_open", "空心大小图例", FALSE))
        )
      ),
      accordion_panel("色彩映射 (Colorbar / 渐变)",
        fluidRow(
          column(4, txt("col_low", "低值色", "#2166AC")),
          column(4, txt("col_mid", "中值色", "#F7F7F7")),
          column(4, txt("col_high", "高值色", "#B2182B"))
        ),
        fluidRow(
          column(6, numericInput("vmin", "色标下限 vmin", NA, step = 0.1)),
          column(6, numericInput("vmax", "色标上限 vmax", NA, step = 0.1))
        ),
        checkboxInput("color_invert", "反转色标方向", FALSE)
      ),
      accordion_panel("文字与图例（支持 _{下标} ^{上标} *斜体*）",
        txt("title", "标题"),
        fluidRow(column(6, txt("xlab", "X 轴标题")), column(6, txt("ylab", "Y 轴标题"))),
        fluidRow(column(6, txt("cbar_title", "色标标题")), column(6, txt("size_title", "大小图例标题"))),
        fluidRow(
          column(6, selectInput("legend", "图例位置", c("right", "bottom", "none"))),
          column(6, selectInput("x_axis_pos", "X 轴位置", c("bottom", "top")))
        ),
        txt("footnote", "脚注")
      ),
      accordion_panel("字号、边框与尺寸",
        fluidRow(
          column(3, numericInput("tick_size", "刻度", 7.5, step = 0.2)),
          column(3, numericInput("axis_title_size", "轴标", 8.5, step = 0.2)),
          column(3, numericInput("title_size", "标题", 10.0, step = 0.2)),
          column(3, numericInput("legend_size", "图例", 7.5, step = 0.2))
        ),
        fluidRow(
          column(4, numericInput("x_tick_angle", "X 旋转角", 45, step = 5)),
          column(4, selectInput("frame", "边框", c("box", "classic", "none"))),
          column(4, numericInput("axis_line_width", "线宽(pt)", 0.8, step = 0.1))
        ),
        fluidRow(
          column(6, checkboxInput("grid", "显示网格", FALSE)),
          column(6, checkboxInput("y_italic", "Y 轴斜体（基因名）", FALSE))
        ),
        fluidRow(
          column(6, numericInput("width", "宽 (inch)", 5.6, step = 0.1)),
          column(6, numericInput("height", "高 (inch)", 4.4, step = 0.1))
        )
      )
    )
  ),
  layout_columns(col_widths = c(7, 5),
    card(card_header(div("实时预览（按导出尺寸渲染，所见即所得）",
                         div(class = "float-end",
                             downloadButton("dl_pdf", "PDF", class = "btn-sm"),
                             downloadButton("dl_png", "PNG", class = "btn-sm"),
                             downloadButton("dl_svg", "SVG", class = "btn-sm"),
                             downloadButton("dl_r", "R 脚本", class = "btn-sm btn-success")))),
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
    tryCatch(.ed_read_table(src)$headers, error = function(e) character(0))
  })
  output$mapping_ui <- renderUI({
    h <- headers(); ch <- c("自动" = "", setNames(h, ifelse(nzchar(h), h, "(行名)")))
    tagList(
      fluidRow(column(6, selectInput("col_term", "通路/基因列 (term)", ch)), column(6, selectInput("col_x", "横轴/富集比列 (x_val)", ch))),
      fluidRow(column(6, selectInput("col_color", "颜色列 (color_val)", ch)), column(6, selectInput("col_size", "大小列 (size_val)", ch))),
      fluidRow(column(6, selectInput("col_cluster", "分组/簇列 (cluster)", ch)), column(6, selectInput("col_category", "分类列 (category)", ch)))
    )
  })

  observeEvent(input$tpl, {
    p <- resolve_params(input$tpl, NULL, demo = FALSE)
    for (k in c("size_min", "size_max", "top_n_terms", "point_edge_width", "vmin", "vmax", "tick_size", "axis_title_size", "title_size", "legend_size", "x_tick_angle", "axis_line_width", "width", "height")) {
      updateNumericInput(session, k, value = if (is.null(p[[k]])) NA else as.numeric(p[[k]]))
    }
    updateSliderInput(session, "point_alpha", value = as.numeric(p$point_alpha %||% 1.0))
    for (k in c("size_invert", "size_legend_open", "color_invert", "grid", "y_italic")) {
      updateCheckboxInput(session, k, value = isTRUE(p[[k]]))
    }
    for (k in c("col_low", "col_mid", "col_high", "point_edge_color", "title", "xlab", "ylab", "cbar_title", "size_title", "footnote")) {
      updateTextInput(session, k, value = p[[k]] %||% "")
    }
    for (k in c("legend", "x_axis_pos", "frame")) {
      updateSelectInput(session, k, selected = p[[k]])
    }
  }, priority = 10)

  dat <- reactive({
    src <- raw_text() %||% file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
    design <- list()
    if (!is.na(input$gene_list_size %||% NA)) design$gene_list_size <- input$gene_list_size
    if (!is.na(input$n1 %||% NA) && !is.na(input$n2 %||% NA)) {
      design$n_group1 <- input$n1; design$n_group2 <- input$n2
    }
    tryCatch(
      load_enrichment_dot_data(
        src,
        col_term = if (nzchar(input$col_term %||% "")) input$col_term else NULL,
        col_x = if (nzchar(input$col_x %||% "")) input$col_x else NULL,
        col_color = if (nzchar(input$col_color %||% "")) input$col_color else NULL,
        col_size = if (nzchar(input$col_size %||% "")) input$col_size else NULL,
        col_category = if (nzchar(input$col_category %||% "")) input$col_category else NULL,
        col_cluster = if (nzchar(input$col_cluster %||% "")) input$col_cluster else NULL,
        design = if (length(design)) design else NULL
      ),
      error = function(e) list(error = conditionMessage(e))
    )
  })

  user_params <- reactive({
    base <- resolve_params(input$tpl, NULL)
    pr <- list(
      size_min = input$size_min, size_max = input$size_max, top_n_terms = input$top_n_terms,
      point_alpha = input$point_alpha, point_edge_width = input$point_edge_width, point_edge_color = input$point_edge_color,
      size_invert = input$size_invert, size_legend_open = input$size_legend_open,
      col_low = input$col_low, col_mid = input$col_mid, col_high = input$col_high,
      vmin = if (is.na(input$vmin %||% NA)) NULL else input$vmin,
      vmax = if (is.na(input$vmax %||% NA)) NULL else input$vmax,
      color_invert = input$color_invert,
      title = input$title, xlab = input$xlab, ylab = input$ylab,
      cbar_title = input$cbar_title, size_title = input$size_title,
      legend = input$legend, x_axis_pos = input$x_axis_pos, footnote = input$footnote,
      tick_size = input$tick_size, axis_title_size = input$axis_title_size,
      title_size = input$title_size, legend_size = input$legend_size,
      x_tick_angle = input$x_tick_angle, frame = input$frame, axis_line_width = input$axis_line_width,
      grid = input$grid, y_italic = input$y_italic, width = input$width, height = input$height
    )
    if (!identical(pr$col_low, base$col_low) || !identical(pr$col_mid, base$col_mid) || !identical(pr$col_high, base$col_high)) {
      pr$cmap_colors <- list(pr$col_low %||% base$col_low, pr$col_mid %||% base$col_mid, pr$col_high %||% base$col_high)
    }
    pr <- Filter(Negate(is.null), pr)
    pr[vapply(names(pr), function(k) !identical(pr[[k]], base[[k]]) && !(is.numeric(pr[[k]]) && is.numeric(base[[k]]) && isTRUE(all.equal(pr[[k]], base[[k]]))), TRUE)]
  })
  use_demo_axes <- reactive(is.null(input$file))

  result <- reactive({
    d <- dat(); if (!is.null(d$error)) return(list(error = d$error))
    tryCatch(plot_enrichment_dot(d$data, input$tpl, user_params(), demo = use_demo_axes()), error = function(e) list(error = conditionMessage(e)))
  }) |> debounce(400)

  output$guard_banner <- renderUI({
    d <- dat()
    if (!is.null(d$error)) return(div(class = "alert alert-danger", strong("数据无法映射："), d$error))
    lvl <- d$diag$design_check$level
    msgs <- c(d$diag$warnings, result()$warnings)
    cls <- if (identical(lvl, "block")) "alert-danger" else if (length(msgs)) "alert-warning" else "alert-success"
    if (!length(msgs)) return(div(class = "alert alert-success py-1", "数据检查通过。"))
    div(class = paste("alert py-1", cls), tags$ul(class = "mb-0", lapply(msgs, tags$li)))
  })

  output$preview <- renderImage({
    r <- result()
    f <- tempfile(fileext = ".png")
    if (!is.null(r$error)) { png(f, 600, 200); plot.new(); text(0.5, 0.5, r$error, cex = 0.8); dev.off() } else save_enrichment_dot(r, f, dpi = 170)
    list(src = f, contentType = "image/png", style = "max-width:100%; height:auto;")
  }, deleteFile = TRUE)

  output$original <- renderImage({
    t <- get_template(input$tpl)
    rel <- t$original_relpath %||% file.path("enrichment_dot", paste0("plot_", t$plot_id), "figure.webp")
    f <- file.path(SKILL_DIR, "..", "..", rel)
    if (file.exists(f)) list(src = f, contentType = "image/webp", style = "max-width:100%; height:auto;") else list(src = file.path(SKILL_DIR, "..", "reference-unavailable.svg"), contentType = "image/svg+xml", alt = "此安装包未附此预览，请按论文来源查看原图", style = "max-width:100%; height:auto;")
  }, deleteFile = FALSE)

  output$diag <- renderText({
    d <- dat(); r <- result(); t <- get_template(input$tpl)
    if (!is.null(d$error)) return(d$error)
    paste0(
      "来源: ", t$journal, " ", t$year, " ", t$figure_panel, "  doi:", t$doi, "\n",
      "复现方式: 数据=", t$provenance$data, "  样式=", t$provenance$style, "\n",
      "列映射: term=", d$diag$mapped_columns$term, "  x=", d$diag$mapped_columns$x_val,
      "  color=", d$diag$mapped_columns$color_val, "  size=", d$diag$mapped_columns$size_val, "\n",
      "有效行: ", d$diag$n_rows, "（过滤缺失 ", d$diag$n_dropped, "）\n",
      if (is.null(r$error)) paste0("统计: terms=", r$counts$n_terms, "  clusters=", r$counts$n_clusters, "  dots=", r$counts$n_dots, "   版式=", r$layout) else r$error
    )
  })

  make_dl <- function(ext) downloadHandler(
    filename = function() paste0(input$tpl, ".", ext),
    content = function(file) save_enrichment_dot(result(), file, dpi = 300)
  )
  output$dl_pdf <- make_dl("pdf"); output$dl_png <- make_dl("png"); output$dl_svg <- make_dl("svg")
  output$dl_r <- downloadHandler(
    filename = function() paste0("reproduce_", input$tpl, ".R"),
    content = function(file) {
      data_name <- if (!is.null(input$file)) input$file$name else file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
      mapping <- list(col_term = input$col_term, col_x = input$col_x, col_color = input$col_color, col_size = input$col_size,
                      col_cluster = input$col_cluster, col_category = input$col_category)
      mapping <- Filter(function(v) !is.null(v) && nzchar(v), mapping)
      design <- list()
      if (!is.na(input$gene_list_size %||% NA)) design$gene_list_size <- input$gene_list_size
      if (!is.na(input$n1 %||% NA) && !is.na(input$n2 %||% NA)) { design$n_group1 <- input$n1; design$n_group2 <- input$n2 }
      p <- user_params(); if (use_demo_axes()) for (k in names(get_template(input$tpl)$demo_overrides)) if (is.null(p[[k]])) p[[k]] <- get_template(input$tpl)$demo_overrides[[k]]
      writeLines(generate_r_script_from_shiny(input$tpl, p, data_name, mapping, design), file, useBytes = TRUE)
    }
  )
}

generate_r_script_from_shiny <- function(tid, params, data_path, mapping, design) {
  t <- get_template(tid)
  eng <- paste(readLines(file.path(SKILL_DIR, "R", "enrichment_dot_engine.R"), encoding = "UTF-8", warn = FALSE), collapse = "\n")
  eng <- strsplit(eng, "# ==== END OF ENGINE ====", fixed = TRUE)[[1]][1]
  spec <- list(spec_version = enrichment_dot_spec()$spec_version, defaults = enrichment_dot_spec()$defaults, templates = list(t))
  q <- function(x) deparse(x, width.cutoff = 500L)
  js <- function(x) q(as.character(jsonlite::toJSON(x, auto_unbox = TRUE, null = "null", digits = NA)))
  map_args <- if (length(mapping)) paste0(", ", paste(sprintf("%s = %s", names(mapping), vapply(mapping, q, "")), collapse = ", ")) else ""
  paste0(
    "#!/usr/bin/env Rscript\n# Reproducible enrichment dot plot — ds-science plot-enrichment-dot (spec ", enrichment_dot_spec()$spec_version, ")\n",
    "# Template : ", tid, " (rank ", t$rank, ", Source figure #", t$plot_id, ")\n# Source   : ", t$journal, " ", t$year, " ", t$figure_panel, "  https://doi.org/", t$doi, "\n",
    "# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork. Standalone: engine + spec embedded.\n\n",
    eng,
    "\n.EDOT_SPEC <- jsonlite::fromJSON(", js(spec), ", simplifyVector = FALSE)\n",
    ".EDOT_ALIASES <- jsonlite::fromJSON(", js(enrichment_dot_aliases()), ", simplifyVector = FALSE)\n\n",
    "DATA_PATH   <- ", q(data_path), "\nTEMPLATE_ID <- ", q(tid), "\n",
    "DESIGN      <- jsonlite::fromJSON(", js(if (length(design)) design else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n",
    "PARAMS      <- jsonlite::fromJSON(", js(if (length(params)) params else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n\n",
    "dat <- load_enrichment_dot_data(DATA_PATH", map_args, ", design = if (length(DESIGN)) DESIGN else NULL)\n",
    "for (w in dat$diag$warnings) message(\"WARNING: \", w)\n",
    "res <- plot_enrichment_dot(dat$data, TEMPLATE_ID, PARAMS)\n",
    "for (ext in c(\"pdf\", \"png\", \"svg\")) save_enrichment_dot(res, paste0(\"enrichment_dot_\", TEMPLATE_ID, \".\", ext))\n",
    "message(\"counts: terms=\", res$counts$n_terms, \" clusters=\", res$counts$n_clusters, \" dots=\", res$counts$n_dots)\n"
  )
}

shinyApp(ui, server)
