export function plotData(){
 const features=Array.from({length:8},(_,i)=>'g'+(i+1)),samples=Array.from({length:24},(_,i)=>'sample'+i),groups=samples.map((_,i)=>i<12?'A':'B');
 const matrix=samples.map((_,i)=>features.map((_,j)=>2+Math.sin((i+1)*(j+1)*.37)*.8+i*.08+(i>=12&&j<3?2:0)));
 const rows=samples.map((id,i)=>({id,x:i%6,y:matrix[i][0],z:matrix[i][1],group:groups[i],cell:['T','B','Mono'][i%3],time:i+1,event:i%4===1?0:1,age:20+(i*7)%23,label:i%2,score:((i*13)%29)/29,facet:['batch1','batch2'][i%2]}));
 return {features,samples,groups,matrix,rows,genes:['g1','g2','g4'],background:features,geneSets:{A:['g1','g2','g3'],B:['g4','g5','g6'],C:['g1','g7','g8']},geneSetVersion:'fixture-v1',species:'fixture',identifierType:'symbol',ranked:features.map((gene,i)=>({gene,score:8-i})),embedding:matrix.map((r,i)=>[r[0],r[1]]),validation:'provided_cohort'};
}
