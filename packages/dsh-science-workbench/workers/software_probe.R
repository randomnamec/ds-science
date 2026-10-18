request <- jsonlite::fromJSON(commandArgs(TRUE)[1], simplifyVector=FALSE)
pkgs <- lapply(request$packages, function(p) {
  available <- requireNamespace(p,quietly=TRUE)
  desc <- if(available) packageDescription(p) else NULL
  bioc <- available && (!is.null(desc$biocViews) || !is.null(desc$git_url) && grepl("bioconductor",desc$git_url))
  list(id=paste0(if(bioc) "bioconductor:" else "cran:",p),name=p,ecosystem=if(bioc) "bioconductor" else "cran",version=if(available) as.character(packageVersion(p)) else NULL,location=if(available) find.package(p) else NULL,metadataMD5=if(available)unname(tools::md5sum(file.path(find.package(p),"DESCRIPTION"))) else NULL)
})
cat(jsonlite::toJSON(list(identity=list(path=normalizePath(file.path(R.home("bin"),"Rscript"))),version=as.character(getRversion()),architecture=R.version$arch,libraryPaths=as.list(.libPaths()),bioconductorRelease=if(requireNamespace("BiocManager",quietly=TRUE)) as.character(BiocManager::version()) else NULL,packages=pkgs),auto_unbox=TRUE,null="null"))
