"""Read-only executor identity, import/distribution mapping and PEP 440 ordering."""
import ast, hashlib, importlib.util, importlib.metadata as md, json, os, platform, re, shutil, subprocess, sys

def machine_architecture():
    if os.name != 'nt':
        return platform.machine()
    # platform.machine() can query WMI on Windows, timing out or returning an
    # empty fallback under concurrent probes. Read the native kernel value.
    import ctypes
    info = ctypes.create_string_buffer(64)
    get_info = ctypes.WinDLL('kernel32', use_last_error=True).GetNativeSystemInfo
    get_info.argtypes = [ctypes.c_void_p]
    get_info.restype = None
    get_info(ctypes.byref(info))
    architecture = ctypes.cast(info, ctypes.POINTER(ctypes.c_ushort)).contents.value
    return {0:'x86', 9:'AMD64', 12:'ARM64'}.get(architecture, 'WINDOWS_ARCH_'+str(architecture))

def identity(path):
    path=os.path.realpath(path)
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    digest=h.hexdigest()
    return {'path':path,'sha256':digest}

def main():
    request=json.loads(sys.argv[1]); mode=request.get('mode','probe')
    if mode=='cli':
        rows=[]
        for name in request['software']:
            if name not in ['nextflow','nf-core','java','samtools']:raise ValueError('Unregistered CLI')
            path=shutil.which(name);version=None;probe_error=None
            if path:
                r=subprocess.run([path,'-version' if name in ['java','nextflow'] else '--version'],capture_output=True,text=True,timeout=20,env={**os.environ,'NXF_OFFLINE':'true','NXF_DISABLE_CHECK_LATEST':'true'});m=re.search(r'(?<!\d)(\d+\.\d+(?:\.\d+)?)(?!\d)',r.stdout+'\n'+r.stderr) if r.returncode==0 else None;version=m[1] if m else None;probe_error=('CLI_PROBE_EXIT_'+str(r.returncode)+': '+r.stderr[-500:]) if r.returncode else None
            rows.append({'id':name,'name':name,'ecosystem':'cli','version':version,'probeError':probe_error,'identity':identity(path) if path else None})
        print(json.dumps({'packages':rows}));return
    if mode=='compare':
        from packaging.version import Version
        left,right=[Version(v.lstrip('v')) for v in request['versions']]
        print(json.dumps({'order':-1 if left<right else 1 if left>right else 0,'currentStable':not left.is_prerelease and not left.is_devrelease}));return
    if mode=='versions':
        from packaging.version import Version, InvalidVersion
        good=[]
        for text in request['versions']:
            try:
                v=Version(text.lstrip('v'))
                if not v.is_prerelease and not v.is_devrelease: good.append((v,text.lstrip('v')))
            except InvalidVersion: pass
        print(json.dumps({'versions':[t for _,t in sorted(good)],'ordering':'PEP440'}));return
    if mode=='python-compatibility':
        from packaging.specifiers import SpecifierSet, InvalidSpecifier
        compatible=[]
        for version, files in request['releases'].items():
            try:
                if any(not f.get('yanked') and SpecifierSet(f.get('requires_python') or '').contains(request['pythonVersion']) for f in files):compatible.append(version)
            except InvalidSpecifier:pass
        print(json.dumps({'compatibleVersions':compatible,'scope':'REQUIRES_PYTHON_METADATA_ONLY_NOT_BINARY_OR_EXECUTION_TESTED'}));return
    if mode=='imports':
        tree=ast.parse(request['code']); names=set()
        for node in ast.walk(tree):
            if isinstance(node,ast.Import): names.update(a.name.split('.')[0] for a in node.names)
            elif isinstance(node,ast.ImportFrom) and node.module:names.add(node.module.split('.')[0])
        cli=set()
        for node in ast.walk(tree):
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in ['run','Popen','check_call','check_output'] and node.args and isinstance(node.args[0],(ast.List,ast.Tuple)) and node.args[0].elts and isinstance(node.args[0].elts[0],ast.Constant) and isinstance(node.args[0].elts[0].value,str):cli.add('cli:'+os.path.basename(node.args[0].elts[0].value))
        print(json.dumps({'imports':sorted(names-set(sys.stdlib_module_names))+sorted(cli)}));return
    packages=md.packages_distributions(); rows=[]
    for name in request.get('packages',[]):
        distributions=packages.get(name,[name])
        for distname in distributions:
            try:
                d=md.distribution(distname)
                spec=importlib.util.find_spec(name) if name in packages else None
                origin=spec.origin if spec and spec.origin and os.path.isfile(spec.origin) else None
                rows.append({'importPath':origin,'importFileSHA256':identity(origin)['sha256'] if origin else None,'id':'pypi:'+d.metadata['Name'].lower(),'name':d.metadata['Name'],'importName':name,'version':d.version,'location':str(d.locate_file('')),'ecosystem':'pypi'})
            except md.PackageNotFoundError:rows.append({'id':'pypi:'+name.lower(),'name':name,'importName':name,'version':None,'ecosystem':'pypi'})
    print(json.dumps({'identity':identity(sys.executable),'version':platform.python_version(),'architecture':machine_architecture(),'prefix':sys.prefix,'packages':rows,'libraryPaths':sys.path}))

if __name__=='__main__':main()
