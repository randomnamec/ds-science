# Native R scientific recipes and ggplot2 renderers. Parameters never become code.
suppressPackageStartupMessages(library(jsonlite))
suppressPackageStartupMessages(library(ggplot2))
vec <- function(x) unlist(x,use.names=FALSE)
mat <- function(x) if(is.matrix(x)) x else do.call(rbind,lapply(x,vec))
frame <- function(rows) as.data.frame(do.call(rbind,lapply(rows,function(x) as.data.frame(x,stringsAsFactors=FALSE,check.names=FALSE))))
adjust <- function(p,method) p.adjust(p,method=if(method=="none") "none" else method)
prepare_matrix <- function(d,p) {
 x <- mat(d$matrix)[,match(vec(p$features),vec(d$features)),drop=FALSE];keep<-apply(x,2,var)>p$minVariance;x<-x[,keep,drop=FALSE]
 if(nrow(x)<3 || ncol(x)<2) stop("PCA/embedding requires at least 3 samples and 2 varying features")
 if(isTRUE(p$center)) x<-sweep(x,2,colMeans(x),"-")
 if(isTRUE(p$scale)) x<-sweep(x,2,apply(x,2,sd),"/")
 list(x=x,features=vec(p$features)[keep])
}
pca <- function(d,p) {
 a<-prepare_matrix(d,p);sv<-svd(a$x);k<-min(p$components,length(sv$d));list(scores=sv$u[,seq_len(k),drop=FALSE]%*%diag(sv$d[seq_len(k)],nrow=k),loadings=sv$v[,seq_len(k),drop=FALSE],variance=sv$d^2/sum(sv$d^2),features=a$features,method="SVD",n=nrow(a$x))
}
escore <- function(names,scores,members,weight) {
 hits<-names %in% members;nh<-sum(hits);if(!nh||nh==length(names))stop("Invalid gene set overlap")
 w<-abs(scores)^weight;total<-sum(w[hits]);if(total==0)w[hits]<-1
 curve<-cumsum(ifelse(hits,w/(if(total==0)nh else total),-1/(length(names)-nh)))
 list(ES=curve[which.max(abs(curve))],curve=curve,hits=which(hits)-1)
}
analyze <- function(t,d,p) {
 set.seed(p$seed %||% 42)
 if(t %in% c("bar","line","scatter","box","violin")) {
  x<-frame(d$rows);x$`_y`<-as.numeric(x[[p$y]]);if(p$transform=="log1p")x$`_y`<-log1p(x$`_y`)
  x$`_facet`<-if(p$facet=="none")"" else as.character(x[[p$facet]])
  keys<-unique(data.frame(x=as.character(x[[p$x]]),group=as.character(x[[p$group]]),facet=x$`_facet`));s<-lapply(seq_len(nrow(keys)),function(i){k<-keys[i,];v<-x$`_y`[as.character(x[[p$x]])==k$x&as.character(x[[p$group]])==k$group&x$`_facet`==k$facet];sd<-if(length(v)>1)sd(v) else 0;se<-sd/sqrt(length(v));error<-switch(p$error %||% "none",none=0,sd=sd,se=se,ci95=se*qt(.975,max(1,length(v)-1)));list(x=k$x,group=k$group,facet=k$facet,n=length(v),value=if(identical(p$summary,"median"))median(v) else mean(v),error=error)})
  result<-list(rows=lapply(seq_len(nrow(x)),function(i)as.list(x[i,])),summary=s,n=nrow(x),method="fixed data mapping")
  groups<-unique(x[[p$group]])
  if(t %in% c("box","violin")&&length(groups)==2){a<-x$`_y`[x[[p$group]]==groups[1]];b<-x$`_y`[x[[p$group]]==groups[2]];test<-if(p$test=="welch")t.test(a,b,paired=p$paired) else wilcox.test(a,b,paired=p$paired,exact=FALSE);result$test<-list(statistic=unname(test$statistic),p=test$p.value,paired=p$paired,method=p$test)}
  return(result)
 }
 if(t=="correlation") {
  x<-frame(d$rows)[,vec(p$columns),drop=FALSE];r<-cor(x,method=p$method);pv<-matrix(0,ncol(x),ncol(x));for(i in seq_len(ncol(x)))for(j in seq_len(ncol(x)))if(i!=j)pv[i,j]<-cor.test(x[,i],x[,j],method=p$method,exact=FALSE)$p.value
  return(list(matrix=unname(r),p=pv,columns=p$columns,method=p$method,n=nrow(x)))
 }
 if(t=="volcano") {
  if(!is.null(d$differential)){a<-frame(d$differential);return(list(genes=a$gene,logFC=a$logFC,p=a$p,padj=a$padj,method="provided differential statistics; upstream statistical test NOT_RUN"))}
  x<-mat(d$matrix);groups<-vec(d$groups);a<-x[groups==p$groupA,,drop=FALSE];b<-x[groups==p$groupB,,drop=FALSE];if(nrow(a)<2||nrow(b)<2)stop("Replicates required")
  keep<-colMeans(x)>=p$minMean;pv<-vapply(which(keep),function(i)t.test(b[,i],a[,i],paired=p$paired)$p.value,0.);fc<-log2((colMeans(b)+1)/(colMeans(a)+1));return(list(genes=vec(d$features)[keep],logFC=fc[keep],p=pv,padj=adjust(pv,p$adjust),method=if(p$paired)"paired t" else "Welch t on supplied preprocessed matrix",contrast=c(p$groupB,p$groupA)))
 }
 if(t=="heatmap") {
  x<-t(mat(d$matrix)[,match(vec(p$features),vec(d$features)),drop=FALSE]);if(p$standardize=="row")x<-t(scale(t(x)));if(p$standardize=="column")x<-scale(x);x[!is.finite(x)]<-0
  distance<-function(x)if(p$distance=="correlation")as.dist(1-cor(t(x))) else dist(x)
  ri<-if(p$clusterRows)hclust(distance(x),method=p$linkage)$order else seq_len(nrow(x));ci<-if(p$clusterColumns)hclust(distance(t(x)),method=p$linkage)$order else seq_len(ncol(x))
  return(list(matrix=x,rowOrder=ri-1,columnOrder=ci-1,features=p$features,samples=d$samples,groups=d$groups))
 }
 if(t=="pca")return(pca(d,p))
 if(t %in% c("umap","tsne","cluster")) {
  if(t %in% c("umap","tsne")&&isTRUE(d$fixedEmbedding))return(list(embedding=mat(d$embedding),groups=d$groups,method="fixed embedding; upstream embedding computation NOT_RUN"))
  a<-pca(d,p);x<-a$scores
  embedding<-if(t=="tsne")Rtsne::Rtsne(x,dims=2,perplexity=p$perplexity,max_iter=p$iterations,pca=FALSE,check_duplicates=FALSE,num_threads=1)$Y else uwot::umap(x,n_neighbors=p$neighbors,min_dist=p$minDist,n_components=2,n_threads=1,n_sgd_threads=1,verbose=FALSE)
  result<-list(embedding=embedding,pca=a,groups=d$groups,method=t)
  if(t=="cluster"){dm<-as.matrix(dist(x));diag(dm)<-Inf;edges<-do.call(rbind,lapply(seq_len(nrow(x)),function(i)cbind(i,order(dm[i,])[seq_len(p$neighbors)])));g<-igraph::graph_from_edgelist(edges,directed=FALSE);g<-igraph::simplify(g);result$clusters<-as.integer(igraph::membership(igraph::cluster_louvain(g,resolution=p$resolution)));result$method<-"PCA -> kNN -> Louvain; UMAP visual embedding"}
  return(result)
 }
 if(t %in% c("enrichment_dot","enrichment_bar")) {
  background<-unique(vec(p$background));genes<-unique(vec(p$genes));out<-list()
  for(name in names(d$geneSets)){members<-intersect(vec(d$geneSets[[name]]),background);if(length(members)<p$minSize||length(members)>p$maxSize)next;k<-length(intersect(genes,members));out[[length(out)+1]]<-list(name=name,overlap=k,size=length(members),p=phyper(k-1,length(members),length(background)-length(members),length(genes),lower.tail=FALSE),ratio=k/max(1,length(genes)))}
  if(!length(out))stop("No eligible gene sets");q<-adjust(vapply(out,function(s)s$p,0.),p$adjust);for(i in seq_along(out))out[[i]]$padj<-q[i]
  return(list(sets=out,background=length(background),inputGenes=length(genes),geneSetVersion=p$geneSetVersion,method="hypergeometric ORA"))
 }
 if(t=="gsea") {
  ranked<-frame(d$ranked);if(anyDuplicated(ranked$gene)){if(p$duplicates=="error")stop("Duplicate ranked gene");ranked<-ranked[order(-abs(ranked$score)),];ranked<-ranked[!duplicated(ranked$gene),]}
  ranked<-ranked[order(ranked$score,ranked$gene,decreasing=p$direction=="descending"),];out<-list()
  for(name in names(d$geneSets)){members<-intersect(vec(d$geneSets[[name]]),ranked$gene);if(length(members)<p$minSize||length(members)>p$maxSize||length(members)==nrow(ranked))next;s<-escore(ranked$gene,ranked$score,members,p$weight);null<-replicate(p$permutations,escore(ranked$gene,ranked$score,sample(ranked$gene,length(members)),p$weight)$ES);same<-null[null*s$ES>=0];s$NES<-s$ES/(if(length(same))mean(abs(same)) else 1);s$p<-(1+sum(abs(same)>=abs(s$ES)))/(1+length(same));s$name<-name;s$size<-length(members);out[[length(out)+1]]<-s}
  if(!length(out))stop("No eligible gene sets");q<-adjust(vapply(out,function(s)s$p,0.),p$adjust);for(i in seq_along(out))out[[i]]$padj<-q[i]
  return(list(sets=out,rankedGenes=ranked$gene,geneSetVersion=p$geneSetVersion,method="weighted preranked GSEA; gene-label permutation; sign-specific null; plus-one p"))
 }
 if(t=="cell_proportion") {
  x<-frame(d$rows);groups<-unique(as.character(x[[p$group]]));cats<-unique(as.character(x[[p$category]]));counts<-table(factor(x[[p$group]],levels=groups),factor(x[[p$category]],levels=cats));values<-if(p$normalize)counts/rowSums(counts) else counts
  return(list(groups=groups,categories=cats,counts=unname(unclass(counts)),values=unname(unclass(values))))
 }
 if(t=="gene_expression") {
  values<-mat(d$matrix)[,match(p$gene,vec(d$features))];if(p$transform=="log1p")values<-log1p(values);return(list(values=values,groups=d$groups,gene=p$gene,embedding=d$embedding,n=length(values)))
 }
 if(t=="km") {
  x<-frame(d$rows);fit<-survival::survfit(survival::Surv(as.numeric(x[[p$time]]),x[[p$event]]==p$eventValue)~as.character(x[[p$group]]),conf.int=p$confidence,conf.type="plain");s<-summary(fit);if(is.null(s$strata))s$strata<-rep(unique(as.character(x[[p$group]]))[1],length(s$time));out<-lapply(unique(as.character(s$strata)),function(g){ix<-which(as.character(s$strata)==g);list(group=g,curve=c(list(list(time=0,survival=1,lower=1,upper=1,atRisk=sum(as.character(x[[p$group]])==sub(".*=","",g)),events=0)),lapply(ix,function(i)list(time=s$time[i],survival=s$surv[i],lower=if(is.na(s$lower[i]))0 else s$lower[i],upper=if(is.na(s$upper[i]))0 else s$upper[i],atRisk=s$n.risk[i],events=s$n.event[i]))))})
  return(list(strata=out,method="Kaplan-Meier; Greenwood plain CI",eventValue=p$eventValue))
 }
 if(t=="forest") {
  x<-frame(d$rows);covariates<-vec(p$covariates);z<-as.matrix(x[,covariates,drop=FALSE]);fit<-survival::coxph(survival::Surv(as.numeric(x[[p$time]]),x[[p$event]]==p$eventValue)~z,ties="breslow");b<-unname(coef(fit));se<-sqrt(diag(vcov(fit)));q<-qnorm((1+p$confidence)/2)
  return(list(terms=covariates,beta=b,HR=exp(b),lower=exp(b-q*se),upper=exp(b+q*se),p=2*pnorm(-abs(b/se)),method="Cox proportional hazards; Breslow ties; numeric covariates",n=nrow(x),events=sum(x[[p$event]]==p$eventValue)))
 }
 if(t=="roc") {
  x<-frame(d$rows);labels<-x[[p$label]]==p$positive;if(length(unique(labels))!=2)stop("ROC requires both classes");score<-x[[p$score]]*if(p$scoreDirection=="higher")1 else -1;thresholds<-c(Inf,sort(unique(score),decreasing=TRUE));tpr<-vapply(thresholds,function(s)sum(score>=s&labels)/sum(labels),0.);fpr<-vapply(thresholds,function(s)sum(score>=s&!labels)/sum(!labels),0.);auc<-sum(diff(fpr)*(head(tpr,-1)+tail(tpr,-1))/2)
  return(list(fpr=fpr,tpr=tpr,thresholds=thresholds,AUC=auc,positive=p$positive,validation=p$validation,n=nrow(x)))
 }
 stop("Unsupported adapter")
}
`%||%` <- function(a,b)if(is.null(a))b else a
render <- function(t,d,r,p,path) {
 pal<-function(n)if(p$palette=="coolwarm")colorRampPalette(c("#3b4cc0","white","#b40426"))(n) else hcl.colors(n,if(p$palette=="magma")"Inferno" else "Viridis")
 col<-p$color;alpha<-p$alpha;lw<-p$lineWidth;size<-p$pointSize;g<-NULL
 if(t %in% c("bar","line","scatter","box","violin")) {
  x<-frame(r$rows);x$mappedX<-x[[p$x]];x$mappedY<-as.numeric(x$`_y`);x$mappedGroup<-as.character(x[[p$group]]);if(t=="line"&&p$sort!="input")x<-x[order(x$mappedX,decreasing=p$sort=="descending"),];g<-ggplot(x,aes(mappedX,mappedY))
  if(t=="bar"){s<-frame(r$summary);if(p$sort!="input")s<-s[order(s$value,decreasing=p$sort=="descending"),];s$x<-factor(s$x,levels=unique(s$x));g<-ggplot(s,aes(x,value,fill=group,group=group))+geom_col(position="dodge",alpha=alpha,fill=col)+geom_errorbar(aes(ymin=value-error,ymax=value+error),position=position_dodge(.9),width=.2);if(p$facet!="none")g<-g+facet_wrap(~facet)}
  if(t=="line")g<-g+geom_path(aes(color=mappedGroup,group=mappedGroup),linewidth=lw,alpha=alpha,position=position_jitter(width=p$jitter,height=0,seed=p$seed))
  if(t=="scatter")g<-g+geom_point(aes(fill=mappedGroup),shape=21,color=col,size=size,alpha=alpha,position=position_jitter(width=p$jitter,height=0,seed=p$seed))
  if(t %in% c("box","violin")){g<-ggplot(x,aes(mappedGroup,mappedY));g<-g+(if(t=="box")geom_boxplot(fill=col,alpha=alpha) else geom_violin(fill=col,alpha=alpha));if(p$jitter>0)g<-g+geom_point(position=position_jitter(width=p$jitter,height=0,seed=p$seed),color=col,size=size,alpha=alpha)}
  if(p$facet!="none"&&t!="bar"){x$facetColumn<-as.character(x[[p$facet]]);g$data<-x;g<-g+facet_wrap(~facetColumn)}
 }
 if(t %in% c("correlation","heatmap")) {
  x<-mat(r$matrix);if(t=="heatmap"){ri<-vec(r$rowOrder)+1;ci<-vec(r$columnOrder)+1;labels<-vec(r$features)[ri];samples<-vec(r$samples)[ci];x<-x[ri,ci,drop=FALSE]} else {labels<-samples<-vec(r$columns)}
  a<-expand.grid(row=seq_len(nrow(x)),column=seq_len(ncol(x)));a$value<-as.vector(x);g<-ggplot(a,aes(column,row,fill=value))+geom_tile()+scale_y_continuous(breaks=seq_along(labels),labels=labels)+scale_x_continuous(breaks=seq_along(samples),labels=samples)+theme(axis.text.x=element_text(angle=90));if(t=="heatmap"&&p$annotation)g<-g+labs(caption=paste("Groups:",paste(vec(r$groups),collapse=", ")))
 }
 if(t=="volcano") {
  x<-data.frame(gene=vec(r$genes),fc=vec(r$logFC),p=vec(r[[p$pField]]));x$y<--log10(pmax(x$p,1e-300));x$highlight<-x$p<=p$highlightP&abs(x$fc)>=p$highlightFC;g<-ggplot(x,aes(fc,y))+geom_point(aes(color=highlight),size=size,alpha=alpha)+scale_color_manual(values=c("FALSE"="#aaaaaa","TRUE"=col))+geom_hline(yintercept=-log10(max(p$highlightP,1e-300)),linetype=2,linewidth=lw)+geom_vline(xintercept=c(-1,1)*p$highlightFC,linetype=2,linewidth=lw);if(p$topN>0)g<-g+geom_text(data=head(x[order(-x$y),],p$topN),aes(label=gene),vjust=-.5)
 }
 if(t %in% c("pca","umap","tsne","cluster")) {
  x<-mat(if(t=="pca")r$scores else r$embedding);if(t=="pca")x<-x[,c(p$pcX,p$pcY),drop=FALSE];a<-data.frame(x=x[,1],y=x[,2],group=as.character(vec(r$clusters %||% d$groups)));g<-ggplot(a,aes(x,y,color=group))+geom_point(size=size,alpha=alpha)
  if(t=="pca"){g<-g+labs(x=sprintf("PC%d (%.1f%%)",p$pcX,vec(r$variance)[p$pcX]*100),y=sprintf("PC%d (%.1f%%)",p$pcY,vec(r$variance)[p$pcY]*100));if(p$ellipse)g<-g+stat_ellipse(type="norm",level=p$ellipseLevel,linewidth=lw)}
 }
 if(t %in% c("enrichment_dot","enrichment_bar")){a<-frame(r$sets);a<-head(a[order(a$padj),],p$topN);g<-if(t=="enrichment_bar")ggplot(a,aes(-log10(pmax(padj,1e-300)),reorder(name,padj)))+geom_col(fill=col,alpha=alpha) else ggplot(a,aes(ratio,reorder(name,padj),size=overlap,color=-log10(pmax(padj,1e-300))))+geom_point(alpha=alpha)}
 if(t=="gsea") {
  s<-Filter(function(s)s$name==p$geneSet,r$sets);if(!length(s))stop("Selected gene set absent from fixed results");s<-s[[1]];x<-data.frame(rank=seq_along(vec(s$curve))-1,score=vec(s$curve));g<-ggplot(x,aes(rank,score))+geom_line(color=col,linewidth=lw)+geom_point(data=data.frame(rank=vec(s$hits),score=0),shape="|",color=col)+labs(subtitle=sprintf("ES=%.3g NES=%.3g q=%.3g",s$ES,s$NES,s$padj))
 }
 if(t=="cell_proportion"){v<-mat(r$values);a<-expand.grid(group=vec(r$groups),category=vec(r$categories));a$value<-as.vector(v);g<-ggplot(a,aes(group,value,fill=category))+geom_col(alpha=alpha)}
 if(t=="gene_expression") {
  a<-data.frame(value=vec(r$values),group=vec(r$groups));g<-ggplot(a,aes(group,value))+geom_violin(fill=col,alpha=alpha)
  if(p$display=="dot"){s<-aggregate(value~group,a,mean);n<-aggregate(value~group,transform(a,value=as.numeric(value>0)),sum);s$count<-n$value;g<-ggplot(s,aes(group,value,size=count))+geom_point(color=col,alpha=alpha)}
  if(p$display=="feature"){if(is.null(r$embedding))stop("Fixed embedding required");e<-mat(r$embedding);a$x<-e[,1];a$y<-e[,2];g<-ggplot(a,aes(x,y,color=value))+geom_point(size=size,alpha=alpha)}
 }
 if(t=="km"){a<-do.call(rbind,lapply(r$strata,function(s){a<-frame(s$curve);a$group<-s$group;a}));g<-ggplot(a,aes(time,survival,color=group))+geom_step(linewidth=lw)+geom_ribbon(aes(ymin=lower,ymax=upper,fill=group),alpha=alpha*.2,color=NA)+labs(x=p$timeUnit,y="Survival probability")+coord_cartesian(ylim=c(0,1.05))}
 if(t=="forest"){a<-data.frame(term=vec(r$terms),HR=vec(r$HR),lower=vec(r$lower),upper=vec(r$upper));g<-ggplot(a,aes(HR,term))+geom_point(color=col,size=size)+geom_errorbar(aes(xmin=lower,xmax=upper),orientation="y",color=col,linewidth=lw)+geom_vline(xintercept=1,linetype=2)+scale_x_log10()+labs(x="Hazard ratio (covariate +1 unit)")}
 if(t=="roc"){a<-data.frame(fpr=vec(r$fpr),tpr=vec(r$tpr));g<-ggplot(a,aes(fpr,tpr))+geom_line(color=col,linewidth=lw)+geom_abline(slope=1,intercept=0,linetype=2)+labs(subtitle=sprintf("AUC=%.4f",r$AUC),x="False positive rate",y="True positive rate")}
 if(t=="enrichment_dot"||t=="gene_expression"&&p$display=="dot")g<-g+scale_size_continuous(range=c(size*.7,size*4))
 if(is.null(g))stop("No renderer")
 if(!is.null(p$xLabel)&&nzchar(p$xLabel))g<-g+labs(x=p$xLabel);if(!is.null(p$yLabel)&&nzchar(p$yLabel))g<-g+labs(y=p$yLabel)
 if(!is.null(p$xLimits)||!is.null(p$yLimits))g<-g+coord_cartesian(xlim=vec(p$xLimits),ylim=vec(p$yLimits))
 if(p$logX)g<-g+scale_x_log10();if(p$logY)g<-g+scale_y_log10()
 g<-g+labs(title=p$title)+theme_minimal(base_size=p$fontSize,base_family=p$fontFamily)+theme(legend.position=if(p$legend)"right" else "none",plot.background=element_rect(fill=p$exportBackground,color=NA))
 # Palette is applied only to applicable continuous aesthetics; discrete groups retain native scales.
 if(t %in% c("correlation","heatmap"))g<-g+scale_fill_gradientn(colours=if(p$palette=="coolwarm")c("#3b4cc0","white","#b40426") else pal(20))
 if(t %in% c("enrichment_dot")||t=="gene_expression"&&p$display=="feature")g<-g+scale_color_gradientn(colours=pal(20))
 if(t %in% c("pca","umap","tsne","cluster","line","scatter","cell_proportion","bar","km")){g<-g+scale_color_manual(values=rep(pal(20),10))+scale_fill_manual(values=rep(pal(20),10))}
 if(t=="scatter"&&length(unique(g$data$mappedGroup))==1)g<-g+scale_color_manual(values=col)
 device<-switch(p$format,png="png",pdf="pdf",svg=function(...)grDevices::svg(...),tiff="tiff",stop("Unsupported export format"))
 ggsave(path,g,device=device,width=p$width,height=p$height,units="in",dpi=p$dpi,bg=p$exportBackground,limitsize=TRUE)
}
args<-commandArgs(TRUE);req<-fromJSON(args[1],simplifyVector=FALSE);if(.Platform$OS.type=="windows") for(k in c("input","directory","fixedResults")) if(!is.null(req[[k]])) for(mount in c("inputs","outputs")) {prefix<-paste0("/",mount);if(req[[k]]==prefix||startsWith(req[[k]],paste0(prefix,"/"))) req[[k]]<-paste0(Sys.getenv(paste0("SCIENCE_",toupper(mount))),substring(req[[k]],nchar(prefix)+1))};d<-fromJSON(req$input,simplifyVector=FALSE);p<-modifyList(list(color="#285d49",palette="viridis",pointSize=3,lineWidth=1.5,alpha=.8,legend=FALSE,logX=FALSE,logY=FALSE,sort="input",seed=42),req$parameters);t<-req$type;if(t %in% c("box","violin"))p$x<-p$group;dir.create(req$directory,recursive=TRUE,showWarnings=FALSE)
r<-if(!is.null(req$fixedResults))fromJSON(req$fixedResults,simplifyVector=FALSE) else analyze(t,d,p)
resultPath<-file.path(req$directory,"results.json");figurePath<-file.path(req$directory,paste0("figure.",p$format));write_json(r,resultPath,auto_unbox=TRUE,null="null",digits=16,na="null")
if(isTRUE(req$analysisOnly)){cat(toJSON(list(ok=TRUE,resultPath=resultPath,adapterVersion="1",language="r",scientificMethod=r$method %||% "fixed cohort summary"),auto_unbox=TRUE));quit(status=0)}
render(t,d,r,p,figurePath)
previewPath<-if(p$format=="png")figurePath else file.path(req$directory,"preview.png");if(p$format!="png"){previewParams<-p;previewParams$format<-"png";render(t,d,r,previewParams,previewPath)}
cat(toJSON(list(previewPath=previewPath,ok=TRUE,resultPath=resultPath,figurePath=figurePath,adapterVersion="1",language="r",scientificMethod=r$method %||% "fixed cohort summary"),auto_unbox=TRUE))
