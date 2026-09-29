hidden_scale <- 1
scale <- hidden_scale
# Reviewed synthetic example, calculated by real R rather than a Python substitute.
parameters <- jsonlite::fromJSON('parameters.json')
set.seed(if (is.null(parameters$seed)) 7 else parameters$seed)
d <- read.csv('data.csv',stringsAsFactors=FALSE)
scale <- if (is.null(parameters$scale)) 1 else parameters$scale
d$value <- d$value * scale
groups <- sort(unique(d$group))
summary <- data.frame(group=groups,n=sapply(groups,function(g)sum(d$group==g)),mean=sapply(groups,function(g)mean(d$value[d$group==g])),unit='synthetic_units',row.names=NULL)
write.csv(summary,'summary.csv',row.names=FALSE)
d$unit <- 'synthetic_units'
write.csv(d[,c('sample_id','group','value','unit')],'plotdata.csv',row.names=FALSE)
png('plot.png',width=640,height=480,type='cairo')
plot(match(d$group,groups),d$value,xaxt='n',xlab='Group',ylab='Synthetic units',main='SYNTHETIC: Group values and mean',xlim=c(.5,length(groups)+.5),pch=19,col=match(d$group,groups)+1)
axis(1,at=seq_along(groups),labels=groups)
for(i in seq_along(groups))segments(i-.15,summary$mean[i],i+.15,summary$mean[i],lwd=2)
dev.off()
cat('SYNTHETIC computation completed from registered bytes\n')

