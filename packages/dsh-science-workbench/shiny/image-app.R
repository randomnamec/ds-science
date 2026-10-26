if (!isTRUE(l10n_info()[['UTF-8']])) {
  for (candidate in c('C.UTF-8', 'en_US.UTF-8', 'UTF-8')) {
    suppressWarnings(Sys.setlocale('LC_CTYPE', candidate))
    if (isTRUE(l10n_info()[['UTF-8']])) break
  }
  if (!isTRUE(l10n_info()[['UTF-8']])) stop('Shiny image editor requires a UTF-8 character locale')
}
suppressPackageStartupMessages(library(shiny))
suppressPackageStartupMessages(library(jsonlite))
secret <- Sys.getenv('SCIENCE_SHINY_SECRET')
if (!nzchar(secret)) stop('Managed Shiny credential missing')
options(shiny.sharedSecret=secret, shiny.maxRequestSize=1048576, shiny.sanitize.errors=TRUE)
control <- function(action, args=list()) {
  h <- curl::new_handle()
  curl::handle_setheaders(h, 'Content-Type'='application/json', 'X-Science-Control'=secret)
  curl::handle_setopt(h, postfields=toJSON(args,auto_unbox=TRUE,null='null'),timeout_ms=15000)
  r <- curl::curl_fetch_memory(paste0('http://127.0.0.1:',Sys.getenv('SCIENCE_CONTROL_PORT'),'/',action),h)
  value <- fromJSON(rawToChar(r$content),simplifyVector=FALSE)
  if (!is.null(value$error)) stop(value$error)
  value
}
`%||%` <- function(a,b) if(is.null(a)) b else a
ui <- fluidPage(titlePanel('当前图片 · Shiny 实时修图'),
  tags$p('这里的实时预览读取固定结果表，不重算互作数。正式新图由原生 DeepSeek 和 SSH 作业生成，保留输入、代码与批注。'),
  sidebarLayout(sidebarPanel(width=3,
    textInput('title','标题',''), textInput('xLabel','横轴标题','Number of cell types'),
    textInput('yLabel','纵轴标题','Cumulative interactions (x 1000)'),
    textInput('color','曲线颜色（十六进制）','#595bb6'),
    sliderInput('fontSize','字号',min=6,max=24,value=10),
    sliderInput('lineWidth','线宽',min=.2,max=4,value=1.2,step=.1),
    sliderInput('width','宽度（英寸）',min=2,max=12,value=4,step=.1),
    sliderInput('height','高度（英寸）',min=2,max=12,value=5,step=.1),
    checkboxInput('showAuditNote','图外显示审计参数',FALSE),
    checkboxGroupInput('annotations','包含的固定版本批注',choices=c()),
    textAreaInput('instruction','补充重绘建议','',rows=3),
    actionButton('apply','通过 DeepSeek 在 SSH 上生成新版本'),
    tags$p('统计阈值、过滤规则和数据值不属于外观控件。')),
    mainPanel(width=9,uiOutput('preview'),verbatimTextOutput('status'),verbatimTextOutput('identity'))))
server <- function(input,output,session) {
  fixed <- control('image-context')
  note <- reactiveVal('固定版本已加载；调节控件立即更新预览。')
  parameters <- fixed$recipe$parameters %||% list()
  for (key in c('title','xLabel','yLabel','color')) if(!is.null(parameters[[key]])) updateTextInput(session,key,value=parameters[[key]])
  for (key in c('fontSize','lineWidth','width','height')) if(!is.null(parameters[[key]])) updateSliderInput(session,key,value=parameters[[key]])
  updateCheckboxInput(session,'showAuditNote',value=isTRUE(parameters$showAuditNote))
  annotations <- fixed$annotations
  if (length(annotations)) updateCheckboxGroupInput(session,'annotations',choices=setNames(vapply(annotations,function(a)a$id,''),vapply(annotations,function(a)a$text,'')))
  output$identity <- renderText(paste('图片',fixed$artifact$id,'\nSHA256',fixed$artifact$sha256,'\n固定数据',fixed$recipe$data$artifactId %||% '未登记；不能根据像素推断数值','\n最终后端',fixed$recipe$backendId %||% '需在原生对话中确认'))
  output$preview <- renderUI({
    if(length(fixed$rows)) plotOutput('plot',height=paste0(min(850,input$height*100),'px'))
    else tagList(tags$p('尚无固定结果表配方。先预览原图；原生助手重绘前必须核对来源与代码。'),tags$img(src=paste0('data:',fixed$artifact$mediaType,';base64,',fixed$imageBase64),style='max-width:100%'))
  })
  output$plot <- renderPlot({
    req(length(fixed$rows),grepl('^#[0-9a-fA-F]{6}$',input$color))
    x <- vapply(fixed$rows,function(r)r$x,0)
    y <- vapply(fixed$rows,function(r)r$y,0)/1000
    sd <- vapply(fixed$rows,function(r)r$sd,0)/1000
    par(mar=c(4.5,5,if(nzchar(input$title))3 else 1,1),cex=input$fontSize/12)
    plot(x,y,type='n',xlab=input$xLabel,ylab=input$yLabel,main=input$title,
         ylim=range(c(y-sd,y+sd)),bty='l')
    polygon(c(x,rev(x)),c(y-sd,rev(y+sd)),col=adjustcolor(input$color,alpha.f=.18),border=NA)
    lines(x,y,col=input$color,lwd=input$lineWidth)
    points(x,y,pch=16,cex=.45,col=input$color)
    if(isTRUE(input$showAuditNote)) mtext('Fixed result table; style preview only',side=1,line=3.5,cex=.65)
  },width=function()input$width*100,height=function()input$height*100,res=100)
  observeEvent(input$apply,{
    tryCatch({
      key <- paste0('shiny-',gsub('[^0-9]','',format(Sys.time(),'%Y%m%d%H%M%OS6')),'-',Sys.getpid(),'-',input$apply)
      result <- control('image-redraw',list(annotationIds=as.list(input$annotations %||% character()),instruction=input$instruction,
        parameters=list(title=input$title,xLabel=input$xLabel,yLabel=input$yLabel,color=input$color,fontSize=input$fontSize,lineWidth=input$lineWidth,width=input$width,height=input$height,showAuditNote=input$showAuditNote),idempotencyKey=key))
      note(paste('已提交原生重绘请求',result$id,'；代码审查、SSH 授权与新产物见 DSH 对话及画布。'))
    },error=function(e)note(conditionMessage(e)))
  },ignoreInit=TRUE)
  output$status <- renderText(note())
}
runApp(shinyApp(ui,server),host='127.0.0.1',port=as.integer(Sys.getenv('SCIENCE_SHINY_PORT')),launch.browser=FALSE)
