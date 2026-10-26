"""JSONL persistent analysis kernel. Host owns process confinement and cancellation."""
import sys, json, io, os, platform, traceback, contextlib, importlib.metadata, threading, _thread
from python_defaults import configure
configure()

protocol = sys.stdout
namespace = {"__name__": "__science__"}

def namespace_snapshot():
    items=[]
    values=sorted((k,v) for k,v in namespace.copy().items() if isinstance(k,str) and not k.startswith('_'))
    for name,value in values[:100]:
        kind=type(value)
        item={"name":name[:200],"type":kind.__name__[:120]}
        # Avoid calling user-defined repr, properties or array materialization.
        if kind in (str,int,float,bool,type(None)):
            item["preview"]="<large integer>" if kind is int and value.bit_length()>512 else str(value)[:160]
        if kind in (str,bytes,list,tuple,dict,set,frozenset): item["length"]=len(value)
        items.append(item)
    return {"items":items,"total":len(values),"truncated":len(values)>100,"captured":"AFTER_LAST_CELL"}

def controls():
    try:
        channel = os.fdopen(7, 'r')
        for command in channel:
            if command.strip() == 'interrupt': _thread.interrupt_main()
    except OSError: pass
try:
    if os.environ.pop('DSH_SUBPROCESS_CONTROL', '') == 'pipe':
        os.fstat(7)
        threading.Thread(target=controls,daemon=True).start()
except OSError: pass

class LimitedText(io.TextIOBase):
    def __init__(self, limit=65536): self.parts=[]; self.count=0; self.limit=limit; self.truncated=False
    def write(self, value):
        room=max(0,self.limit-self.count); self.parts.append(value[:room]); self.count+=len(value[:room]); self.truncated |= len(value)>room; return len(value)
    def value(self): return ''.join(self.parts)

loaded_distribution_versions={}
for line in sys.stdin:
    try:
        req=json.loads(line); out=LimitedText(); err=LimitedText(); ok=True; error=None; interrupted=False
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                for distribution,version in loaded_distribution_versions.items():
                    if importlib.metadata.version(distribution)!=version:raise RuntimeError("SCIENCE_LOADED_ENVIRONMENT_CHANGED_NEW_CONTEXT_REQUIRED:"+distribution)
                exec(compile(req["code"], "<science-cell>", "exec"), namespace, namespace)
            except BaseException as exc: ok=False; interrupted=isinstance(exc,KeyboardInterrupt); error=traceback.format_exc(limit=12)[-16000:]
        packages={}; import_paths={}; distribution_map=importlib.metadata.packages_distributions()
        for module in tuple(sys.modules):
            if '.' not in module:
                for distribution in distribution_map.get(module,[]):
                    try: packages[distribution]=importlib.metadata.version(distribution);loaded_distribution_versions.setdefault(distribution,packages[distribution])
                    except importlib.metadata.PackageNotFoundError: pass
                path=getattr(sys.modules[module],"__file__",None)
                if path: import_paths[module]=path
        response={"id":req["id"],"ok":ok,"interrupted":interrupted,"stdout":out.value(),"stderr":err.value(),"truncated":out.truncated or err.truncated,"error":error,"namespace":namespace_snapshot(),
                  "environment":{"language":"python","version":platform.python_version(),"executable":sys.executable,"platform":platform.platform(),"packages":packages,"importPaths":import_paths,"distributionMapping":{k:distribution_map.get(k,[]) for k in import_paths},"cwd":os.getcwd()}}
        protocol.write(json.dumps(response,ensure_ascii=True)+"\n"); protocol.flush()
    except BaseException:
        protocol.write(json.dumps({"id":None,"ok":False,"error":"KERNEL_PROTOCOL_ERROR"})+"\n");protocol.flush()
