// Stage maps group observed process names. They are not release-specific DAGs.
const station=(id,label,en,match,x,y=0)=>({id,label,en,match:new RegExp(match,'i'),x,y});
const line=(id,label,color,stops)=>({id,label,color,stops:stops.split(' ')});
const common=()=>[
  station('input','输入与参考','Inputs & reference','CAT_FASTQ|FQ_SUBSAMPLE|PREPARE_GENOME|GTF|GFF|MAKE_TRANSCRIPTS|CUSTOM_GETCHROMSIZES|UNTAR|GENOMEGENERATE|^(?:BWA|BOWTIE2|SALMON|HISAT2|STAR)_INDEX',0),
  station('qc','测序质控','Read QC','FASTQC',1),
  station('trim','剪切与过滤','Trim & filter','TRIMGALORE|TRIM_GALORE|FASTP|CUTADAPT|UMITOOLS_EXTRACT|SORTMERNA|BBSPLIT|FASTQ',2),
];
const report=(x=8,y=0)=>station('report','汇总报告','MultiQC report','MULTIQC|CUSTOM_DUMPSOFTWAREVERSIONS',x,y);
const maps={
  rnaseq:{nodes:[...common(),
    station('star','基因组比对 · STAR','STAR alignment','STAR_(ALIGN|GENOMEGENERATE)|STAR_ALIGN',3,0),
    station('salmon','Salmon 定量','Salmon quantification','SALMON_QUANT|SALMON_TXIMPORT|TXIMPORT',4,0),
    station('rsem','RSEM 定量','RSEM quantification','RSEM',4,1),
    station('hisat','HISAT2 比对','HISAT2 alignment','HISAT2_ALIGN',3,2),
    station('pseudo','Salmon / Kallisto','Pseudo-alignment','SALMON_(PSEUDO|ALIGN)|KALLISTO',3,3),
    station('post','排序与去重复','BAM post-processing','SAMTOOLS_(SORT|INDEX|STATS)|MARKDUPLICATES|UMITOOLS_DEDUP|BAM_SORT|PICARD',5,0),
    station('tracks','覆盖度与转录本','Coverage & transcripts','BEDTOOLS|BIGWIG|STRINGTIE',6,0),
    station('finalqc','比对后质控','Alignment QC','RSEQC|QUALIMAP|DUPRADAR|PRESEQ|DESEQ2|FEATURECOUNTS',7,0),report()],
    lines:[line('star-salmon','STAR → Salmon','#2d9b73','input qc trim star salmon post tracks finalqc report'),
      line('star-rsem','STAR → RSEM','#397bce','trim star rsem post'),line('hisat','HISAT2','#e69636','trim hisat post'),
      line('pseudo','Salmon / Kallisto','#b765b7','trim pseudo report')]},
  scrnaseq:{nodes:[...common(),station('barcode','条形码与 UMI','Barcodes & UMIs','BCL|BARCODE|UMI|WHITELIST',3,0),
    station('star','STARsolo','STARsolo','STARSOLO',4,0),station('cellranger','Cell Ranger','Cell Ranger','CELLRANGER',4,1),
    station('alevin','Alevin / Kallisto','Alevin / Kallisto','ALEVIN|SALMON|KALLISTO|BUSTOOLS',4,2),
    station('matrix','细胞与表达矩阵','Cells & count matrix','EMPTYDROPS|CELLBENDER|MATRIX|MTX|ANNDATA|H5AD|SCE|SEURAT|SCANPY',6,0),report(7)],
    lines:[line('star','STARsolo','#397bce','input qc trim barcode star matrix report'),line('cellranger','Cell Ranger','#2d9b73','barcode cellranger matrix'),line('alevin','Alevin / Kallisto','#b765b7','barcode alevin matrix')]},
  atacseq:{nodes:[...common(),station('align','Bowtie2 / BWA','Genome alignment','BOWTIE2|BWA',3),
    station('filter','过滤与去重复','Filter & deduplicate','SAMTOOLS|PICARD|BAM|BEDTOOLS|SIEVE',4),
    station('peaks','MACS 峰识别','MACS peak calling','MACS|PEAK',5),station('consensus','一致峰与计数','Consensus & counts','CONSENSUS|FEATURECOUNTS|MERGE|MULTIINTER',6),
    station('tracks','信号轨迹','Signal tracks','BIGWIG|DEEPTOOLS|BAMCOVERAGE|COMPUTEMATRIX',5,1),
    station('qcpost','可及性与重复质控','Accessibility QC','ATAC|TSS|PLOT|PRESEQ|QUALIMAP|PHANTOMPEAK|DESEQ',7),report()],
    lines:[line('peaks','比对 → 峰与计数','#2d9b73','input qc trim align filter peaks consensus qcpost report'),line('signal','覆盖度与信号','#397bce','filter tracks qcpost')]},
  chipseq:{nodes:[...common(),station('align','BWA / Bowtie2','Genome alignment','BWA|BOWTIE2',3),
    station('filter','排序与去重复','BAM processing','SAMTOOLS|PICARD|BAM|BEDTOOLS',4),
    station('peaks','MACS 峰识别','Peak calling','MACS|PEAK',5),station('consensus','一致峰与注释','Consensus & annotation','CONSENSUS|HOMER|ANNOTAT|FEATURECOUNTS|MERGE|MULTIINTER',6),
    station('tracks','信号与富集','Signal & enrichment','BIGWIG|DEEPTOOLS|BAMCOVERAGE|COMPUTEMATRIX|PLOTPROFILE',5,1),
    station('qcpost','富集与重复质控','Enrichment QC','PHANTOMPEAK|PRESEQ|QUALIMAP|DESEQ|PLOT',7),report()],
    lines:[line('peaks','比对 → 峰与注释','#b765b7','input qc trim align filter peaks consensus qcpost report'),line('signal','覆盖度与信号','#e69636','filter tracks qcpost')]},
  sarek:{nodes:[...common(),station('align','BWA / DragMap','Genome alignment','BWA|DRAGMAP|BWAMEM',3),
    station('recal','去重复与校准','Deduplication & BQSR','MARKDUPLICATES|BQSR|BASERECAL|APPLYBQSR|SAMTOOLS|BAM|PICARD',4),
    station('germline','胚系变异','Germline variants','HAPLOTYPECALLER|FREEBAYES|DEEPVARIANT|JOINTGERMLINE|GLNEXUS|GENOTYPEGVCF',5),
    station('somatic','体细胞变异','Somatic variants','MUTECT|STRELKA|LANCET|SOMATIC|MSISENSOR',5,1),
    station('structural','结构变异与拷贝数','SV & copy number','MANTA|TIDDIT|CNV|ASCAT|CONTROLFREEC|DELLY',5,2),
    station('annotate','过滤与注释','Filter & annotation','VEP|SNPEFF|BCFTOOLS|VCF|VARIANT|FILTERMUTECT|MERGE|CONCAT',7),report()],
    lines:[line('germline','胚系变异','#2d9b73','input qc trim align recal germline annotate report'),line('somatic','体细胞变异','#e69636','recal somatic annotate'),line('sv','结构变异 / CNV','#397bce','recal structural annotate')]},
};

export const completedTask=status=>['COMPLETED','CACHED'].includes(status);
export function taskState(tasks,runState){
  if(!tasks.length)return 'pending';
  if(tasks.some(t=>['FAILED','ABORTED'].includes(t.status)))return 'failed';
  if(tasks.some(t=>['RUNNING','SUBMITTED'].includes(t.status)))return ['RUNNING','VALIDATING'].includes(runState)?'running':'unknown';
  return tasks.every(t=>completedTask(t.status))?'completed':'unknown';
}
export function buildMetro(run){
  const name=String(run.pipeline??'').replace('nf-core/','');
  const definition=maps[name];
  const groups=new Map();
  for(const task of run.tasks??[]){
    const process=task.name.replace(/\s+\([^)]*\)\s*$/,'').split(':').at(-1);
    const pseudo=name==='rnaseq'&&(run.parameters?.skip_alignment===true||run.parameters?.pseudo_aligner==='salmon')&&/SALMON_QUANT/.test(process);
    const key=pseudo?'pseudo':definition?.nodes.find(n=>n.match.test(process))?.id??'other:'+process;
    if(!groups.has(key))groups.set(key,[]);groups.get(key).push(task);
  }
  const nodes=definition?definition.nodes.map(n=>({...n})):[];
  const unknown=[...groups.keys()].filter(k=>k.startsWith('other:'));
  const overflow=unknown.slice(0,32);
  for(let index=0;index<overflow.length;index++){
    const key=overflow[index],label=key.slice(6);
    nodes.push({id:key,label,en:label,x:definition?index%8: index%8,y:(definition?4:0)+Math.floor(index/8)});
  }
  const lines=definition?definition.lines.map(l=>({...l})):[];
  if(overflow.length)lines.push({id:'observed',label:definition?'其他已观测步骤':'已观测步骤（顺序不代表依赖）',color:'#6c8e98',stops:overflow});
  for(const node of nodes){
    const tasks=groups.get(node.id)??[];
    node.state=taskState(tasks,run.state);node.total=tasks.length;
    node.completed=tasks.filter(t=>completedTask(t.status)).length;
    node.running=tasks.filter(t=>['RUNNING','SUBMITTED'].includes(t.status)).length;
    node.failed=tasks.filter(t=>['FAILED','ABORTED'].includes(t.status)).length;
    node.tasks=tasks.slice(-8);
    delete node.match;
  }
  let selectedRoutes=null;
  if(name==='rnaseq'){
    const aligner=String(run.parameters?.aligner??'').toLowerCase(),observed=id=>nodes.find(n=>n.id===id)?.total>0;
    selectedRoutes=[];
    if(run.parameters?.skip_alignment!==true){
      if(aligner.includes('hisat'))selectedRoutes.push('hisat');
      else if(aligner.includes('rsem'))selectedRoutes.push('star-rsem');
      else if(aligner.includes('salmon'))selectedRoutes.push('star-salmon');
      else{
        if(observed('hisat'))selectedRoutes.push('hisat');
        if(observed('rsem'))selectedRoutes.push('star-rsem');
        if(observed('salmon'))selectedRoutes.push('star-salmon');
      }
    }
    if(observed('pseudo'))selectedRoutes.push('pseudo');
    if(!selectedRoutes.length)selectedRoutes=null;
  }
  for(const l of lines){
    l.active=l.stops.some(id=>nodes.find(n=>n.id===id)?.state==='running');
    if(selectedRoutes&&l.id!=='observed')l.active=selectedRoutes.includes(l.id)&&nodes.some(n=>n.state==='running'&&!n.id.startsWith('other:'));
  }
  const tasks=run.tasks??[],completed=tasks.filter(t=>completedTask(t.status)).length;
  return {...run,nodes,lines,knownMap:!!definition,completedTasks:completed,observedTasks:tasks.length,
    truncated:!!run.truncated||unknown.length>32,
    note:'阶段概览依据实际 process 名称聚合，非版本专属 DAG；已完成计数仅涵盖已观测任务，后续样本可再次进入同一阶段。'};
}
