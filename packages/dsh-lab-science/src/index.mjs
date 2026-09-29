/** Project metadata is private plugin storage; science file bytes only use the scoped DSH filesystem. */
import { Service } from '@deepseek-ai/cordis';
import { access, mkdir, open, lstat, realpath } from 'node:fs/promises';
import { constants } from 'node:fs';
import { createHash, randomUUID } from 'node:crypto';
import { isAbsolute, join, resolve } from 'node:path';
import { HarnessError } from '@deepseek-ai/dsh-llm';

export const name = 'lab-science-projects';
export const inject = [];
const keyOf = value => createHash('sha256').update(value).digest('hex');
const fail = code => { throw new HarnessError(code, code); };

/** Validate deployment configuration before creating any state. */
function configOf(value) {
  if (!value || !isAbsolute(value.stateRoot ?? '') || !Array.isArray(value.projects)) fail('SCIENCE_CONFIG_INVALID');
  const ids = new Set();
  for (const p of value.projects) {
    if (!p || !/^[a-zA-Z0-9_-]{1,64}$/.test(p.alias) || !isAbsolute(p.root ?? '') || ids.has(p.alias)) fail('SCIENCE_CONFIG_INVALID');
    ids.add(p.alias);
  }
  const maxBytes = value.maxBytes ?? 16 * 1024 * 1024;
  const timeoutMs = value.timeoutMs ?? 15000;
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 1 || maxBytes > 16 * 1024 * 1024 || !Number.isSafeInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 60000) fail('SCIENCE_CONFIG_INVALID');
  return { stateRoot: resolve(value.stateRoot), projects: value.projects, maxBytes, timeoutMs,
    policy: { mode: 'SYNTHETIC_DEVELOPMENT_ONLY', network: value.networkPolicy ?? 'UNKNOWN', isolation: value.isolation ?? 'UNKNOWN' } };
}

/** Persist stable IDs and session-scoped bindings without a process-global last-project fallback. */
export class ScienceProjects extends Service {
  constructor(ctx, config) {
    super(ctx, 'scienceProjects');
    this.config = configOf(config);
    this.bindings = new Map();
    this.projects = new Map();
    this.queue = Promise.resolve();
    this.ready = this.initialize();
  }

  async initialize() {
    await mkdir(this.config.stateRoot, { recursive: true, mode: 0o700 });
    const info = await lstat(this.config.stateRoot);
    if (!info.isDirectory() || info.isSymbolicLink() || await realpath(this.config.stateRoot) !== this.config.stateRoot) fail('SCIENCE_STORAGE_UNSAFE');
    for (const candidate of this.config.projects) {
      const info = await lstat(candidate.root);
      const canonical = await realpath(candidate.root);
      if (!info.isDirectory() || info.isSymbolicLink() || canonical !== resolve(candidate.root)) fail('SCIENCE_ROOT_UNSAFE');
      if ([...this.projects.values()].some(p => p.root === canonical)) fail('SCIENCE_DUPLICATE_ROOT');
      const file = join(this.config.stateRoot, `project-${keyOf(canonical)}.json`);
      const generated = { schema_version: '1.0', id: `science-${randomUUID()}`, root_key: keyOf(canonical), revision: 1 };
      const record = await this.readOrCreate(file, generated);
      if (record.schema_version !== '1.0' || record.root_key !== generated.root_key || !/^science-[a-f0-9-]{36}$/.test(record.id) || record.revision !== 1) fail('SCIENCE_STORAGE_INVALID');
      this.projects.set(candidate.alias, { alias: candidate.alias, root: canonical, id: record.id, revision: record.revision });
    }
  }

  async readRecord(file) {
    const fd = await open(file, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
    try {
      const s = await fd.stat();
      if (!s.isFile() || s.size > 4096 || s.nlink !== 1) fail('SCIENCE_STORAGE_UNSAFE');
      return JSON.parse(await fd.readFile('utf8'));
    } finally { await fd.close(); }
  }

  async readOrCreate(file, record) {
    let fd;
    try { fd = await open(file, constants.O_WRONLY | constants.O_CREAT | constants.O_EXCL | constants.O_NOFOLLOW, 0o600); }
    catch (error) { if (error.code !== 'EEXIST') throw error; return this.readRecord(file); }
    try { await fd.writeFile(JSON.stringify(record)); await fd.sync(); }
    finally { await fd.close(); }
    return record;
  }

  async storageStatus() {
    try { await access(this.config.stateRoot, constants.W_OK); return { status: 'ACCESS_CHECK_PASS', method: 'access(W_OK); no probe write; future writes not guaranteed' }; }
    catch { return { status: 'NOT_WRITABLE', method: 'access(W_OK); no probe write' }; }
  }

  async bound(session) {
    await this.ready;
    if (!session) fail('SCIENCE_SESSION_REQUIRED');
    if (this.bindings.has(session)) return this.bindings.get(session);
    let record;
    try { record = await this.readRecord(join(this.config.stateRoot, `session-${keyOf(session)}.json`)); }
    catch (error) { if (error.code === 'ENOENT') return undefined; fail('SCIENCE_STORAGE_INVALID'); }
    const project = this.projects.get(record.project);
    if (!project || record.id !== project.id || record.session_key !== keyOf(session)) fail('SCIENCE_BINDING_INVALID');
    this.bindings.set(session, project);
    return project;
  }

  async bind(session, alias) {
    const work = this.queue.then(async () => {
      await this.ready;
      const project = this.projects.get(alias);
      if (!project) fail('SCIENCE_PROJECT_DENIED');
      const current = await this.bound(session);
      if (current && current.id !== project.id) fail('SCIENCE_SESSION_ALREADY_BOUND');
      const record = await this.readOrCreate(join(this.config.stateRoot, `session-${keyOf(session)}.json`), {
        schema_version: '1.0', session_key: keyOf(session), project: alias, id: project.id,
      });
      if (record.id !== project.id || record.session_key !== keyOf(session)) fail('SCIENCE_BINDING_INVALID');
      this.bindings.set(session, project);
      return project;
    });
    this.queue = work.catch(() => undefined);
    return work;
  }
}

export default ScienceProjects;
