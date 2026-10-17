# =============================================================================
# ds-science GSEA Studio (R Shiny) — interactive adjustment of the 10 reference figure templates
# Run:  shiny::runApp("<skill>/R")      (or Rscript -e 'shiny::runApp("R", launch.browser=TRUE)')
# Uses the same engine/spec as the Python side: R/gsea_engine.R + spec/*.json
# =============================================================================
options(gsea.skill_dir = normalizePath(file.path(getwd(), ".."), mustWork = FALSE))
if (!file.exists(file.path(getOption("gsea.skill_dir"), "spec", "templates.json"))) {
  options(gsea.skill_dir = normalizePath(getwd(), mustWork = FALSE))
}
source(file.path(getOption("gsea.skill_dir"), "R", "gsea_engine.R"), local = FALSE)
suppressWarnings(suppressPackageStartupMessages({
  library(shiny)
  library(bslib)
}))

SKILL_DIR <- getOption("gsea.skill_dir")
studio_assets <- file.path(SKILL_DIR, "..", "..", "..", "..", "src", "workspace")
studio_css <- paste(vapply(c("theme.css", "studio-theme.css"), function(name) paste(readLines(file.path(studio_assets, name), warn = FALSE), collapse = "\n"), character(1)), collapse = "\n")
TPL <- gsea_templates()
choices <- setNames(TPL$id, sprintf("#%02d  %s %d · %s (♥%d)", TPL$rank, TPL$journal, TPL$year, TPL$name, TPL$likes))

num_or_null <- function(x) if (is.null(x) || is.na(x)) NULL else x
txt <- function(id, label, ...) textInput(id, label, ...)

ui <- page_sidebar(
  title = "美图复现 · GSEA交互调参",
  theme = bs_theme(version = 5, bg = "#ffffff", fg = "#0f1115", primary = "#55745d", secondary = "#f5f6f7", base_font = "system-ui"),
  tags$head(tags$style(HTML(studio_css)), tags$script(HTML(paste(readLines(file.path(studio_assets, "theme.js"), warn = FALSE), collapse = "\n")))),
  sidebar = sidebar(width = 385,
    accordion(open = c("模板与数据"),
      accordion_panel("模板与数据",
        selectInput("tpl", "参考图模板（按归档收藏数与浏览量排序）", choices = choices),
        fileInput("file", "上传 GSEA 结果（fgsea / clusterProfiler / gseapy / 运行曲线 TSV/CSV；留空 = 模板示例数据）", accept = c(".csv", ".tsv", ".txt")),
        uiOutput("mapping_ui"),
        fluidRow(
          column(6, numericInput("n_genes_ranked", "预排序基因总数", NA, min = 1)),
          column(6, txt("ranking_metric", "排序指标", placeholder = "log2FC / Signal2Noise"))
        )
      ),
      accordion_panel("阈值与曲线/气泡样式",
        fluidRow(
          column(6, numericInput("fdr_cutoff", "FDR 显著性阈值", 0.05, step = 0.01)),
          column(6, numericInput("nes_cutoff", "|NES| 阈值", 0.0, step = 0.1))
        ),
        fluidRow(
          column(4, numericInput("curve_width", "曲线宽 (pt)", 1.7, step = 0.1)),
          column(4, numericInput("barcode_width", "条码宽 (pt)", 0.6, step = 0.05)),
          column(4, numericInput("stem_width", "棒棒糖杆宽", 1.1, step = 0.1))
        )
      ),
      accordion_panel("配色与散点大小",
        fluidRow(
          column(4, txt("col_up", "正富集/上调")),
          column(4, txt("col_down", "负富集/下调")),
          column(4, txt("col_ns", "中间/NS"))
        ),
        fluidRow(
          column(6, txt("col_highlight", "高亮/主曲线")),
          column(6, sliderInput("point_size", "点直径 (pt)", 1.0, 14.0, 4.5, step = 0.2))
        ),
        fluidRow(
          column(6, numericInput("bubble_min_size", "最小气泡 (pt)", 2.5, step = 0.2)),
          column(6, numericInput("bubble_max_size", "最大气泡 (pt)", 9.5, step = 0.5))
        )
      ),
      accordion_panel("文字与统计标注（支持 {pathway} {nes} {pval} {fdr} {n_up} {n_down}）",
        txt("title", "标题"),
        fluidRow(column(6, txt("xlab", "X 轴标题")), column(6, txt("ylab", "Y 轴标题"))),
        txt("stat_template", "统计标注模板 (Running ES)"),
        fluidRow(column(6, txt("legend_title", "色条图例标题")), column(6, txt("size_legend_title", "气泡图例标题"))),
        fluidRow(column(6, txt("rank_left_label", "左侧表型标签")), column(6, txt("rank_right_label", "右侧表型标签"))),
        txt("footnote", "脚注")
      ),
      accordion_panel("字号与画布尺寸",
        fluidRow(
          column(3, numericInput("tick_size", "刻度", 8.0, step = 0.2)),
          column(3, numericInput("axis_title_size", "轴标题", 9.0, step = 0.2)),
          column(3, numericInput("title_size", "标题", 10.0, step = 0.2)),
          column(3, numericInput("label_size", "标签", 7.8, step = 0.2))
        ),
        fluidRow(
          column(6, numericInput("width", "宽 (inch)", 4.8, step = 0.1)),
          column(6, numericInput("height", "高 (inch)", 4.2, step = 0.1))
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
    tryCatch(.gsea_read_table(src)$headers, error = function(e) character(0))
  })
  output$mapping_ui <- renderUI({
    h <- headers(); ch <- c("自动" = "", setNames(h, ifelse(nzchar(h), h, "(行名)")))
    tagList(
      fluidRow(
        column(6, selectInput("col_pathway", "通路列 (Format B/A)", ch)),
        column(6, selectInput("col_nes", "NES 列 (Format B)", ch))
      ),
      fluidRow(
        column(6, selectInput("col_fdr", "FDR / padj 列", ch)),
        column(6, selectInput("col_group", "分组/对比列", ch))
      ),
      fluidRow(
        column(6, selectInput("col_rank", "Rank 列 (Format A)", ch)),
        column(6, selectInput("col_running_es", "Running ES 列", ch))
      )
    )
  })

  observeEvent(input$tpl, {
    p <- resolve_params(input$tpl, NULL, demo = FALSE)
    for (k in c("fdr_cutoff", "nes_cutoff", "curve_width", "barcode_width", "stem_width",
                "bubble_min_size", "bubble_max_size", "tick_size", "axis_title_size", "title_size", "label_size", "width", "height")) {
      updateNumericInput(session, k, value = as.numeric(p[[k]]))
    }
    updateSliderInput(session, "point_size", value = as.numeric(p[["point_size"]]))
    for (k in c("col_up", "col_down", "col_ns", "col_highlight", "title", "xlab", "ylab",
                "stat_template", "legend_title", "size_legend_title", "rank_left_label", "rank_right_label", "footnote")) {
      updateTextInput(session, k, value = p[[k]] %||% "")
    }
  }, priority = 10)

  dat <- reactive({
    src <- raw_text() %||% file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
    design <- if (!is.na(input$n_genes_ranked %||% NA)) list(n_genes_ranked = input$n_genes_ranked, ranking_metric = input$ranking_metric %||% "") else NULL
    tryCatch(
      load_gsea_data(
        src,
        col_pathway = if (nzchar(input$col_pathway %||% "")) input$col_pathway else NULL,
        col_nes = if (nzchar(input$col_nes %||% "")) input$col_nes else NULL,
        col_fdr = if (nzchar(input$col_fdr %||% "")) input$col_fdr else NULL,
        col_group = if (nzchar(input$col_group %||% "")) input$col_group else NULL,
        col_rank = if (nzchar(input$col_rank %||% "")) input$col_rank else NULL,
        col_running_es = if (nzchar(input$col_running_es %||% "")) input$col_running_es else NULL,
        design = design
      ),
      error = function(e) list(error = conditionMessage(e))
    )
  })

  user_params <- reactive({
    base <- resolve_params(input$tpl, NULL)
    pr <- list(
      fdr_cutoff = input$fdr_cutoff, nes_cutoff = input$nes_cutoff,
      curve_width = input$curve_width, barcode_width = input$barcode_width, stem_width = input$stem_width,
      col_up = input$col_up, col_down = input$col_down, col_ns = input$col_ns, col_highlight = input$col_highlight,
      point_size = input$point_size, bubble_min_size = input$bubble_min_size, bubble_max_size = input$bubble_max_size,
      title = input$title, xlab = input$xlab, ylab = input$ylab, stat_template = input$stat_template,
      legend_title = input$legend_title, size_legend_title = input$size_legend_title,
      rank_left_label = input$rank_left_label, rank_right_label = input$rank_right_label, footnote = input$footnote,
      tick_size = input$tick_size, axis_title_size = input$axis_title_size, title_size = input$title_size, label_size = input$label_size,
      width = input$width, height = input$height
    )
    pr <- Filter(Negate(is.null), pr)
    pr[vapply(names(pr), function(k) !identical(pr[[k]], base[[k]]) && !(is.numeric(pr[[k]]) && is.numeric(base[[k]]) && isTRUE(all.equal(pr[[k]], base[[k]]))), TRUE)]
  })
  use_demo_axes <- reactive(is.null(input$file))

  result <- reactive({
    d <- dat(); if (!is.null(d$error)) return(list(error = d$error))
    tryCatch(plot_gsea(d$data, input$tpl, user_params(), demo = use_demo_axes()), error = function(e) list(error = conditionMessage(e)))
  }) |> debounce(400)

  output$guard_banner <- renderUI({
    d <- dat()
    if (!is.null(d$error)) return(div(class = "alert alert-danger", strong("数据无法映射："), d$error))
    lvl <- d$diag$guardrail$level
    msgs <- c(d$diag$warnings, d$diag$guardrail$messages, result()$warnings)
    cls <- if (identical(lvl, "block")) "alert-danger" else if (length(msgs)) "alert-warning" else "alert-success"
    if (!length(msgs)) return(div(class = "alert alert-success py-1", "数据检查通过。"))
    div(class = paste("alert py-1", cls), tags$ul(class = "mb-0", lapply(msgs, tags$li)))
  })

  output$preview <- renderImage({
    r <- result()
    f <- tempfile(fileext = ".png")
    if (!is.null(r$error)) { png(f, 600, 200); plot.new(); text(0.5, 0.5, r$error, cex = 0.8); dev.off() } else save_gsea(r, f, dpi = 170)
    list(src = f, contentType = "image/png", style = "max-width:100%; height:auto;")
  }, deleteFile = TRUE)

  output$original <- renderImage({
    t <- get_template(input$tpl)
    f <- file.path(SKILL_DIR, "..", "..", "gsea", paste0("plot_", t$plot_id), "figure.webp")
    if (file.exists(f)) list(src = f, contentType = "image/webp", style = "max-width:100%; height:auto;") else list(src = file.path(SKILL_DIR, "..", "reference-unavailable.svg"), contentType = "image/svg+xml", alt = "此安装包未附此预览，请按论文来源查看原图", style = "max-width:100%; height:auto;")
  }, deleteFile = FALSE)

  output$diag <- renderText({
    d <- dat(); r <- result(); t <- get_template(input$tpl)
    if (!is.null(d$error)) return(d$error)
    paste0(
      "来源: ", t$journal, " ", t$year, " ", t$figure_panel, "  doi:", t$doi, "\n",
      "复现方式: 数据=", t$provenance$data, "  样式=", t$provenance$style, "\n",
      if (!is.null(t$provenance$code_repo)) paste0("代码仓库: ", t$provenance$code_repo, "\n") else "",
      "数据格式: ", d$diag$format, "  有效行: ", d$diag$n_rows_kept, " / ", d$diag$n_rows_raw, "\n",
      if (is.null(r$error)) paste0("计数: up=", r$counts$n_up, "  down=", r$counts$n_down, "  ns=", r$counts$n_ns, "   版式=", r$layout, "\n",
                                   "已标注: ", paste(utils::head(r$labelled, 20), collapse = ", ")) else r$error
    )
  })

  make_dl <- function(ext) downloadHandler(
    filename = function() paste0(input$tpl, ".", ext),
    content = function(file) save_gsea(result(), file, dpi = 300)
  )
  output$dl_pdf <- make_dl("pdf"); output$dl_png <- make_dl("png"); output$dl_svg <- make_dl("svg")
  output$dl_r <- downloadHandler(
    filename = function() paste0("reproduce_", input$tpl, ".R"),
    content = function(file) {
      data_name <- if (!is.null(input$file)) input$file$name else file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
      mapping <- list(col_pathway = input$col_pathway, col_nes = input$col_nes, col_fdr = input$col_fdr,
                      col_group = input$col_group, col_rank = input$col_rank, col_running_es = input$col_running_es)
      mapping <- Filter(function(v) !is.null(v) && nzchar(v), mapping)
      design <- if (!is.na(input$n_genes_ranked %||% NA)) list(n_genes_ranked = input$n_genes_ranked) else list()
      p <- user_params()
      if (use_demo_axes()) for (k in names(get_template(input$tpl)$demo_overrides)) if (is.null(p[[k]])) p[[k]] <- get_template(input$tpl)$demo_overrides[[k]]
      writeLines(generate_r_script_from_shiny(input$tpl, p, data_name, mapping, design), file, useBytes = TRUE)
    }
  )
}

generate_r_script_from_shiny <- function(tid, params, data_path, mapping, design) {
  t <- get_template(tid)
  eng <- paste(readLines(file.path(SKILL_DIR, "R", "gsea_engine.R"), encoding = "UTF-8", warn = FALSE), collapse = "\n")
  eng <- strsplit(eng, "# ==== END OF ENGINE ====", fixed = TRUE)[[1]][1]
  spec <- list(spec_version = gsea_spec()$spec_version, defaults = gsea_spec()$defaults, templates = list(t))
  q <- function(x) deparse(x, width.cutoff = 500L)
  js <- function(x) q(as.character(jsonlite::toJSON(x, auto_unbox = TRUE, null = "null", digits = NA)))
  map_args <- if (length(mapping)) paste0(", ", paste(sprintf("%s = %s", names(mapping), vapply(mapping, q, "")), collapse = ", ")) else ""
  paste0(
    "#!/usr/bin/env Rscript\n# Reproducible GSEA plot — ds-science plot-gsea (spec ", gsea_spec()$spec_version, ")\n",
    "# Template : ", tid, " (rank ", t$rank, ", Source figure #", t$plot_id, ")\n# Source   : ", t$journal, " ", t$year, " ", t$figure_panel, "  https://doi.org/", t$doi, "\n",
    "# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork, scales, RColorBrewer. Standalone: engine + spec embedded.\n\n",
    eng,
    "\n.GSEA_SPEC <- jsonlite::fromJSON(", js(spec), ", simplifyVector = FALSE)\n",
    ".GSEA_ALIASES <- jsonlite::fromJSON(", js(gsea_aliases()), ", simplifyVector = FALSE)\n\n",
    "DATA_PATH   <- ", q(data_path), "\nTEMPLATE_ID <- ", q(tid), "\n",
    "DESIGN      <- jsonlite::fromJSON(", js(if (length(design)) design else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n",
    "PARAMS      <- jsonlite::fromJSON(", js(if (length(params)) params else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n\n",
    "dat <- load_gsea_data(DATA_PATH", map_args, ", design = if (length(DESIGN)) DESIGN else NULL)\n",
    "for (w in dat$diag$warnings) message(\"WARNING: \", w)\n",
    "res <- plot_gsea(dat$data, TEMPLATE_ID, PARAMS)\n",
    "for (ext in c(\"pdf\", \"png\", \"svg\")) save_gsea(res, paste0(\"gsea_\", TEMPLATE_ID, \".\", ext))\n",
    "message(\"counts: up=\", res$counts$n_up, \" down=\", res$counts$n_down, \" ns=\", res$counts$n_ns)\n"
  )
}

shinyApp(ui, server)
