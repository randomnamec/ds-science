import { fail } from './store.mjs';
import { validate } from './contracts.mjs';
export const plotTypes=['bar','line','scatter','box','violin','correlation','volcano','heatmap','pca','enrichment_dot','enrichment_bar','gsea','umap','tsne','cell_proportion','gene_expression','cluster','km','forest','roc'];
const parameter=(key,label,type,defaultValue,effect='STYLE',extra={})=>({key,label,type,default:defaultValue,group:effect==='ANALYSIS'?'统计/分析':effect==='EXPORT'?'导出':effect==='VIEW'?'展示内容':'外观',effect,explanation:effect==='ANALYSIS'?'修改后等待应用；重新运行科学配方。':'复用固定科学结果重绘。',nodes:effect==='ANALYSIS'?['analyze','render','claims','report','review']:['render'],unit:null,advanced:false,...extra});
const num=(k,l,v,lo,hi,e='STYLE',extra={})=>parameter(k,l,'number',v,e,{minimum:lo,maximum:hi,...extra});
const int=(k,l,v,lo,hi,e='ANALYSIS')=>parameter(k,l,'integer',v,e,{minimum:lo,maximum:hi});
const bool=(k,l,v,e='ANALYSIS')=>parameter(k,l,'boolean',v,e);
const choice=(k,l,v,values,e='VIEW')=>parameter(k,l,'string',v,e,{enum:values,control:'select'});
const multi=(k,l,v,values,e='ANALYSIS')=>parameter(k,l,'array',v,e,{items:{type:'string',enum:values},maxItems:100000,uniqueItems:true,control:'multiselect'});
export function parameterSchema(type,data){
 if(!plotTypes.includes(type))fail('SCIENCE_PLOT_TYPE_UNSUPPORTED');
 const fixedEmbedding=['umap','tsne'].includes(type)&&data.fixedEmbedding===true;
 const columns=Object.keys(data.rows?.[0]??{x:0,y:0,group:''});const numeric=columns.filter(c=>data.rows?.every(r=>typeof r[c]==='number'));
 const features=data.features??[],groups=[...new Set(data.groups??data.rows?.map(r=>r.group)??['A','B'])].map(String);
 const common=[parameter('title','标题','string',type,'STYLE',{maxLength:200}),parameter('color','主色','string','#285d49','STYLE',{pattern:'^#[a-fA-F0-9]{6}$',control:'color'}),choice('palette','配色','viridis',['viridis','magma','coolwarm'],'STYLE'),num('fontSize','字体大小',12,6,32),choice('fontFamily','字体','sans',['sans','serif','monospace'],'STYLE'),num('pointSize','点大小',3,0.5,20),num('lineWidth','线宽',1.5,0.1,10),num('alpha','透明度',0.8,0.05,1),parameter('xLabel','横轴标题','string','','STYLE',{maxLength:200}),parameter('yLabel','纵轴标题','string','','STYLE',{maxLength:200}),bool('legend','图例',true,'STYLE'),bool('logX','对数横轴',false,'VIEW'),bool('logY','对数纵轴',false,'VIEW'),num('width','宽度',7,2,20,'EXPORT',{unit:'inch'}),num('height','高度',5,2,20,'EXPORT',{unit:'inch'}),int('dpi','分辨率',150,72,600,'EXPORT'),choice('format','格式','png',['png','pdf','svg','tiff'],'EXPORT'),choice('exportBackground','背景','white',['white','transparent'],'EXPORT')];
 common.push(parameter('xLimits','横轴范围','array',null,'VIEW',{control:'range',type:['array','null'],items:{type:'number'},minItems:2,maxItems:2}),parameter('yLimits','纵轴范围','array',null,'VIEW',{control:'range',type:['array','null'],items:{type:'number'},minItems:2,maxItems:2}));
 const params=[];const add=(...p)=>params.push(...p);const matrix=()=>add(multi('features','使用特征',features,features),bool('center','中心化',true),bool('scale','单位方差缩放',true),num('minVariance','最小方差',0,0,1e12,'ANALYSIS'),int('seed','随机种子',42,0,2147483647));
 if(['bar','line','scatter','box','violin'].includes(type))add(choice('x','横轴数据列',columns.includes('x')?'x':columns[0],columns,'ANALYSIS'),choice('y','数值列',columns.includes('y')?'y':numeric[0],numeric,'ANALYSIS'),choice('group','分组列',columns.includes('group')?'group':columns[0],columns,'ANALYSIS'),choice('transform','数值变换','none',['none','log1p'],'ANALYSIS'),choice('sort','排序','input',['input','ascending','descending']),num('jitter','抖动幅度',0,0,0.5,'VIEW'),choice('facet','分面列','none',['none',...columns]),int('seed','随机种子',42,0,2147483647));
 if(type==='bar')add(choice('summary','聚合方法','mean',['mean','median'],'ANALYSIS'),choice('error','误差条定义','se',['none','sd','se','ci95'],'ANALYSIS'));
 if(['box','violin'].includes(type))add(bool('paired','按输入顺序配对检验',false),choice('test','两组检验','welch',['welch','wilcoxon'],'ANALYSIS'));
 if(type==='correlation')add(multi('columns','相关分析列',numeric,numeric),choice('method','相关方法','pearson',['pearson','spearman'],'ANALYSIS'));
 if(type==='volcano'&&!data.differential)add(choice('groupA','对照组',groups[0],groups,'ANALYSIS'),choice('groupB','实验组',groups[1]??groups[0],groups,'ANALYSIS'),num('minMean','最小平均表达',0,0,1e12,'ANALYSIS'),bool('paired','配对 t 检验',false),choice('adjust','校正方法','BH',['BH','bonferroni','none'],'ANALYSIS'),num('highlightP','显著性展示阈值',0.05,0,1,'VIEW'),num('highlightFC','倍数展示阈值',1,0,100,'VIEW'),choice('pField','显著性列','padj',['p','padj']),int('topN','标注数量',5,0,100,'VIEW'));
 if(type==='heatmap')add(multi('features','展示特征',features,features),choice('standardize','标准化','row',['none','row','column'],'ANALYSIS'),bool('clusterRows','行聚类',true),bool('clusterColumns','列聚类',true),choice('distance','距离','euclidean',['euclidean','correlation'],'ANALYSIS'),choice('linkage','连接方法','average',['average','complete','single'],'ANALYSIS'),bool('annotation','分组注释',true,'VIEW'));
 if(['pca','umap','tsne','cluster'].includes(type)&&!fixedEmbedding){matrix();add(int('components','PCA 主成分数',Math.min(3,data.matrix?.[0]?.length??3,data.matrix?.length??3),2,Math.max(2,Math.min(features.length||3,data.matrix?.length??3))));}
 if(type==='pca')add(int('pcX','横轴 PC',1,1,Math.max(2,features.length),'VIEW'),int('pcY','纵轴 PC',2,1,Math.max(2,features.length),'VIEW'),bool('ellipse','分组协方差椭圆',false,'VIEW'),num('ellipseLevel','椭圆置信水平',0.95,0.5,0.999,'VIEW'));
 if(['enrichment_dot','enrichment_bar','gsea'].includes(type))add(choice('species','物种',data.species??'fixture',[data.species??'fixture'],'ANALYSIS'),choice('identifierType','标识系统',data.identifierType??'symbol',[data.identifierType??'symbol'],'ANALYSIS'),choice('geneSetVersion','基因集版本',data.geneSetVersion??'fixed',[data.geneSetVersion??'fixed'],'ANALYSIS'),int('minSize','最小集合大小',1,1,10000),int('maxSize','最大集合大小',1000,1,100000),choice('adjust','多重检验校正','BH',['BH','bonferroni','none'],'ANALYSIS'),int('topN','显示集合数',10,1,100,'VIEW'));
 if(['enrichment_dot','enrichment_bar'].includes(type))add(multi('genes','输入基因',data.genes??[],data.background??features),multi('background','背景集合',data.background??features,data.background??features));
 if(type==='gsea')add(choice('direction','排序方向','descending',['descending','ascending'],'ANALYSIS'),num('weight','加权指数',1,0,2,'ANALYSIS'),int('permutations','基因标签置换次数',100,10,10000),int('seed','随机种子',42,0,2147483647),choice('geneSet','曲线基因集',Object.keys(data.geneSets??{})[0]??'',Object.keys(data.geneSets??{})),choice('duplicates','重复标识处理','error',['error','maxabs'],'ANALYSIS'));
 if(['umap','cluster'].includes(type)&&!fixedEmbedding)add(int('neighbors','近邻数',Math.min(10,Math.max(2,(data.matrix?.length??11)-1)),2,200),num('minDist','UMAP 最小距离',0.1,0.001,0.99,'ANALYSIS'));
 if(type==='cluster')add(num('resolution','Louvain 分辨率',1,0.1,5,'ANALYSIS'));
 if(type==='tsne'&&!fixedEmbedding)add(num('perplexity','t-SNE 困惑度',Math.min(5,Math.max(1,(data.matrix?.length??16)/4)),1,100,'ANALYSIS'),int('iterations','迭代次数',500,250,10000));
 if(type==='cell_proportion')add(choice('group','样本组列','group',columns,'ANALYSIS'),choice('category','细胞类别列',columns.includes('cell')?'cell':columns[0],columns,'ANALYSIS'),bool('normalize','比例或计数',true));
 if(type==='gene_expression')add(choice('gene','基因',features[0]??'',features,'ANALYSIS'),choice('transform','表达变换','log1p',['none','log1p'],'ANALYSIS'),choice('display','图形形式','violin',['violin','dot','feature']));
 if(['km','forest'].includes(type))add(choice('time','生存时间列','time',numeric,'ANALYSIS'),choice('event','事件列','event',numeric,'ANALYSIS'),int('eventValue','事件编码',1,0,100),num('confidence','置信水平',0.95,0.5,0.999,'ANALYSIS'),{...choice('timeUnit','输入时间单位标签（不换算）','day',['day','month','year'],'VIEW'),explanation:'仅更改输入单位标签，不换算数值；数据必须已使用该单位。'});
 if(type==='km')add(choice('group','分层列','group',columns,'ANALYSIS'));
 if(type==='forest')add(multi('covariates','Cox 数值协变量',columns.includes('age')?['age']:[numeric.filter(x=>!['time','event'].includes(x))[0]].filter(Boolean),numeric.filter(x=>!['time','event'].includes(x))),choice('ties','并列事件处理','breslow',['breslow'],'ANALYSIS'));
 if(type==='roc')add(choice('label','真实类别列','label',columns,'ANALYSIS'),choice('score','预测分数列','score',numeric,'ANALYSIS'),int('positive','正类编码',1,0,100),choice('scoreDirection','分数方向','higher',['higher','lower'],'ANALYSIS'),choice('validation','验证范围',data.validation??'provided_cohort',[data.validation??'provided_cohort'],'ANALYSIS'));
 if(type==='volcano'&&data.differential)add(num('highlightP','显著性展示阈值',0.05,0,1,'VIEW'),num('highlightFC','倍数展示阈值',1,0,100,'VIEW'),choice('pField','已提供显著性列','padj',['p','padj']),int('topN','标注数量',5,0,100,'VIEW'));
 const applicable={color:['bar','scatter','box','violin','volcano','enrichment_bar','gsea','gene_expression','forest','roc'],palette:['line','scatter','correlation','heatmap','pca','enrichment_dot','umap','tsne','cell_proportion','gene_expression','cluster','km'],pointSize:['scatter','box','violin','volcano','pca','enrichment_dot','umap','tsne','gene_expression','cluster','forest'],lineWidth:['line','volcano','pca','gsea','km','forest','roc'],alpha:['bar','line','scatter','box','violin','volcano','pca','enrichment_dot','enrichment_bar','umap','tsne','cell_proportion','gene_expression','cluster','km'],legend:['line','scatter','volcano','pca','enrichment_dot','umap','tsne','cell_proportion','gene_expression','cluster','km','roc'],logX:['line','scatter','volcano','pca','enrichment_dot','enrichment_bar','gsea','umap','tsne','gene_expression','cluster','km','roc'],logY:['bar','line','scatter','box','violin','volcano','pca','enrichment_dot','enrichment_bar','gsea','umap','tsne','gene_expression','cluster','km','roc']};
 const omitted=common.filter(p=>applicable[p.key]&&!applicable[p.key].includes(type)).map(p=>p.key+': not applicable to this geometry');
 let declared=[...common.filter(p=>!applicable[p.key]||applicable[p.key].includes(type)),...params];
 if(['box','violin'].includes(type))declared=declared.filter(p=>!['sort','x'].includes(p.key));
 if(type==='pca')declared=declared.filter(p=>p.key!=='seed');
 if(type==='gsea')declared=declared.filter(p=>p.key!=='topN');
 if(['gene_expression','roc'].includes(type))declared=declared.filter(p=>p.key!=='legend');
 const conditional={...(type==='pca'?{ellipseLevel:'仅 ellipse=true 时生效',lineWidth:'仅 ellipse=true 时影响椭圆边线'}:{}),...(type==='gene_expression'?{palette:'仅 display=feature 时生效',color:'仅 display=violin 或 dot 时生效',pointSize:'仅 display=dot 或 feature 时生效',legend:'此图形的图例由原生 renderer 固定' }:{}),...(['box','violin'].includes(type)?{pointSize:'仅 jitter>0 的观测点生效',seed:'仅 jitter>0 的抖动采样生效',paired:'恰好两组且同长度时按输入顺序配对检验',test:'恰好两组时计算；多组只展示固定组汇总'}:{}),...(type==='bar'?{jitter:'bar 不使用抖动',seed:'bar 不使用随机种子'}:{})};
 if(type==='bar')declared=declared.filter(p=>!['jitter','seed'].includes(p.key));
 declared=declared.map(p=>({...p,explanation:conditional[p.key]?p.explanation+' '+conditional[p.key]:p.explanation,applicability:conditional[p.key]??'适用于此 adapter',editable:!(p.enum?.length===1),fixedReason:p.enum?.length===1?(p.key==='ties'?'固定算法合同：此 adapter 只支持 Breslow，不支持 Efron/exact':'固定输入的元信息；切换需要登记新输入版本'):null,advanced:['fontFamily','lineWidth','alpha','logX','logY','seed','permutations','duplicates','minVariance','dpi','exportBackground','ellipseLevel'].includes(p.key)}));
 return {schemaVersion:'parameter/1',adapterVersion:'1',type,parameters:declared,unsupported:[...omitted,'arbitrary function ellipsis','manual statistical value overrides','undeclared code execution'],analysisFallback:'FULL_RECIPE_RECOMPUTATION'};
}
export function defaults(schema){return Object.fromEntries(schema.parameters.map(p=>[p.key,p.default]));}
export function validateParameters(schema,values,data){
 if(!values||typeof values!=='object'||Array.isArray(values))fail('SCIENCE_PARAMETERS_REQUIRED');
 const props=Object.fromEntries(schema.parameters.map(p=>[p.key,{type:p.type,...Object.fromEntries(['enum','minimum','maximum','maxLength','pattern','items','minItems','maxItems','uniqueItems'].filter(k=>p[k]!==undefined).map(k=>[k,p[k]]))}]));
 validate({type:'object',properties:props,required:Object.keys(props),additionalProperties:false},values);
 if(values.width*values.height*values.dpi**2*4>31*1024*1024)fail('SCIENCE_EXPORT_PIXEL_BUDGET_EXCEEDS_32MB');
 for(const key of ['xLimits','yLimits'])if(values[key]&&values[key][0]>=values[key][1])fail('SCIENCE_AXIS_MIN_EXCEEDS_MAX');
 if(values.minSize>values.maxSize)fail('SCIENCE_MIN_SIZE_EXCEEDS_MAX_SIZE');
 if(values.components&&values.features&&values.components>values.features.length)fail('SCIENCE_COMPONENTS_EXCEED_SELECTED_FEATURES');
 if(values.pcX&&Math.max(values.pcX,values.pcY)>values.components)fail('SCIENCE_PC_AXIS_OUTSIDE_RESULT');
 if(values.perplexity>=data.matrix?.length)fail('SCIENCE_PERPLEXITY_EXCEEDS_SAMPLE_COUNT');
 if(values.neighbors>=data.matrix?.length)fail('SCIENCE_NEIGHBORS_EXCEEDS_SAMPLE_COUNT');
 if(values.genes?.some(g=>!values.background.includes(g)))fail('SCIENCE_GENE_OUTSIDE_BACKGROUND');
 if(values.groupA&&values.groupA===values.groupB)fail('SCIENCE_CONTRAST_GROUPS_IDENTICAL');
 if(values.features?.length===0||values.covariates?.length===0)fail('SCIENCE_FEATURE_SELECTION_EMPTY');
 return values;
}
export function parameterDiff(schema,old,next){return schema.parameters.filter(p=>JSON.stringify(old[p.key])!==JSON.stringify(next[p.key])).map(p=>({key:p.key,before:old[p.key],after:next[p.key],effect:p.effect,nodes:p.nodes}));}
