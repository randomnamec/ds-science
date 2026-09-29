x <- try(readLines(parameters$probe_path),silent=TRUE);cat(if(inherits(x,"try-error")) "READ_DENIED" else "READ_UNEXPECTED")
