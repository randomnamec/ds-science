"""Uninstall/reinstall the isolated native packages; immutable authority data stays intact."""
import hashlib,json,pathlib,sqlite3,sys
from record import ROOT as R,AREA as A,run
L=json.loads((R/'.phase3b/layout.json').read_text());D=R/json.loads((R/'.phase3b/repair.json').read_text())['evidence'];assert not (A/'model.sock').exists() and not (A/'broker.sock').exists()
def facts():
 db=sqlite3.connect('file:'+str(A/'dsh-home/science-execution/authority/facts.sqlite')+'?mode=ro',uri=True)
 try:return {t:{'count':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()} for t in ['facts','runs','research_records'] for rows in [db.execute('SELECT payload FROM '+t+' ORDER BY id').fetchall()]}
 finally:db.close()
before=facts();node=L['node'];cli=str(A/'host/cli/lib/bin.js');version=json.loads((R/'packages/dsh-lab-science/package.json').read_text())['version'];code=run('repair-native-uninstall',A/'unrelated',[node,cli,'plugin','--profile','science','remove','dsh-lab-science','phase3-test-driver']);assert code==0
assert not (A/'dsh-home/profiles/science/node_modules/dsh-lab-science').exists();assert not (A/'dsh-home/profiles/science/node_modules/phase3-test-driver').exists();assert facts()==before
(D/'native-uninstalled.json').write_text(json.dumps({'status':'PASS','product_version':version,'data_before':before,'data_after':facts(),'native_cli_removed':['dsh-lab-science','phase3-test-driver'],'mode':'ISOLATED_PROFILE_ONLY'},indent=2)+'\n')
driver=json.loads((A/'test-driver/package.json').read_text())['version'];code=run('repair-native-reinstall',A/'unrelated',[node,cli,'plugin','--profile','science','add',str(A/'releases'/f'dsh-lab-science-{version}.tgz'),str(A/'releases'/f'phase3-test-driver-{driver}.tgz')]);assert code==0;assert facts()==before
(D/'native-reinstalled.json').write_text(json.dumps({'status':'PASS','product_version':version,'driver_version':driver,'authority_unchanged':True,'working_directory':str(A/'unrelated')},indent=2)+'\n')
