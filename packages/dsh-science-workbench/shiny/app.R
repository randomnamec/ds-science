suppressPackageStartupMessages(library(shiny))
suppressPackageStartupMessages(library(jsonlite))
secret<-Sys.getenv('SCIENCE_SHINY_SECRET');if(!nzchar(secret))stop('Managed Shiny credential missing')
options(shiny.sharedSecret=secret,shiny.maxRequestSize=1048576,shiny.sanitize.errors=TRUE)
control<-function(action,args=list()) {
 h<-curl::new_handle();curl::handle_setheaders(h,'Content-Type'='application/json','X-Science-Control'=secret)
 curl::handle_setopt(h,postfields=toJSON(args,auto_unbox=TRUE,null='null'),timeout_ms=10000)
 r<-curl::curl_fetch_memory(paste0('http://127.0.0.1:',Sys.getenv('SCIENCE_CONTROL_PORT'),'/',action),h)
 result<-fromJSON(rawToChar(r$content),simplifyVector=FALSE);if(!is.null(result$error))stop(result$error);result
}
vec<-function(x)unlist(x,use.names=FALSE)
parameterId<-function(plotId,key)paste0("param_",plotId,"_",key)
controlInput<-function(p,value,plotId) {
 key<-parameterId(plotId,p$key)
 if(identical(p$editable,FALSE))return(tagList(tags$strong(p$label),tags$code(toJSON(value,auto_unbox=TRUE)),tags$p(p$fixedReason)))
 label<-paste0(p$label,' [',p$effect,']',if(!is.null(p$unit))paste0(' · ',p$unit) else '')
 widget<-if(identical(p$control,'range'))textInput(key,paste(label,'[min,max] 或 null'),value=toJSON(value,auto_unbox=TRUE,null='null')) else if(p$type=='boolean')checkboxInput(key,label,isTRUE(value)) else if(p$type=='array')selectizeInput(key,label,choices=vec(p$items$enum),selected=vec(value),multiple=TRUE,options=list(maxItems=length(vec(p$items$enum)))) else if(!is.null(p$enum))selectInput(key,label,choices=vec(p$enum),selected=value) else if(p$type %in% c('number','integer'))numericInput(key,label,value=value,min=p$minimum,max=p$maximum,step=if(p$type=='integer')1 else NA) else textInput(key,label,value=value)
 tagList(widget,tags$small(p$explanation,' 默认值：',toJSON(p$default,auto_unbox=TRUE)),tags$hr())
}
ui<-fluidPage(tags$head(tags$style(HTML('body{background:#f5f5ef;color:#1d302c}.well{background:white}img{max-width:100%}.param-count{color:#526c60}'))),titlePanel('Science · 图形调参与科学重算'),fluidRow(column(3,textInput('gallerySearch','搜索图形'),selectInput('plot','会话图形库',choices=c()),uiOutput('thumbnails'),actionButton('refresh','刷新图形库'),verbatimTextOutput('version')),column(6,uiOutput('preview'),uiOutput('previousPreview'),uiOutput('historySelector'),actionButton('restore','恢复所选历史参数（待应用）'),verbatimTextOutput('status'),actionButton('redraw','应用外观与展示'),actionButton('apply','应用并重新计算'),actionButton('cancel','取消当前任务'),downloadButton('bundle','导出参数、结果与实际代码')),column(3,textInput('parameterSearch','搜索参数'),checkboxInput('advanced','显示进阶参数',FALSE),textOutput('coverage'),uiOutput('parameters'))))
server<-function(input,output,session) {
 gallery<-reactiveVal(list());selected<-reactiveVal(NULL);message<-reactiveVal('打开页面不会启动分析。')
 loadGallery<-function(){x<-control('gallery')$plots;gallery(x);choices<-setNames(vapply(x,function(p)p$id,''),vapply(x,function(p)paste0(p$title,' · ',p$language),''));selectedId<-isolate(input$plot);if(is.null(selectedId)||!selectedId %in% unname(choices))selectedId<-if(length(choices))unname(choices)[1] else '';updateSelectInput(session,'plot',choices=choices,selected=selectedId)}
 observeEvent(input$gallerySearch,{x<-Filter(function(p)!nzchar(input$gallerySearch)||grepl(tolower(input$gallerySearch),tolower(paste(p$title,p$type,p$language)),fixed=TRUE),gallery());updateSelectInput(session,'plot',choices=setNames(vapply(x,function(p)p$id,''),vapply(x,function(p)p$title,'')),selected=if(isolate(input$plot) %in% vapply(x,function(p)p$id,''))isolate(input$plot) else if(length(x))x[[1]]$id else '')},ignoreInit=TRUE)
 observeEvent(input$refresh,loadGallery(),ignoreInit=TRUE);loadGallery()
 observeEvent(input$plot,{p<-Filter(function(p)p$id==input$plot,gallery());if(length(p))selected(p[[1]])},ignoreNULL=TRUE)
 current<-reactive({invalidateLater(1500,session);x<-control('gallery')$plots;p<-Filter(function(p)p$id==input$plot,x);if(length(p))p[[1]] else NULL})
 output$parameters<-renderUI({p<-selected();req(p);q<-tolower(input$parameterSearch);params<-Filter(function(v)(isTRUE(input$advanced)||!isTRUE(v$advanced))&&(!nzchar(q)||grepl(q,tolower(paste(v$key,v$label,v$group)),fixed=TRUE)),p$schema$parameters);tagList(lapply(unique(vapply(params,function(v)v$group,'')),function(group)tagList(tags$h4(group),lapply(Filter(function(v)v$group==group,params),function(v)controlInput(v,isolate(input[[parameterId(p$id,v$key)]]) %||% isolate(current())$pending[[v$key]] %||% p$pending[[v$key]],p$id)))))})
 output$thumbnails<-renderUI({x<-gallery();tagList(lapply(head(Filter(function(p)!is.null(p$currentRevisionId),x),10),function(p){a<-control('image',list(plotId=p$id));tags$div(tags$small(p$title),tags$img(src=paste0('data:',a$mediaType,';base64,',a$base64)))}))})
 output$coverage<-renderText({p<-selected();req(p);paste0('可编辑参数 ',sum(vapply(p$schema$parameters,function(v)!identical(v$editable,FALSE),TRUE)),' 个，全部提供控件；固定元信息 ',sum(vapply(p$schema$parameters,function(v)identical(v$editable,FALSE),TRUE)),' 项。分析参数等待明确应用。')})
 values<-reactive({p<-selected();req(p);setNames(lapply(p$schema$parameters,function(v){value<-input[[parameterId(p$id,v$key)]];if(is.null(value))p$pending[[v$key]] else if(identical(v$control,'range'))fromJSON(value,simplifyVector=FALSE) else if(v$type=='array')as.list(value) else value}),vapply(p$schema$parameters,function(v)v$key,''))})
 delayed<-debounce(values,500)
 fresh<-function(){x<-control('gallery')$plots;p<-Filter(function(p)p$id==input$plot,x);if(length(p))p[[1]] else NULL}
 change<-function(compute=FALSE,redraw=FALSE){p<-fresh();req(p);v<-isolate(values());if(identical(toJSON(v,auto_unbox=TRUE),toJSON(p$pending,auto_unbox=TRUE))&&!compute&&!redraw)return(invisible(NULL));tryCatch({updated<-control('update',list(plotId=p$id,parameters=v,expectedSequence=p$sequence));message(paste0(updated$status,' · 失效：',paste(vec(updated$impact$invalidated),collapse=', ')));if(compute)control('submit',list(plotId=p$id,expectedSequence=updated$sequence,action='RECOMPUTE',checkId=p$checkId)) else if(updated$status=='PENDING_RENDER'&&(redraw||!is.null(p$currentRevisionId)))control('submit',list(plotId=p$id,expectedSequence=updated$sequence,action='RENDER',checkId=p$checkId))},error=function(e)message(conditionMessage(e)))}
 observeEvent(delayed(),change(),ignoreInit=TRUE)
 observeEvent(input$apply,change(compute=TRUE),ignoreInit=TRUE)
 observeEvent(input$redraw,change(redraw=TRUE),ignoreInit=TRUE)
 output$historySelector<-renderUI({p<-current();req(p);revisions<-p$revisions;if(!length(revisions))return(NULL);ids<-vapply(revisions,function(r)r$id,'');selectInput('history','历史固定版本',choices=setNames(ids,vapply(revisions,function(r)paste0('revision ',r$revision,' · ',r$id),'')),selected=if(length(isolate(input$history))&&isolate(input$history) %in% ids)isolate(input$history) else tail(ids,1))})
 observeEvent(input$restore,{p<-fresh();req(p,input$history);old<-Filter(function(r)r$id==input$history,p$revisions);if(!length(old))return();values<-old[[1]]$parameters;updated<-control('update',list(plotId=p$id,parameters=values,expectedSequence=p$sequence));for(v in p$schema$parameters){if(identical(v$editable,FALSE))next;k<-parameterId(p$id,v$key);value<-values[[v$key]];if(identical(v$control,'range'))updateTextInput(session,k,value=toJSON(value,auto_unbox=TRUE,null='null')) else if(v$type=='boolean')updateCheckboxInput(session,k,value=isTRUE(value)) else if(v$type=='array')updateSelectizeInput(session,k,selected=vec(value)) else if(!is.null(v$enum))updateSelectInput(session,k,selected=value) else if(v$type %in% c('number','integer'))updateNumericInput(session,k,value=value) else updateTextInput(session,k,value=value)};message(paste('已恢复历史参数',input$history,updated$status,'；分析变化仍需点击应用。'))},ignoreInit=TRUE)
 observeEvent(input$cancel,{p<-current();req(p);control('cancel',list(plotId=p$id))},ignoreInit=TRUE)
 output$status<-renderText({p<-current();paste(message(),if(!is.null(p))paste0('\n',p$status,' · sequence ',p$sequence,'\n',toJSON(p$impact,auto_unbox=TRUE),'\n',p$error),sep='\n')})
 output$version<-renderText({p<-current();if(is.null(p))return('未选择图形');paste0(p$language,' / ',p$type,'\n当前固定版本: ',p$currentRevisionId %||% '尚未计算','\n独立复核: ',p$reviewStatus,'\n视觉审查: NOT_RUN\n历史版本: ',length(p$revisions))})
 output$preview<-renderUI({p<-current();req(p);if(is.null(p$currentRevisionId))return(tags$p('登记完成。点击应用并重新计算生成首版。'));tryCatch({a<-control('image',list(plotId=p$id));tags$img(src=paste0('data:',a$mediaType,';base64,',a$base64),alt=p$title)},error=function(e)tags$p(conditionMessage(e)))})
 output$previousPreview<-renderUI({p<-current();req(p);if(length(p$revisions)<2)return(NULL);old<-p$revisions[[length(p$revisions)-1]];a<-control('image',list(plotId=p$id,revisionId=old$id));tags$details(tags$summary('比较上一个固定版本'),tags$img(src=paste0('data:',a$mediaType,';base64,',a$base64)),tags$pre(toJSON(old[c('revision','parameters','runId')],auto_unbox=TRUE,pretty=TRUE)))})
 output$bundle<-downloadHandler(filename=function()paste0('science-plot-',input$plot,'.json'),content=function(path){write_json(control('export',list(plotId=input$plot)),path,auto_unbox=TRUE,null='null',pretty=TRUE)})
}
`%||%`<-function(a,b)if(is.null(a))b else a
runApp(shinyApp(ui,server),host='127.0.0.1',port=as.integer(Sys.getenv('SCIENCE_SHINY_PORT')),launch.browser=FALSE)
