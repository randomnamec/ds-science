import { nullDevice } from './platform.mjs';
import { fileURLToPath } from 'node:url';
import { fail } from './store.mjs';

// Fixed metadata probes use the native read-only subprocess/sandbox. Scientific
// jobs use ComputeService; the workspace-write profile hides /tmp installations.
export async function processJSON(ctx, scope, executable, args, {signal, timeoutMs=30000, env={}}={}) {
  signal?.throwIfAborted();
  const resolved=await ctx.subprocess.resolveExecutable(executable);
  if(!resolved)fail('SCIENCE_EXECUTOR_MISSING:'+executable);
  const policy=ctx.sandboxPolicy.resolve({session:ctx.sessions.get(scope.session)});
  const argv=[resolved,...args];
  // Python metadata is write-free. R itself requires R_TempDir even for a
  // metadata probe, so retain the user's native standing policy for R.
  const fixedProbe=args[1]===resourcePath('workers/software_probe.py')&&args[0]==='-B';
  const confined=policy.mode==='danger-full-access'?{argv,enforcement:'none'}:await ctx.sandbox.confine(argv,fixedProbe?{...policy,mode:'read-only'}:policy);
  signal?.throwIfAborted();
  const handle=ctx.subprocess.spawn({argv:confined.argv,cwd:scope.root,env:{PYTHONNOUSERSITE:'1',PYTHONDONTWRITEBYTECODE:'1',PYTHONPATH:'',MPLBACKEND:'Agg',R_ENVIRON_USER:nullDevice,R_PROFILE_USER:nullDevice,OPENBLAS_NUM_THREADS:'1',OMP_NUM_THREADS:'1',...env},stdio:{stdin:'pipe',stdout:'pipe',stderr:{maxBytes:16000}},graceMs:1000});
  let stdout='',outputExceeded=false,timedOut=false;handle.stdout.setEncoding('utf8');handle.stdout.on('data',s=>{stdout+=s;if(Buffer.byteLength(stdout)>4*1024*1024){outputExceeded=true;handle.terminate();}});
  const stop=()=>handle.terminate();signal?.addEventListener('abort',stop,{once:true});
  if(signal?.aborted)stop();const timer=setTimeout(()=>{timedOut=true;stop();},timeoutMs);handle.stdin.end();
  try {const outcome=await handle.done;signal?.throwIfAborted();if(timedOut)fail('SCIENCE_PROCESS_TIMEOUT');if(outputExceeded)fail('SCIENCE_PROCESS_OUTPUT_LIMIT');if(outcome.exitCode!==0)fail('SCIENCE_PROCESS_EXIT_'+outcome.exitCode);return {...JSON.parse(stdout),executorPath:resolved,enforcement:confined.enforcement};}
  catch(error){fail('SCIENCE_PROCESS_FAILED:'+String(error.message).slice(0,1000)+':'+(handle.collected?.stderr?.readFrom(0)?.text??'').slice(-2000));}
  finally{clearTimeout(timer);signal?.removeEventListener('abort',stop);}
}
export const resourcePath=path=>fileURLToPath(new URL('../'+path,import.meta.url));
