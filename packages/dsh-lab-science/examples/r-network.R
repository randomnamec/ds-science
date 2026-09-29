x <- try(socketConnection("198.51.100.1",port=443,open="r+",timeout=1),silent=TRUE);cat(if(inherits(x,"try-error")) "EGRESS_DENIED" else "EGRESS_UNEXPECTED")
