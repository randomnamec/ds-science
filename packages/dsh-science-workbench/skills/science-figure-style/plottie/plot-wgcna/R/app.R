# =============================================================================
# ds-science WGCNA Studio (R Shiny) — interactive adjustment of the 10 reference figure templates
# Run:  shiny::runApp("<skill>/R")      (or Rscript -e 'shiny::runApp("R", launch.browser=TRUE)')
# Uses the same engine/spec as the Python side: R/wgcna_engine.R + spec/*.json
# =============================================================================
options(wgcna.skill_dir = normalizePath(file.path(getwd(), ".."), mustWork = FALSE))
if (!file.exists(file.path(getOption("wgcna.skill_dir"), "spec", "templates.json"))) {
  options(wgcna.skill_dir = normalizePath(getwd(), mustWork = FALSE))
}
source(file.path(getOption("wgcna.skill_dir"), "R", "wgcna_engine.R"), local = FALSE)
suppressWarnings(suppressPackageStartupMessages({
  library(shiny)
  library(bslib)
}))

SKILL_DIR <- getOption("wgcna.skill_dir")
studio_assets <- file.path(SKILL_DIR, "..", "..", "..", "..", "src", "workspace")
studio_css <- paste(vapply(c("theme.css", "studio-theme.css"), function(name) paste(readLines(file.path(studio_assets, name), warn = FALSE), collapse = "\n"), character(1)), collapse = "\n")
TPL <- wgcna_templates()
choices <- setNames(TPL$id, sprintf("#%02d  %s %d · %s (♥%d)", TPL$rank, TPL$journal, TPL$year, TPL$name, TPL$likes))

txt <- function(id, label, ...) textInput(id, label, ...)

ui <- page_sidebar(
  title = "美图复现 · WGCNA交互调参",
  theme = bs_theme(version = 5, bg = "#ffffff", fg = "#0f1115", primary = "#55745d", secondary = "#f5f6f7", base_font = "system-ui"),
  tags$head(tags$style(HTML(studio_css)), tags$script(HTML(paste(readLines(file.path(studio_assets, "theme.js"), warn = FALSE), collapse = "\n")))),
  sidebar = sidebar(width = 380,
    accordion(open = c("模板与数据"),
      accordion_panel("模板与数据",
        selectInput("tpl", "参考图模板（按归档收藏数排序）", choices = choices),
        fileInput("file", "上传 WGCNA 结果表（CSV / TSV；留空 = 模板示例数据）", accept = c(".csv", ".tsv", ".txt")),
        uiOutput("mapping_ui"),
        fluidRow(
          column(6, numericInput("n_samples", "总样本数 (N>=15)", NA, min = 1)),
          column(6, div(style = "margin-top:30px;", checkboxInput("paired", "配对/多批次", FALSE)))
        )
      ),
      accordion_panel("版式、阈值与单元格格式",
        selectInput("layout", "版式 (Layout)", c(
          "模块-通路富集气泡图" = "module_enrichment_dot",
          "基因聚类树+模块色带" = "dendrogram",
          "复合模块热图+padj+基因数" = "module_heatmap_composite",
          "模块共表达网络图" = "hub_network",
          "聚类树+模块色带+表型条带" = "dendro_trait",
          "双聚类表达+通路富集矩阵" = "module_pathway_heatmap",
          "双聚类模块x条件活性热图" = "module_condition_heatmap",
          "多队列共识模块树状图" = "consensus_dendrogram",
          "模块-表型热图+箱线图" = "module_trait_box",
          "模块特征基因柱状图+散点" = "eigengene_bar",
          "标准模块-表型相关热图" = "module_trait",
          "GS vs MM 核心基因散点图" = "gs_mm",
          "软阈值无标度拓扑诊断图" = "soft_power"
        )),
        fluidRow(
          column(4, numericInput("p_cutoff", "P 阈值", 0.05, step = 0.01)),
          column(4, numericInput("mm_cutoff", "MM 阈值", 0.8, step = 0.05)),
          column(4, numericInput("gs_cutoff", "GS 阈值", 0.2, step = 0.05))
        ),
        fluidRow(
          column(4, numericInput("cor_min", "色阶下限", -1.0, step = 0.5)),
          column(4, numericInput("cor_max", "色阶上限", 1.0, step = 0.5)),
          column(4, numericInput("sft_cutoff", "R^2 阈值", 0.85, step = 0.05))
        ),
        selectInput("cell_format", "热图单元格文字格式", c(
          "相关系数 + P值" = "cor_pval",
          "显著性星号 (*)" = "stars",
          "四位小数 P值" = "pval_4dec",
          "仅相关系数" = "cor",
          "不显示文字" = "none"
        ))
      ),
      accordion_panel("颜色与散点",
        fluidRow(
          column(3, txt("col_pos", "正/高")),
          column(3, txt("col_mid", "中/零")),
          column(3, txt("col_neg", "负/低")),
          column(3, txt("col_bar", "柱/强调"))
        ),
        fluidRow(
          column(4, numericInput("point_size", "点直径 (pt)", 4.5, step = 0.2)),
          column(4, numericInput("point_alpha", "透明度", 0.9, min = 0.1, max = 1, step = 0.05)),
          column(4, numericInput("top_n_labels", "TopN 标注", 10, min = 0, step = 1))
        )
      ),
      accordion_panel("文字、字号与尺寸（支持 {r} {p} {n_modules} {n_genes} {n_sig}）",
        txt("title", "标题"), txt("subtitle", "副标题"),
        fluidRow(column(6, txt("xlab", "X 轴标题")), column(6, txt("ylab", "Y 轴标题"))),
        txt("legend_title", "图例标题"),
        fluidRow(
          column(4, numericInput("tick_size", "刻度 (pt)", 7.5, step = 0.2)),
          column(4, numericInput("axis_title_size", "轴标题 (pt)", 8.5, step = 0.2)),
          column(4, numericInput("title_size", "标题 (pt)", 9.5, step = 0.2))
        ),
        fluidRow(
          column(6, numericInput("width", "宽 (inch)", 6.5, step = 0.1)),
          column(6, numericInput("height", "高 (inch)", 4.8, step = 0.1))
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
    tryCatch(.wg_read_table(src)$headers, error = function(e) character(0))
  })
  output$mapping_ui <- renderUI({
    h <- headers(); ch <- c("自动" = "", setNames(h, ifelse(nzchar(h), h, "(行名)")))
    tagList(
      fluidRow(column(6, selectInput("col_module", "模块列", ch)), column(6, selectInput("col_trait", "表型/通路列", ch))),
      fluidRow(column(6, selectInput("col_cor", "相关系数列", ch)), column(6, selectInput("col_pval", "显著性列", ch))),
      fluidRow(column(6, selectInput("col_mm", "MM/kME 列", ch)), column(6, selectInput("col_gs", "GS 列", ch)))
    )
  })

  observeEvent(input$tpl, {
    p <- resolve_params(input$tpl, NULL, demo = FALSE)
    for (k in c("p_cutoff", "mm_cutoff", "gs_cutoff", "cor_min", "cor_max", "sft_cutoff", "point_size", "point_alpha", "top_n_labels", "tick_size", "axis_title_size", "title_size", "width", "height")) {
      if (!is.null(p[[k]])) updateNumericInput(session, k, value = as.numeric(p[[k]]))
    }
    for (k in c("col_pos", "col_mid", "col_neg", "col_bar", "title", "subtitle", "xlab", "ylab", "legend_title")) {
      updateTextInput(session, k, value = p[[k]] %||% "")
    }
    for (k in c("layout", "cell_format")) {
      if (!is.null(p[[k]])) updateSelectInput(session, k, selected = p[[k]])
    }
  }, priority = 10)

  dat <- reactive({
    src <- raw_text() %||% file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
    design <- if (!is.na(input$n_samples %||% NA)) list(n_samples = input$n_samples, paired = input$paired) else NULL
    tryCatch(
      load_wgcna_data(
        src,
        col_module = if (nzchar(input$col_module %||% "")) input$col_module else NULL,
        col_trait = if (nzchar(input$col_trait %||% "")) input$col_trait else NULL,
        col_cor = if (nzchar(input$col_cor %||% "")) input$col_cor else NULL,
        col_pval = if (nzchar(input$col_pval %||% "")) input$col_pval else NULL,
        col_mm = if (nzchar(input$col_mm %||% "")) input$col_mm else NULL,
        col_gs = if (nzchar(input$col_gs %||% "")) input$col_gs else NULL,
        design = design
      ),
      error = function(e) list(error = conditionMessage(e))
    )
  })

  user_params <- reactive({
    base <- resolve_params(input$tpl, NULL)
    pr <- list(
      layout = input$layout, p_cutoff = input$p_cutoff, mm_cutoff = input$mm_cutoff, gs_cutoff = input$gs_cutoff,
      cor_min = input$cor_min, cor_max = input$cor_max, sft_cutoff = input$sft_cutoff, cell_format = input$cell_format,
      col_pos = input$col_pos, col_mid = input$col_mid, col_neg = input$col_neg, col_bar = input$col_bar,
      point_size = input$point_size, point_alpha = input$point_alpha, top_n_labels = input$top_n_labels,
      title = input$title, subtitle = input$subtitle, xlab = input$xlab, ylab = input$ylab, legend_title = input$legend_title,
      tick_size = input$tick_size, axis_title_size = input$axis_title_size, title_size = input$title_size,
      width = input$width, height = input$height
    )
    pr <- Filter(Negate(is.null), pr)
    pr[vapply(names(pr), function(k) !identical(pr[[k]], base[[k]]) && !(is.numeric(pr[[k]]) && is.numeric(base[[k]]) && isTRUE(all.equal(pr[[k]], base[[k]]))), TRUE)]
  })
  use_demo_axes <- reactive(is.null(input$file))

  result <- reactive({
    d <- dat(); if (!is.null(d$error)) return(list(error = d$error))
    design <- if (!is.na(input$n_samples %||% NA)) list(n_samples = input$n_samples, paired = input$paired) else NULL
    tryCatch(plot_wgcna(d$data, input$tpl, user_params(), demo = use_demo_axes(), design = design), error = function(e) list(error = conditionMessage(e)))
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
    if (!is.null(r$error)) { png(f, 600, 200); plot.new(); text(0.5, 0.5, r$error, cex = 0.8); dev.off() } else save_wgcna(r, f, dpi = 170)
    list(src = f, contentType = "image/png", style = "max-width:100%; height:auto;")
  }, deleteFile = TRUE)

  output$original <- renderImage({
    t <- get_template(input$tpl)
    f <- file.path(SKILL_DIR, "..", "..", "wgcna", paste0("plot_", t$plot_id), "figure.webp")
    if (file.exists(f)) list(src = f, contentType = "image/webp", style = "max-width:100%; height:auto;") else list(src = file.path(SKILL_DIR, "..", "reference-unavailable.svg"), contentType = "image/svg+xml", alt = "此安装包未附此预览，请按论文来源查看原图", style = "max-width:100%; height:auto;")
  }, deleteFile = FALSE)

  output$diag <- renderText({
    d <- dat(); r <- result(); t <- get_template(input$tpl)
    if (!is.null(d$error)) return(d$error)
    paste0(
      "来源: ", t$journal, " ", t$year, " ", t$figure_panel, "  doi:", t$doi, "\n",
      "复现方式: 数据=", t$provenance$data, "  样式=", t$provenance$style, "\n",
      "数据类型: ", d$diag$data_kind, "\n",
      "有效行: ", d$diag$n_rows, " / ", d$diag$n_input_rows, "\n",
      if (is.null(r$error)) paste0("统计: modules=", r$counts$n_modules, "  genes=", r$counts$n_genes, "  sig=", r$counts$n_sig, "   版式=", r$layout, "\n",
                                   "已标注: ", paste(utils::head(r$labelled, 20), collapse = ", ")) else r$error
    )
  })

  make_dl <- function(ext) downloadHandler(
    filename = function() paste0(input$tpl, ".", ext),
    content = function(file) save_wgcna(result(), file, dpi = 300)
  )
  output$dl_pdf <- make_dl("pdf"); output$dl_png <- make_dl("png"); output$dl_svg <- make_dl("svg")
  output$dl_r <- downloadHandler(
    filename = function() paste0("reproduce_", input$tpl, ".R"),
    content = function(file) {
      data_name <- if (!is.null(input$file)) input$file$name else file.path(SKILL_DIR, "datasets", get_template(input$tpl)$demo_dataset)
      mapping <- list(col_module = input$col_module, col_trait = input$col_trait, col_cor = input$col_cor,
                      col_pval = input$col_pval, col_mm = input$col_mm, col_gs = input$col_gs)
      mapping <- Filter(function(v) !is.null(v) && nzchar(v), mapping)
      design <- if (!is.na(input$n_samples %||% NA)) list(n_samples = input$n_samples, paired = input$paired) else list()
      p <- user_params()
      writeLines(generate_r_script_from_shiny(input$tpl, p, data_name, mapping, design), file, useBytes = TRUE)
    }
  )
}

generate_r_script_from_shiny <- function(tid, params, data_path, mapping, design) {
  t <- get_template(tid)
  eng <- paste(readLines(file.path(SKILL_DIR, "R", "wgcna_engine.R"), encoding = "UTF-8", warn = FALSE), collapse = "\n")
  eng <- strsplit(eng, "# ==== END OF ENGINE ====", fixed = TRUE)[[1]][1]
  spec <- list(spec_version = wgcna_spec()$spec_version, defaults = wgcna_spec()$defaults, templates = list(t))
  q <- function(x) deparse(x, width.cutoff = 500L)
  js <- function(x) q(as.character(jsonlite::toJSON(x, auto_unbox = TRUE, null = "null", digits = NA)))
  map_args <- if (length(mapping)) paste0(", ", paste(sprintf("%s = %s", names(mapping), vapply(mapping, q, "")), collapse = ", ")) else ""
  paste0(
    "#!/usr/bin/env Rscript\n# Reproducible WGCNA plot — ds-science plot-wgcna (spec ", wgcna_spec()$spec_version, ")\n",
    "# Template : ", tid, " (rank ", t$rank, ", Source figure #", t$plot_id, ")\n# Source   : ", t$journal, " ", t$year, " ", t$figure_panel, "  https://doi.org/", t$doi, "\n",
    "# Requires : R>=4.1, ggplot2, ggrepel, ggtext, jsonlite, patchwork, scales. Standalone: engine + spec embedded.\n\n",
    eng,
    "\n.WGCNA_SPEC <- jsonlite::fromJSON(", js(spec), ", simplifyVector = FALSE)\n",
    ".WGCNA_ALIASES <- jsonlite::fromJSON(", js(wgcna_aliases()), ", simplifyVector = FALSE)\n\n",
    "DATA_PATH   <- ", q(data_path), "\nTEMPLATE_ID <- ", q(tid), "\n",
    "DESIGN      <- jsonlite::fromJSON(", js(if (length(design)) design else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n",
    "PARAMS      <- jsonlite::fromJSON(", js(if (length(params)) params else structure(list(), names = character(0))), ", simplifyVector = FALSE)\n\n",
    "dat <- load_wgcna_data(DATA_PATH", map_args, ", design = if (length(DESIGN)) DESIGN else NULL)\n",
    "for (w in dat$diag$warnings) message(\"WARNING: \", w)\n",
    "res <- plot_wgcna(dat$data, TEMPLATE_ID, PARAMS, design = if (length(DESIGN)) DESIGN else NULL)\n",
    "for (ext in c(\"pdf\", \"png\", \"svg\")) save_wgcna(res, paste0(\"wgcna_\", TEMPLATE_ID, \".\", ext))\n",
    "message(\"counts: modules=\", res$counts$n_modules, \" genes=\", res$counts$n_genes, \" sig=\", res$counts$n_sig)\n"
  )
}

shinyApp(ui, server)
