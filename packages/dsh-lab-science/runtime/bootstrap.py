#!/usr/bin/env python3
"""Explicit project-local environment reconstruction; no installation on plugin load."""
import argparse,json,pathlib,platform,subprocess,shutil,os,hashlib
p=argparse.ArgumentParser();p.add_argument('--area',required=True);p.add_argument('--prefix',required=True);p.add_argument('--micromamba',required=True);p.add_argument('--allow-download',action='store_true');a=p.parse_args();area=pathlib.Path(a.area).resolve();prefix=pathlib.Path(a.prefix).resolve();binary=pathlib.Path(a.micromamba).resolve();package=pathlib.Path(__file__).resolve().parents[1]
if platform.system()!='Darwin' or platform.machine()!='arm64':raise SystemExit('This tested environment lock supports macOS arm64 only')
if not prefix.is_relative_to(area) or prefix==area:raise SystemExit('Prefix must be a dedicated child of the isolated area')
review=json.loads((package/'locks/micromamba-binary.json').read_text())
if hashlib.sha256(binary.read_bytes()).hexdigest()!=review['binary_sha256']:raise SystemExit('Reviewed micromamba binary integrity mismatch')
for d in ['bootstrap-home','tmp','mamba']: (area/d).mkdir(parents=True,exist_ok=True)
env={'PATH':str(binary.parent)+':/usr/bin:/bin','HOME':str(area/'bootstrap-home'),'TMPDIR':str(area/'tmp'),'MAMBA_ROOT_PREFIX':str(area/'mamba'),'LANG':'en_US.UTF-8','PYTHONNOUSERSITE':'1','R_ENVIRON_USER':'/dev/null','R_PROFILE_USER':'/dev/null','R_LIBS_USER':str(prefix/'lib/R/library')}
cmd=[str(binary),'--no-rc','create','-p',str(prefix),'--file',str(package/'locks/science-osx-arm64-explicit.txt'),'--always-copy','--yes']
if not a.allow_download:cmd+=['--offline']
subprocess.run(cmd,env=env,check=True,timeout=1800);shutil.copyfile(package/'locks/science-osx-arm64-lock.json',prefix/'science-lock.json');print('Locked environment reconstructed at',prefix)
