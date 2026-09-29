# Sparse resource negative; deliberate file-size limit, not OOM.
x <- file('oversize.bin','wb');seek(x,where=67108865,origin='start');writeBin(as.raw(1),x);close(x)
