"""Read official public documentation only; no API inference/account endpoint."""
import json,pathlib,urllib.request,hashlib,datetime
from record import ROOT
urls=['https://api-docs.deepseek.com/guides/anthropic_api/','https://api-docs.deepseek.com/quick_start/pricing/']
records=[];opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
for url in urls:
 try:
  with opener.open(urllib.request.Request(url,headers={'User-Agent':'dsh-lab-science-document-audit'}),timeout=25) as response:content=response.read(1000001)
  assert len(content)<=1000000
  path=ROOT/'audit/phase3/references'/('deepseek-'+url.rstrip('/').split('/')[-1]+'.html');path.write_bytes(content);records.append({'url':url,'status':'READ','path':str(path.relative_to(ROOT)),'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest(),'category':'OFFICIAL_DOCUMENTATION_NOT_RUNTIME_API'})
 except Exception as e:records.append({'url':url,'status':'UNAVAILABLE','error':str(e)})
(ROOT/'audit/phase3/references/deepseek-documents.json').write_text(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sources':records},indent=2)+'\n');print(json.dumps(records))
