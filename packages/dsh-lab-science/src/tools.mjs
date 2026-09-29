/** Scoped native tools: model input cannot change startup grants or select another session. */
import { lstat as localLstat } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { isAbsolute, join } from 'node:path';
import { HarnessError } from '@deepseek-ai/dsh-llm';
import { getDshRuntimeVersion } from '@deepseek-ai/dsh-app-boot';
import {modelReadiness} from './model-policy.mjs';
import { CONTRACTS, VERSION, SCHEMA_VERSION, argumentsValid, outputFor } from './contracts.mjs';

export const name = 'lab-science-tools';
export const inject = ['tools', 'scienceProjects', 'fs', 'sessions', 'scienceExecutor'];
const fail = code => { throw new HarnessError(code, code); };
const ok = (data, warnings = []) => ({ schema_version: SCHEMA_VERSION, status: 'ok', data, warnings });

/** Check every path component without following links, then check backend containment. */
async function inspect(fs, project, relative, signal) {
  if (isAbsolute(relative) || relative.includes('\\') || relative.includes('\0') || relative.split('/').some(p => !p || p === '.' || p === '..')) fail('SCIENCE_PATH_DENIED');
  const parts = relative.split('/');
  const observations = [];
  for (let i = 0; i <= parts.length; i++) {
    const path = join(project.root, ...parts.slice(0, i));
    const info = await fs.lstat(path, {}, signal);
    if (!info) fail('SCIENCE_NOT_FOUND');
    if (info.type === 'symlink') fail('SCIENCE_SYMLINK_DENIED');
    if (i < parts.length && info.type !== 'directory') fail('SCIENCE_NOT_REGULAR');
    if (i === parts.length && info.type !== 'file') fail('SCIENCE_NOT_REGULAR');
    observations.push(info.version);
  }
  const root = await fs.resolve(project.root, { signal });
  const target = await fs.resolve(relative, { cwd: project.root, signal });
  if (!fs.contains(root, target)) fail('SCIENCE_PATH_DENIED');
  const stat = await fs.stat(target, signal);
  if (!stat || stat.type !== 'file') fail('SCIENCE_NOT_REGULAR');
  return { target, stat, observations };
}

function sessionOf(exec) {
  if (!exec.agent?.id) fail('SCIENCE_SESSION_REQUIRED');
  return exec.agent.id;
}

/** Match the durable host session's workspace, never a model-provided cwd. */
async function checkWorkspace(ctx, session, project, signal) {
  const hostSession = ctx.sessions.get(session);
  const cwd = hostSession?.header?.cwd;
  if (typeof cwd !== 'string') fail('SCIENCE_WORKSPACE_REQUIRED');
  const actual = await ctx.fs.resolve(cwd, { signal });
  const allowed = await ctx.fs.resolve(project.root, { signal });
  if (actual.targetKey !== allowed.targetKey) fail('SCIENCE_WORKSPACE_MISMATCH');
}

/** Redact filesystem messages; retain stable machine-readable failure codes. */
function normalizedError(error, signal) {
  if (signal.aborted) return new HarnessError('SCIENCE_CANCELLED', 'SCIENCE_CANCELLED');
  if (typeof error?.code === 'string' && error.code.startsWith('SCIENCE_')) return error;
  const codes = { EACCES: 'SCIENCE_PERMISSION_DENIED', EPERM: 'SCIENCE_PERMISSION_DENIED', ENOENT: 'SCIENCE_NOT_FOUND', FS_NOT_FOUND: 'SCIENCE_NOT_FOUND', FS_TOO_LARGE: 'SCIENCE_TOO_LARGE', FS_NOT_REGULAR_FILE: 'SCIENCE_NOT_REGULAR', FS_ABORTED: 'SCIENCE_CANCELLED' };
  const code = codes[error?.code] ?? 'SCIENCE_IO_ERROR';
  return new HarnessError(code, code);
}

export function apply(ctx) {
  const state = ctx.scienceProjects;
  for (const [toolName, contract] of Object.entries(CONTRACTS)) {
    ctx.tools.register({
      name: toolName, description: contract.description, parameters: contract.parameters,
      output: outputFor(toolName), timeoutMs: state.config.timeoutMs,
      async execute(args, exec) {
        if (!argumentsValid(toolName, args)) fail('SCIENCE_INVALID_ARGUMENT');
        const timeout = AbortSignal.timeout(state.config.timeoutMs);
        const signal = AbortSignal.any([exec.signal, timeout]);
        try {
          signal.throwIfAborted();
          await state.ready;
          const session = sessionOf(exec);
          if (toolName === 'science_doctor') {
            const bound = await state.bound(session);
            let runtime;try{runtime=await ctx.scienceExecutor.call('doctor',{}, {},signal);}catch{runtime=undefined;}
            return ok({ plugin_version: VERSION, host_version: getDshRuntimeVersion(), checked_at: new Date().toISOString(),
              project_id: bound?.id ?? null, storage: await state.storageStatus(),
              filesystem: typeof ctx.fs.readBytes === 'function' ? 'SERVICE_PRESENT_NOT_CONTENT_PROBED' : 'UNSUPPORTED',
              policy: state.config.policy,
              capabilities: { model_live: ctx.get('scienceModel')?.enabled?'NATIVE_TRANSPORT_CONFIGURED; OFFICIAL_TEST_RESULT_REQUIRES_LEDGER':'NOT_RUN; PHASE3B_APPROVED_BUDGET=0.60; EXTERNAL_MODEL_DISABLED', python: runtime?.status==='READY'?'ENVIRONMENT_READY_KERNEL_NOT_PROBED':'UNAVAILABLE', r: runtime?.status==='READY'?'ENVIRONMENT_READY_KERNEL_NOT_PROBED':'UNAVAILABLE', connectors: runtime?.research_policy?.public_knowledge_access?'PUBLIC_KNOWLEDGE_ENABLED_NETWORK_NOT_PROBED':'PUBLIC_KNOWLEDGE_DISABLED_OR_UNAVAILABLE', reviewer: ctx.get('scienceModel')?.enabled?'NATIVE_REVIEWER_AVAILABLE; OFFICIAL_TEST_RESULT_REQUIRES_LEDGER':'ADAPTER_AVAILABLE; LLM_REVIEWER_LIVE=NOT_RUN', remote_compute: 'DISABLED' },
            }, ['Policy labels describe startup configuration; they are not a fresh network or OS isolation probe.', 'Compute-worker external-model restrictions and historical NOT_RUN labels do not describe the enclosing host model request. Its actual status is recorded in the separate persistent model ledger.', ...(bound?[`This session is already bound. Authorized project alias: ${bound.alias}; project ID: ${bound.id}. No guessed alias or rebinding is needed.`]:[]), JSON.stringify(modelReadiness(ctx.get('scienceModel'))), JSON.stringify(runtime?.research_policy??{status:'BROKER_UNAVAILABLE',external_model_access:'DISABLED',private_data_access:'DISABLED',credentials:'NOT_READ',sqlite_auxiliary_root_cause:'UNKNOWN',strong_hostile_code_isolation:'NOT_CLAIMED'}),JSON.stringify(runtime?.public_budget??{budget_status:'UNAVAILABLE'})]);
          }
          if (toolName === 'science_project_open') {
            const project = state.projects.get(args.project);
            if (!project) fail('SCIENCE_PROJECT_DENIED');
            await checkWorkspace(ctx, session, project, signal);
            signal.throwIfAborted();
            const bound = await state.bind(session, args.project);
            signal.throwIfAborted();
            return ok({ project_id: bound.id, project: bound.alias, revision: bound.revision, bound_to_session: true });
          }
          const project = await state.bound(session);
          if (!project) fail('SCIENCE_PROJECT_NOT_BOUND');
          if (project.id !== args.project_id) fail('SCIENCE_PROJECT_MISMATCH');
          await checkWorkspace(ctx, session, project, signal);
          const started = Date.now();
          const before = await inspect(ctx.fs, project, args.relative_path, signal);
          if((await localLstat(join(project.root,args.relative_path))).nlink!==1)fail('SCIENCE_HARDLINK_DENIED');
          if (before.stat.size === undefined) fail('SCIENCE_SIZE_UNKNOWN');
          if (before.stat.size > state.config.maxBytes) fail('SCIENCE_TOO_LARGE');
          const bytes = await ctx.fs.readBytes(before.target, signal, state.config.maxBytes);
          signal.throwIfAborted();
          const after = await inspect(ctx.fs, project, args.relative_path, signal);
          if (before.target.targetKey !== after.target.targetKey || before.stat.version !== after.stat.version
            || bytes.length !== before.stat.size || before.observations.some((v, i) => v !== after.observations[i])) fail('SCIENCE_FILE_CHANGED');
          const sha256 = createHash('sha256').update(bytes).digest('hex');
          signal.throwIfAborted();
          return ok({ project_id: project.id, relative_path: args.relative_path, bytes: bytes.length,
            algorithm: 'SHA-256', sha256, started_at: new Date(started).toISOString(), finished_at: new Date().toISOString(),
            duration_ms: Date.now() - started, stability: 'METADATA_CHECKED_NOT_SNAPSHOT',
          }, ['Byte fingerprint only; no scientific reproduction or immutable snapshot is claimed.', 'Concurrent hostile namespace writers require stronger descriptor-relative or worker isolation; synthetic development only.']);
        } catch (error) {
          if (timeout.aborted && !exec.signal.aborted) fail('SCIENCE_TIMEOUT');
          throw normalizedError(error, signal);
        }
      },
    });
  }
}
