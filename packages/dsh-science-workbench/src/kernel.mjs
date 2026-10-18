import { nullDevice } from './platform.mjs';
import { fileURLToPath } from 'node:url';
import { readFileSync } from 'node:fs';
import { hash } from './store.mjs';
import { randomUUID } from 'node:crypto';
import { fail } from './store.mjs';

export class Kernels {
  constructor(ctx, config) { this.ctx = ctx; this.config = config; this.live = new Map();this.selected=new Map(); }
  select(scope,language,execution){this.selected.set(`${scope.session}:${language}`,execution);}
  key(scope, language) { return `${scope.session}:${language}:${this.selected.get(`${scope.session}:${language}`)?.fingerprint??'default'}`; }
  policy(scope) { return this.ctx.sandboxPolicy.resolve({ session: this.ctx.sessions.get(scope.session) }); }
  async get(scope, language) {
    if (!['python', 'r'].includes(language)) fail('SCIENCE_LANGUAGE_INVALID');
    const key = this.key(scope, language); const policy = this.policy(scope); const policyKey = JSON.stringify(policy);
    let existing = this.live.get(key);
    if (existing && existing.policyKey !== policyKey) { await this.reset(scope, language); existing = null; }
    const execution=this.selected.get(`${scope.session}:${language}`);
    if (existing) {const path=await this.ctx.subprocess.resolveExecutable(execution?.executable??this.config[language==='python'?'python':'r']);if(!path||hash(readFileSync(path))!==existing.executorHash)fail('SCIENCE_EXISTING_KERNEL_EXECUTOR_CHANGED_NEW_CONTEXT_REQUIRED');return existing;}
    const executable = await this.ctx.subprocess.resolveExecutable(execution?.executable??this.config[language === 'python' ? 'python' : 'r']);
    if (!executable) fail(`SCIENCE_${language.toUpperCase()}_UNAVAILABLE`);
    const script = fileURLToPath(new URL(language === 'python' ? '../workers/python.py' : '../workers/r.R', import.meta.url));
    const argv = [executable, ...(language === 'python' ? ['-u', '-B'] : ['--vanilla']), script];
    const confined = policy.mode === 'danger-full-access' ? { argv, enforcement: 'none' } : await this.ctx.sandbox.confine(argv, policy);
    const handle = this.ctx.subprocess.spawn({ argv: confined.argv, cwd: scope.root,
      stdio: { stdin: 'pipe', stdout: 'pipe', stderr: { maxBytes: 16000 }, ...(language==='python'?{control:'pipe'}:{}) }, graceMs: 1000,
      env: { PYTHONNOUSERSITE: '1', PYTHONDONTWRITEBYTECODE: '1', MPLBACKEND: 'Agg', R_ENVIRON_USER: nullDevice, R_PROFILE_USER: nullDevice,...execution?.env } });
    const kernel = { handle, executorPath:executable,executorHash:hash(readFileSync(executable)), policyKey, pending: null, history: [], enforcement: confined.enforcement, generation: randomUUID(), closed: false };
    this.live.set(key, kernel);
    let buffer='';handle.stdout.setEncoding('utf8');
    handle.stdout.on('data', chunk => {
      buffer+=chunk;
      if (Buffer.byteLength(buffer) > 512000) { buffer='';kernel.pending?.reject(new Error('SCIENCE_KERNEL_OUTPUT_LIMIT')); handle.terminate(); return; }
      while(buffer.includes('\n')) {
        const end=buffer.indexOf('\n');const line=buffer.slice(0,end);buffer=buffer.slice(end+1);
        try {
          const value = JSON.parse(line);
          if (!kernel.pending || value.id !== kernel.pending.id) throw new Error('SCIENCE_KERNEL_PROTOCOL_ERROR');
          kernel.pending.resolve(value);
        } catch (error) { kernel.pending?.reject(error); handle.terminate(); }
      }
    });
    handle.stdin.on('error',error=>kernel.pending?.reject(error));
    handle.done.then(() => {
      kernel.closed = true;
      kernel.pending?.reject(new Error('SCIENCE_KERNEL_EXITED: ' + (handle.collected?.stderr?.readFrom(0)?.text ?? '').slice(-2000)));
      if (this.live.get(key) === kernel) this.live.delete(key);
    }).catch(error => {kernel.closed=true;kernel.pending?.reject(error);if(this.live.get(key)===kernel)this.live.delete(key);});
    return kernel;
  }
  async execute(scope, language, code, signal, timeoutMs = 120000, inputs=[]) {
    fail('SCIENCE_LEGACY_KERNEL_EXECUTION_DISABLED_USE_MANAGED_COMPUTE_JOB');
    const kernel = await this.get(scope, language);
    if (kernel.pending) fail('SCIENCE_KERNEL_BUSY');
    if(kernel.history.length>=128||kernel.history.reduce((n,c)=>n+Buffer.byteLength(c.code),0)+Buffer.byteLength(code)>2*1024*1024)fail('SCIENCE_KERNEL_HISTORY_LIMIT_EXPORT_AND_RESET');
    signal?.throwIfAborted();
    const id = randomUUID(); let timer; let onAbort;
    const priorCells = [...kernel.history];
    const response = new Promise((resolve, reject) => { kernel.pending = { id, resolve, reject }; });
    const stop = () => { kernel.handle.terminate(); kernel.pending?.reject(new Error('SCIENCE_EXECUTION_CANCELLED_OR_TIMED_OUT')); };
    try {
      onAbort = stop; signal?.addEventListener('abort', onAbort, { once: true });
      timer = setTimeout(stop, timeoutMs);
      kernel.history.push({ code, cellId: id, inputs });
      kernel.handle.stdin.write(JSON.stringify({ id, code }) + '\n');
      const result = await response;
      kernel.history.at(-1).ok=result.ok;
      kernel.namespace=result.namespace;
      return { ...result, priorCells, cellId: id, kernelGeneration: kernel.generation, enforcement: kernel.enforcement };
    } finally { clearTimeout(timer); signal?.removeEventListener('abort', onAbort); kernel.pending = null; }
  }
  inspect(scope, language) {
    if (!['python','r'].includes(language)) fail('SCIENCE_LANGUAGE_INVALID');
    const kernel=this.live.get(this.key(scope,language));
    return {language,status:kernel?(kernel.pending?'RUNNING':'IDLE'):'COLD',generation:kernel?.generation??null,
      cells:kernel?.history.length??0,namespace:kernel?.namespace??null,inspection:'LATEST_COMPLETED_CELL_SNAPSHOT_NO_CODE_EXECUTED'};
  }
  async reset(scope, language) {
    const key = this.key(scope, language); const kernel = this.live.get(key);
    if (!kernel) return { reset: true, wasRunning: false };
    kernel.handle.terminate(); await kernel.handle.done; this.live.delete(key);
    return { reset: true, wasRunning: true };
  }
  interrupt(scope, language) {
    if(language!=='python')fail('SCIENCE_R_SOFT_INTERRUPT_UNAVAILABLE_USE_NATIVE_JOB_CANCEL');
    const kernel=this.live.get(this.key(scope,language));
    if(!kernel?.pending)return{status:'IDLE',variablesRetained:Boolean(kernel)};
    if(!kernel.handle.control)fail('SCIENCE_SOFT_INTERRUPT_UNAVAILABLE');
    kernel.handle.control.write('interrupt\n');return{status:'INTERRUPT_REQUESTED',variablesRetained:'VERIFY_AFTER_CURRENT_CELL_SETTLES',note:'Long native-library calls may defer interruption; native job cancel terminates the kernel.'};
  }
  async close() { await Promise.allSettled([...this.live.values()].map(async k => { k.handle.terminate(); await k.handle.done; })); this.live.clear(); }
}
