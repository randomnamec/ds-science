hidden_scale=1
scale=hidden_scale
# Reviewed synthetic example: calculation derives every value from the registered CSV.
import csv,json,random,statistics
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
with open('parameters.json') as f: parameters=json.load(f)
random.seed(parameters.get('seed',7))
with open('data.csv',newline='') as f: rows=list(csv.DictReader(f))
scale=float(parameters.get('scale',1))
groups={g:[float(r['value'])*scale for r in rows if r['group']==g] for g in sorted({r['group'] for r in rows})}
with open('summary.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['group','n','mean','unit']);w.writerows((g,len(v),statistics.mean(v),'synthetic_units') for g,v in groups.items())
with open('plotdata.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['sample_id','group','value','unit']);w.writerows((r['sample_id'],r['group'],float(r['value'])*scale,'synthetic_units') for r in rows)
fig,ax=plt.subplots(figsize=(6.4,4.8),dpi=100)
for i,(g,v) in enumerate(groups.items()): ax.scatter([i]*len(v),v,label=g);ax.plot([i-.15,i+.15],[statistics.mean(v)]*2,color='black')
ax.set_xticks(range(len(groups)),groups.keys());ax.set_ylabel('Synthetic units');ax.set_title('SYNTHETIC · Group values and mean');fig.tight_layout();fig.savefig('plot.png');plt.close(fig)
print('SYNTHETIC computation completed from registered bytes')

