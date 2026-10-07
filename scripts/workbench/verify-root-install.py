"""Read-only verification of the root wrapper and its exact embedded product set."""
import argparse,hashlib,json,stat
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--installed-root',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
manifest=json.loads(args.manifest.read_text());root=args.installed_root.resolve();issues=[]
for entry in manifest['files']:
    path=root/entry['path']
    if not path.is_file() or path.is_symlink():issues.append({'path':entry['path'],'issue':'MISSING_OR_SYMLINK'});continue
    if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:issues.append({'path':entry['path'],'issue':'BYTES_CHANGED'})
    if bool(path.stat().st_mode&0o111)!=bool(entry['mode']&0o111):issues.append({'path':entry['path'],'issue':'EXECUTABLE_MODE_CHANGED'})
product=root/'packages/dsh-science-workbench';expected={entry['path'] for entry in manifest['files'] if entry['path'].startswith('packages/dsh-science-workbench/')}
for path in product.rglob('*'):
    if path.is_file() and str(path.relative_to(root)) not in expected:issues.append({'path':str(path.relative_to(root)),'issue':'EXTRA_PRODUCT_FILE'})
identity=json.loads((root/'package.json').read_text());nested=json.loads((product/'package.json').read_text())
if identity['version']!=manifest['version'] or identity['peerDependencies']!=nested['peerDependencies']:issues.append({'issue':'ROOT_PRODUCT_IDENTITY_OR_PEER_MISMATCH'})
report={'status':'FAIL' if issues else 'PASS','archiveSHA256':manifest['sha256'],'verifiedFileCount':len(manifest['files']),'embeddedProductCount':len(expected),'installedRoot':str(root),'issues':issues,'scope':'EXACT_OWN_ROOT_AND_PRODUCT_BYTES_AND_EXECUTABLE_MODES; native host tested separately; transitive dependency closure not certified'}
args.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report));raise SystemExit(1 if issues else 0)
