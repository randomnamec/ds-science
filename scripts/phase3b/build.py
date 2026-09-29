"""Validate release-owned source and resources without importing or executing scientific fixtures."""
import ast,json,pathlib,hashlib,subprocess
r=pathlib.Path(__file__).resolve().parents[2];p=r/'packages/dsh-lab-science';node=json.loads((r/'.phase3b/layout.json').read_text())['node'];count=0
for f in p.rglob('*.py'):ast.parse(f.read_text(),filename=str(f));count+=1
for f in (p/'src').glob('*.mjs'):subprocess.run([node,'--check',str(f)],check=True);count+=1
for f in p.rglob('*.json'):json.loads(f.read_text());count+=1
for item in json.loads((p/'examples/catalog.json').read_text()).values():assert hashlib.sha256((p/'examples'/item['file']).read_bytes()).hexdigest()==item['sha256']
assert (p/'schemas/science-execution-v2.schema.json').read_bytes()==(r/'schemas/science-execution-v2.schema.json').read_bytes()
assert ("export const VERSION = '"+json.loads((p/'package.json').read_text())['version']+"';") in (p/'src/contracts.mjs').read_text(), 'doctor/package version mismatch'
print('PASS source/resource validation:',count,'files; fixture catalog digests match')
