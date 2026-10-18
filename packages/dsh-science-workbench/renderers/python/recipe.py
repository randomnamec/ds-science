import os
"""Versioned native Python analysis/render adapter. No parameter is executed as code."""
import json, sys, pathlib, math, warnings
import numpy as np
from scipy import stats, cluster, spatial, optimize
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse
from sklearn import metrics, manifold

VERSION='1'

def adjust(p, method):
    p=np.asarray(p,float); n=len(p)
    if method=='none':return p
    if method=='bonferroni':return np.minimum(1,p*n)
    ix=np.argsort(p); q=np.minimum.accumulate((p[ix]*n/np.arange(1,n+1))[::-1])[::-1]
    result=np.empty(n);result[ix]=np.minimum(q,1);return result

def matrix(data,p):
    x=np.array(data['matrix'],float); indices=[data['features'].index(g) for g in p['features']]
    x=x[:,indices]; features=np.array(p['features']); keep=np.var(x,axis=0,ddof=1)>p.get('minVariance',-1)
    x=x[:,keep]; features=features[keep]
    if x.shape[1]<2 or x.shape[0]<3:raise ValueError('PCA/embedding needs at least 3 samples and 2 varying features')
    if p.get('center'):x=x-x.mean(axis=0)
    if p.get('scale'):x=x/np.std(x,axis=0,ddof=1)
    return x,features.tolist()

def pca(data,p):
    x,features=matrix(data,p);u,s,vt=np.linalg.svd(x,full_matrices=False);k=min(p['components'],len(s))
    return {'scores':(u[:,:k]*s[:k]).tolist(),'loadings':vt[:k].T.tolist(),'variance':(s*s/(s*s).sum()).tolist(),'features':features,'method':'SVD','n':len(x)}

def enrichment_score(names,scores,members,weight):
    hits=np.array([g in members for g in names]);nh=int(hits.sum())
    if not nh or nh==len(names):raise ValueError('Gene set must overlap some but not all ranked genes')
    w=np.abs(scores)**weight;total=w[hits].sum()
    increments=np.where(hits,w/(total or nh),-1/(len(names)-nh));curve=np.cumsum(increments)
    return float(curve[np.argmax(np.abs(curve))]),curve,hits

def analyze(t,d,p):
    rng=np.random.default_rng(p.get('seed',42));rows=d.get('rows',[])
    if t in ['bar','line','scatter','box','violin']:
        records=[dict(r) for r in rows]
        for r in records:
            y=float(r[p['y']]);r['_y']=math.log1p(y) if p['transform']=='log1p' else y
        out={'rows':records,'n':len(records),'summary':[],'method':'fixed data mapping'}
        keys=list(dict.fromkeys((str(r[p['x']]),str(r[p['group']]),str(r.get(p['facet'],'')) if p['facet']!='none' else '') for r in records))
        for x,g,f in keys:
            vals=np.array([r['_y'] for r in records if str(r[p['x']])==x and str(r[p['group']])==g and (p['facet']=='none' or str(r[p['facet']])==f)])
            sd=float(np.std(vals,ddof=1)) if len(vals)>1 else 0;se=sd/math.sqrt(len(vals));mean=float(np.median(vals) if p.get('summary')=='median' else np.mean(vals))
            error={'none':0,'sd':sd,'se':se,'ci95':se*stats.t.ppf(.975,max(1,len(vals)-1))}.get(p.get('error'),0)
            out['summary'].append({'x':x,'group':g,'facet':f,'n':len(vals),'value':mean,'error':float(error)})
        groups=list(dict.fromkeys(str(r[p['group']]) for r in records))
        if t in ['box','violin'] and len(groups)==2:
            a,b=[np.array([r['_y'] for r in records if str(r[p['group']])==g]) for g in groups]
            if p['paired'] and len(a)!=len(b):raise ValueError('Paired groups require equal observations in declared order')
            test=(stats.ttest_rel(a,b) if p['paired'] else stats.ttest_ind(a,b,equal_var=False)) if p['test']=='welch' else (stats.wilcoxon(a,b) if p['paired'] else stats.mannwhitneyu(a,b))
            out['test']={'statistic':float(test.statistic),'p':float(test.pvalue),'paired':p['paired'],'method':p['test']}
        return out
    if t=='correlation':
        x=np.array([[r[c] for c in p['columns']] for r in rows],float);n=x.shape[1];corr=np.eye(n);pv=np.zeros((n,n))
        for i in range(n):
            for j in range(i+1,n):corr[i,j],pv[i,j]=(stats.pearsonr if p['method']=='pearson' else stats.spearmanr)(x[:,i],x[:,j]);corr[j,i]=corr[i,j];pv[j,i]=pv[i,j]
        return {'matrix':corr.tolist(),'p':pv.tolist(),'columns':p['columns'],'method':p['method'],'n':len(x)}
    if t=='volcano':
        if d.get('differential'):
            rows=d['differential']
            return {'genes':[r['gene'] for r in rows],'logFC':[r['logFC'] for r in rows],'p':[r['p'] for r in rows],'padj':[r['padj'] for r in rows],'method':'provided differential statistics; upstream statistical test NOT_RUN'}
        x=np.asarray(d['matrix'],float);groups=np.asarray(d['groups']);a=x[groups==p['groupA']];b=x[groups==p['groupB']]
        if len(a)<2 or len(b)<2:raise ValueError('Differential test requires replicate observations')
        test=stats.ttest_rel(b,a,axis=0) if p['paired'] else stats.ttest_ind(b,a,axis=0,equal_var=False)
        pv=np.nan_to_num(test.pvalue,nan=1);keep=x.mean(axis=0)>=p['minMean'];adj=adjust(pv[keep],p['adjust']);fc=np.log2((b.mean(axis=0)+1)/(a.mean(axis=0)+1))
        return {'genes':np.asarray(d['features'])[keep].tolist(),'logFC':fc[keep].tolist(),'p':pv[keep].tolist(),'padj':adj.tolist(),'method':'paired t' if p['paired'] else 'Welch t on supplied preprocessed matrix','contrast':[p['groupB'],p['groupA']]}
    if t=='heatmap':
        x=np.array(d['matrix'],float)[:,[d['features'].index(g) for g in p['features']]].T
        axis=1 if p['standardize']=='row' else 0
        if p['standardize']!='none':x=(x-x.mean(axis=axis,keepdims=True))/np.maximum(x.std(axis=axis,ddof=1,keepdims=True),1e-12)
        order=lambda a:cluster.hierarchy.leaves_list(cluster.hierarchy.linkage(spatial.distance.pdist(a,metric=p['distance']),method=p['linkage'])).tolist()
        ri=order(x) if p['clusterRows'] else list(range(len(x)));ci=order(x.T) if p['clusterColumns'] else list(range(x.shape[1]))
        return {'matrix':x.tolist(),'rowOrder':ri,'columnOrder':ci,'features':p['features'],'samples':d['samples'],'groups':d.get('groups',[])}
    if t=='pca':return pca(d,p)
    if t in ['umap','tsne','cluster']:
        if t in ['umap','tsne'] and d.get('fixedEmbedding'):
            return {'embedding':d['embedding'],'groups':d['groups'],'method':'fixed embedding; upstream embedding computation NOT_RUN'}
        base=pca(d,p);x=np.array(base['scores'])
        if t=='tsne':embedding=manifold.TSNE(n_components=2,perplexity=p['perplexity'],max_iter=p['iterations'],random_state=p['seed'],init='pca',learning_rate='auto').fit_transform(x)
        else:
            import umap
            embedding=umap.UMAP(n_neighbors=p['neighbors'],min_dist=p['minDist'],random_state=p['seed'],n_jobs=1).fit_transform(x)
        out={'embedding':embedding.tolist(),'pca':base,'groups':d.get('groups',[]),'method':t}
        if t=='cluster':
            import networkx as nx
            from sklearn.neighbors import kneighbors_graph
            adj=kneighbors_graph(x,p['neighbors'],mode='connectivity',include_self=False);g=nx.from_scipy_sparse_array(adj.maximum(adj.T));parts=nx.community.louvain_communities(g,resolution=p['resolution'],seed=p['seed']);labels=np.zeros(len(x),int)
            for i,part in enumerate(parts):labels[list(part)]=i+1
            out['clusters']=labels.tolist();out['method']='PCA -> kNN -> Louvain; UMAP visual embedding'
        return out
    if t in ['enrichment_dot','enrichment_bar']:
        universe=set(p['background']);genes=set(p['genes']);out=[]
        for name,gs in d['geneSets'].items():
            members=set(gs)&universe
            if not p['minSize']<=len(members)<=p['maxSize']:continue
            k=len(genes&members);pv=stats.hypergeom.sf(k-1,len(universe),len(members),len(genes))
            out.append({'name':name,'overlap':k,'size':len(members),'p':float(pv),'ratio':k/max(1,len(genes))})
        if not out:raise ValueError('No gene set satisfies the declared universe and size constraints')
        for row,q in zip(out,adjust([r['p'] for r in out],p['adjust'])):row['padj']=float(q)
        return {'sets':out,'background':len(universe),'inputGenes':len(genes),'geneSetVersion':p['geneSetVersion'],'method':'hypergeometric ORA'}
    if t=='gsea':
        ranked={}
        for row in d['ranked']:
            if row['gene'] in ranked and p['duplicates']=='error':raise ValueError('Duplicate ranked gene')
            if row['gene'] not in ranked or abs(row['score'])>abs(ranked[row['gene']]):ranked[row['gene']]=row['score']
        pairs=sorted(ranked.items(),key=lambda r:(r[1],r[0]),reverse=p['direction']=='descending');names=[r[0] for r in pairs];scores=np.array([r[1] for r in pairs]);out=[]
        for name,gs in d['geneSets'].items():
            members=set(gs)&set(names)
            if not p['minSize']<=len(members)<=p['maxSize'] or len(members)==len(names):continue
            es,curve,hits=enrichment_score(names,scores,members,p['weight']);null=np.array([enrichment_score(names,scores,set(rng.choice(names,len(members),replace=False)),p['weight'])[0] for _ in range(p['permutations'])]);same=null[null*es>=0];pv=(1+sum(abs(same)>=abs(es)))/(1+len(same));nes=es/(np.mean(abs(same)) if len(same) else 1)
            out.append({'name':name,'ES':es,'NES':float(nes),'p':float(pv),'curve':curve.tolist(),'hits':np.where(hits)[0].tolist(),'size':len(members)})
        if not out:raise ValueError('No valid ranked gene sets')
        for row,q in zip(out,adjust([r['p'] for r in out],p['adjust'])):row['padj']=float(q)
        return {'sets':out,'rankedGenes':names,'geneSetVersion':p['geneSetVersion'],'method':'weighted preranked GSEA; gene-label permutation; sign-specific null; plus-one p'}
    if t=='cell_proportion':
        groups=list(dict.fromkeys(str(r[p['group']]) for r in rows));cats=list(dict.fromkeys(str(r[p['category']]) for r in rows));counts=np.array([[sum(str(r[p['group']])==g and str(r[p['category']])==c for r in rows) for c in cats] for g in groups]);values=counts/counts.sum(axis=1,keepdims=True) if p['normalize'] else counts
        return {'groups':groups,'categories':cats,'counts':counts.tolist(),'values':values.tolist()}
    if t=='gene_expression':
        x=np.array(d['matrix'])[:,d['features'].index(p['gene'])];x=np.log1p(x) if p['transform']=='log1p' else x
        return {'values':x.tolist(),'groups':d['groups'],'gene':p['gene'],'embedding':d.get('embedding'),'n':len(x)}
    if t=='km':
        output=[];z=stats.norm.ppf((1+p['confidence'])/2)
        for g in dict.fromkeys(str(r[p['group']]) for r in rows):
            subset=[r for r in rows if str(r[p['group']])==g];times=np.array([r[p['time']] for r in subset]);events=np.array([r[p['event']]==p['eventValue'] for r in subset]);s=1.;green=0.;curve=[{'time':0.,'survival':1.,'lower':1.,'upper':1.,'atRisk':len(times),'events':0}]
            for time in sorted(set(times[events])):
                n=sum(times>=time);e=sum((times==time)&events);s*=1-e/n;green+=e/(n*(n-e)) if n>e else 0
                se=s*math.sqrt(green);curve.append({'time':float(time),'survival':s,'lower':max(0,s-z*se),'upper':min(1,s+z*se),'atRisk':int(n),'events':int(e)})
            output.append({'group':g,'curve':curve,'n':len(times)})
        return {'strata':output,'method':'Kaplan-Meier; Greenwood plain CI','eventValue':p['eventValue']}
    if t=='forest':
        x=np.array([[r[c] for c in p['covariates']] for r in rows],float);time=np.array([r[p['time']] for r in rows]);event=np.array([r[p['event']]==p['eventValue'] for r in rows]);xmean=x.mean(axis=0);x=x-xmean
        def likelihood(beta):
            eta=x@beta;loss=0.;grad=np.zeros(x.shape[1]);hess=np.zeros((x.shape[1],x.shape[1]))
            for t0 in set(time[event]):
                deaths=(time==t0)&event;risk=time>=t0;k=deaths.sum();xr=x[risk];shift=max(eta[risk]);w=np.exp(eta[risk]-shift);s=w.sum();mu=(xr*w[:,None]).sum(axis=0)/s
                loss+=k*(math.log(s)+shift)-eta[deaths].sum();grad+=k*mu-x[deaths].sum(axis=0);hess+=k*((xr.T*w)@xr/s-np.outer(mu,mu))
            return loss,grad,hess
        opt=optimize.minimize(lambda b:likelihood(b)[:2],np.zeros(x.shape[1]),jac=True,method='BFGS');beta=opt.x;se=np.sqrt(np.diag(np.linalg.inv(likelihood(beta)[2])));z=stats.norm.ppf((1+p['confidence'])/2)
        if not opt.success and np.linalg.norm(likelihood(beta)[1])>1e-5:raise ValueError('Cox optimizer did not converge')
        return {'terms':p['covariates'],'beta':beta.tolist(),'HR':np.exp(beta).tolist(),'lower':np.exp(beta-z*se).tolist(),'upper':np.exp(beta+z*se).tolist(),'p':(2*stats.norm.sf(abs(beta/se))).tolist(),'method':'Cox proportional hazards; Breslow ties; numeric covariates','n':len(x),'events':int(event.sum())}
    if t=='roc':
        y=np.array([r[p['label']]==p['positive'] for r in rows]);score=np.array([r[p['score']] for r in rows]);score=score if p['scoreDirection']=='higher' else -score
        if len(set(y))!=2:raise ValueError('ROC requires positive and negative samples')
        fpr,tpr,threshold=metrics.roc_curve(y,score);return {'fpr':fpr.tolist(),'tpr':tpr.tolist(),'thresholds':[None if not np.isfinite(t) else float(t) for t in threshold],'AUC':float(metrics.auc(fpr,tpr)),'positive':p['positive'],'validation':p['validation'],'n':len(y)}
    raise ValueError('Unsupported adapter '+t)

def render(t,d,r,p,path):
    plt.rcParams.update({'font.size':p['fontSize'],'font.family':{'sans':'sans-serif','serif':'serif','monospace':'monospace'}[p['fontFamily']]})
    fig,ax=plt.subplots(figsize=(p['width'],p['height']));col=p['color'];cmap=p['palette'];alpha=p['alpha'];lw=p['lineWidth'];size=p['pointSize']**2
    if t in ['bar','line','scatter','box','violin']:
        rows=r['rows'];groups=list(dict.fromkeys(str(row[p['group']]) for row in rows));facets=list(dict.fromkeys(str(row[p['facet']]) for row in rows)) if p['facet']!='none' else ['']
        if len(facets)>1:
            plt.close(fig);fig,axes=plt.subplots(1,len(facets),figsize=(p['width'],p['height']),squeeze=False);axes=axes[0]
        else:axes=[ax]
        rng=np.random.default_rng(p['seed'])
        for ax,facet in zip(axes,facets):
            subset=[row for row in rows if p['facet']=='none' or str(row[p['facet']])==facet]
            if t=='bar':
                bars=[s for s in r['summary'] if s['facet']==facet];bars=sorted(bars,key=lambda s:s['value'],reverse=p['sort']=='descending') if p['sort']!='input' else bars
                ax.bar(range(len(bars)),[b['value'] for b in bars],yerr=[b['error'] for b in bars],color=col,alpha=alpha);ax.set_xticks(range(len(bars)),[b['x']+' / '+b['group'] for b in bars],rotation=45)
            elif t in ['box','violin']:
                values=[[row['_y'] for row in subset if str(row[p['group']])==g] for g in groups]
                if t=='box':ax.boxplot(values,tick_labels=groups,patch_artist=True,boxprops={'facecolor':col,'alpha':alpha})
                else:
                    parts=ax.violinplot(values,showmedians=True)
                    for part in parts['bodies']:part.set_facecolor(col);part.set_alpha(alpha)
                    ax.set_xticks(range(1,len(groups)+1),groups)
                if p['jitter']:
                    for i,vs in enumerate(values):ax.scatter(i+1+rng.uniform(-p['jitter'],p['jitter'],len(vs)),vs,s=size,c=col,alpha=alpha)
            else:
                for i,g in enumerate(groups):
                    rec=[row for row in subset if str(row[p['group']])==g];rec=sorted(rec,key=lambda row:row[p['x']],reverse=p['sort']=='descending') if p['sort']!='input' else rec;x=[row[p['x']] for row in rec];y=[row['_y'] for row in rec]
                    if p['jitter'] and all(isinstance(v,(float,int)) for v in x):x=np.array(x)+rng.uniform(-p['jitter'],p['jitter'],len(x))
                    color=plt.get_cmap(cmap)(i/max(1,len(groups)-1)) if len(groups)>1 else col
                    if t=='line':ax.plot(x,y,label=g,color=color,linewidth=lw,alpha=alpha)
                    else:ax.scatter(x,y,label=g,color=color,s=size,alpha=alpha,edgecolors=col,linewidths=.5)
                if p['legend']:ax.legend()
            if facet:ax.set_title(facet)
    elif t in ['correlation','heatmap']:
        x=np.array(r['matrix']);x=x[np.ix_(r['rowOrder'],r['columnOrder'])] if t=='heatmap' else x;image=ax.imshow(x,aspect='auto',cmap=cmap);fig.colorbar(image,ax=ax)
        labels=np.array(r['features'])[r['rowOrder']] if t=='heatmap' else r['columns'];ax.set_yticks(range(len(labels)),labels)
        xlabels=np.array(r['samples'])[r['columnOrder']] if t=='heatmap' else labels;ax.set_xticks(range(len(xlabels)),xlabels,rotation=90)
        if t=='heatmap' and p['annotation']:ax.set_xlabel('Samples / groups: '+', '.join(map(str,r['groups'])))
    elif t=='volcano':
        y=-np.log10(np.maximum(r[p['pField']],1e-300));fc=np.array(r['logFC']);highlight=(np.array(r[p['pField']])<=p['highlightP'])&(abs(fc)>=p['highlightFC']);ax.scatter(fc,y,c=np.where(highlight,col,'#aaaaaa'),s=size,alpha=alpha);ax.axhline(-math.log10(max(p['highlightP'],1e-300)),ls='--',lw=lw);ax.axvline(p['highlightFC'],ls='--',lw=lw);ax.axvline(-p['highlightFC'],ls='--',lw=lw)
        for i in np.argsort(y)[-p['topN']:] if p['topN'] else []:ax.annotate(r['genes'][i],(fc[i],y[i]))
        if p['legend']:
            from matplotlib.lines import Line2D
            ax.legend(handles=[Line2D([0],[0],marker='o',color=col,linestyle='',label='Within highlight thresholds'),Line2D([0],[0],marker='o',color='#aaaaaa',linestyle='',label='Other observations')])
    elif t in ['pca','umap','tsne','cluster']:
        x=np.array(r['scores'] if t=='pca' else r['embedding']);x=x[:,[p['pcX']-1,p['pcY']-1]] if t=='pca' else x;groups=r.get('clusters',d.get('groups',['all']*len(x)))
        for i,g in enumerate(dict.fromkeys(groups)):
            points=x[np.array(groups)==g];color=col if len(set(groups))==1 else plt.get_cmap(cmap)(i/max(1,len(set(groups))-1));ax.scatter(*points.T,label=str(g),s=size,color=color,alpha=alpha)
            if t=='pca' and p['ellipse'] and len(points)>2:
                v,w=np.linalg.eigh(np.cov(points.T));width,height=2*np.sqrt(np.maximum(v,0)*stats.chi2.ppf(p['ellipseLevel'],2));angle=np.degrees(np.arctan2(w[1,0],w[0,0]));ax.add_patch(Ellipse(points.mean(axis=0),width,height,angle=angle,fill=False,edgecolor=color,linewidth=lw))
        if p['legend']:ax.legend()
        if t=='pca':ax.set_xlabel(f"PC{p['pcX']} ({r['variance'][p['pcX']-1]:.1%})");ax.set_ylabel(f"PC{p['pcY']} ({r['variance'][p['pcY']-1]:.1%})")
    elif t in ['enrichment_dot','enrichment_bar']:
        sets=sorted(r['sets'],key=lambda s:s['padj'])[:p['topN']];ys=np.arange(len(sets));labels=[s['name'] for s in sets]
        if t=='enrichment_bar':ax.barh(ys,[-math.log10(max(s['padj'],1e-300)) for s in sets],color=col,alpha=alpha)
        else:
            im=ax.scatter([s['ratio'] for s in sets],ys,s=[max(1,s['overlap'])*size for s in sets],c=[-math.log10(max(s['padj'],1e-300)) for s in sets],cmap=cmap,alpha=alpha);fig.colorbar(im,ax=ax) if p['legend'] else None
        ax.set_yticks(ys,labels)
    elif t=='gsea':
        s=next((s for s in r['sets'] if s['name']==p['geneSet']),None)
        if s is None:raise ValueError('Selected gene set absent in fixed result; select an eligible gene set')
        ax.plot(s['curve'],color=col,lw=lw);ax.scatter(s['hits'],np.zeros(len(s['hits'])),marker='|',c=col);ax.set_title(f"{p['geneSet']} ES={s['ES']:.3g} NES={s['NES']:.3g} q={s['padj']:.3g}")
    elif t=='cell_proportion':
        values=np.array(r['values']);bottom=np.zeros(len(values))
        for i,cat in enumerate(r['categories']):ax.bar(r['groups'],values[:,i],bottom=bottom,label=cat,color=plt.get_cmap(cmap)(i/max(1,len(r['categories'])-1)),alpha=alpha);bottom+=values[:,i]
        if p['legend']:ax.legend()
    elif t=='gene_expression':
        groups=r['groups'];vals=np.array(r['values']);unique=list(dict.fromkeys(groups))
        if p['display']=='feature':
            if not r.get('embedding'):raise ValueError('Feature display needs a fixed input embedding')
            im=ax.scatter(*np.array(r['embedding']).T,c=vals,cmap=cmap,s=size,alpha=alpha);fig.colorbar(im,ax=ax)
        elif p['display']=='dot':ax.scatter(range(len(unique)),[vals[np.array(groups)==g].mean() for g in unique],s=[max(1,sum(vals[np.array(groups)==g]>0))*size for g in unique],c=col,alpha=alpha);ax.set_xticks(range(len(unique)),unique)
        else:
            parts=ax.violinplot([vals[np.array(groups)==g] for g in unique],showmedians=True)
            for body in parts['bodies']:body.set_facecolor(col);body.set_alpha(alpha)
            ax.set_xticks(range(1,len(unique)+1),unique)
    elif t=='km':
        for i,s in enumerate(r['strata']):
            x=[c['time'] for c in s['curve']];y=[c['survival'] for c in s['curve']];ax.step(x,y,where='post',label=s['group'],lw=lw);ax.fill_between(x,[c['lower'] for c in s['curve']],[c['upper'] for c in s['curve']],step='post',alpha=alpha*.2)
        ax.set_xlabel(p['timeUnit']);ax.set_ylabel('Survival probability');ax.set_ylim(0,1.05)
        if p['legend']:ax.legend()
    elif t=='forest':
        hr=np.array(r['HR']);ax.errorbar(hr,range(len(hr)),xerr=[hr-np.array(r['lower']),np.array(r['upper'])-hr],fmt='o',color=col,linewidth=lw,markersize=p['pointSize']);ax.axvline(1,ls='--');ax.set_yticks(range(len(hr)),r['terms']);ax.set_xscale('log');ax.set_xlabel('Hazard ratio (reference: covariate +1 unit)')
    elif t=='roc':ax.plot(r['fpr'],r['tpr'],color=col,lw=lw,label=f"AUC={r['AUC']:.4f}");ax.plot([0,1],[0,1],ls='--',color='#888888');ax.set_xlabel('False positive rate');ax.set_ylabel('True positive rate');ax.set_title(f"AUC={r['AUC']:.4f}")
    for ax in fig.axes[:len(facets)] if t in ['bar','line','scatter','box','violin'] else [ax]:
        if p['xLabel']:ax.set_xlabel(p['xLabel'])
        if p['yLabel']:ax.set_ylabel(p['yLabel'])
        if p.get('xLimits'):ax.set_xlim(p['xLimits'])
        if p.get('yLimits'):ax.set_ylim(p['yLimits'])
        if p['logX']:ax.set_xscale('log')
        if p['logY']:ax.set_yscale('log')
    fig.suptitle(p['title']);fig.tight_layout();fig.savefig(path,format=p['format'],dpi=p['dpi'],transparent=p['exportBackground']=='transparent',facecolor=p['exportBackground'] if p['exportBackground']!='transparent' else 'none');plt.close(fig)

def main():
    req=json.load(open(sys.argv[1]));
    if os.name=='nt':
        for k in ('input','directory','fixedResults'):
            if k in req:
                for mount in ('inputs','outputs'):
                    prefix='/'+mount
                    if req[k]==prefix or req[k].startswith(prefix+'/'): req[k]=os.environ['SCIENCE_'+mount.upper()]+req[k][len(prefix):]
    d=json.load(open(req['input']));p={'color':'#285d49','palette':'viridis','pointSize':3,'lineWidth':1.5,'alpha':.8,'legend':False,'logX':False,'logY':False,'sort':'input','seed':42,**req['parameters']};t=req['type'];out=pathlib.Path(req['directory']);
    if t in ['box','violin']:p['x']=p['group']
    out.mkdir(parents=True,exist_ok=True)
    result=json.load(open(req['fixedResults'])) if req.get('fixedResults') else analyze(t,d,p)
    json.dump(result,open(out/'results.json','w'),sort_keys=True,allow_nan=False)
    if req.get('analysisOnly'):
        print(json.dumps({'ok':True,'resultPath':str(out/'results.json'),'adapterVersion':VERSION,'language':'python','scientificMethod':result.get('method','fixed cohort summary')}))
        return
    render(t,d,result,p,out/('figure.'+p['format']))
    previewPath=out/('figure.png' if p['format']=='png' else 'preview.png')
    if p['format']!='png':render(t,d,result,{**p,'format':'png'},previewPath)
    print(json.dumps({'previewPath':str(previewPath),'ok':True,'resultPath':str(out/'results.json'),'figurePath':str(out/('figure.'+p['format'])),'adapterVersion':VERSION,'language':'python','scientificMethod':result.get('method','fixed cohort summary')}))
if __name__=='__main__':main()
