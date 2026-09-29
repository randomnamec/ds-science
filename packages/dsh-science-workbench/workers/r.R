if (!requireNamespace("jsonlite", quietly=TRUE)) stop("SCIENCE_R_REQUIRES_JSONLITE")
input <- file("stdin", open="r")
protocol <- stdout()
scope <- new.env(parent=globalenv())
snapshot <- function() {
  keys <- ls(envir=scope, all.names=FALSE)
  items <- lapply(head(keys,100), function(key) {
    if (bindingIsActive(key,scope)) return(list(name=key,type="active binding",preview="NOT_EVALUATED"))
    # Listing must not force delayed promises or evaluate user expressions.
    list(name=substr(key,1,200),type="R binding",preview="Inspect explicitly with a recorded cell")
  })
  list(items=items,total=length(keys),truncated=length(keys)>100,captured="AFTER_LAST_CELL")
}
repeat {
  line <- readLines(input, n=1, warn=FALSE)
  if (!length(line)) break
  request <- jsonlite::fromJSON(line)
  messages <- character(); error <- NULL
  output <- capture.output(tryCatch(withCallingHandlers(
    eval(parse(text=request$code), envir=scope),
    warning=function(w) { messages <<- c(messages, conditionMessage(w)); invokeRestart("muffleWarning") },
    message=function(m) { messages <<- c(messages, conditionMessage(m)); invokeRestart("muffleMessage") }
  ), error=function(e) { error <<- conditionMessage(e) }))
  text <- paste(output, collapse="\n"); stderr <- paste(messages, collapse="\n")
  packages <- lapply(loadedNamespaces(), function(x) as.character(utils::packageVersion(x))); names(packages) <- loadedNamespaces()
  response <- list(id=request$id, ok=is.null(error), stdout=substr(text,1,65536),stderr=substr(stderr,1,65536),error=error,namespace=snapshot(),
    truncated=nchar(text)>65536 || nchar(stderr)>65536,
    environment=list(language="r",version=as.character(getRversion()),platform=R.version$platform,packages=packages,cwd=getwd()))
  cat(jsonlite::toJSON(response,auto_unbox=TRUE,null="null"),"\n",file=protocol,sep=""); flush(protocol)
}
