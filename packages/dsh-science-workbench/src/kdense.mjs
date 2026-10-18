import { kdenseAdaptation } from './prompts/scientific-contract.mjs';
import { readFileSync, realpathSync, lstatSync } from 'node:fs';
import { join, resolve, dirname, isAbsolute, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';

export const kdenseRoot = fileURLToPath(new URL('../third_party/kdense/', import.meta.url));
const sha256 = value => createHash('sha256').update(value).digest('hex');
const identifier = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function inside(root, path) {
  if (typeof path !== 'string' || isAbsolute(path) || path.includes('\\') || path.split('/').includes('..') || path.includes('\0')) throw Error('KDENSE_PATH_INVALID');
  const base = realpathSync(root), target = resolve(base, path);
  if (!target.startsWith(base + sep) || lstatSync(target).isSymbolicLink() || !realpathSync(target).startsWith(base + sep)) throw Error('KDENSE_PATH_OUTSIDE_LIBRARY');
  return target;
}

export function kdenseIndex(root = kdenseRoot) {
  const index = JSON.parse(readFileSync(join(root, 'index.json'), 'utf8'));
  if (index.format !== 'science-kdense-library/1' || !/^[a-f0-9]{40}$/.test(index.commit) || !Array.isArray(index.skills)) throw Error('KDENSE_INDEX_INVALID');
  const names = new Set();
  for (const entry of index.skills) {
    if (!identifier.test(entry.name) || !entry.name.startsWith('kdense-') || names.has(entry.name) || !entry.description?.trim() || !/^[a-f0-9]{64}$/.test(entry.sha256)) throw Error('KDENSE_ENTRY_INVALID');
    names.add(entry.name);
  }
  return index;
}

export function kdenseSummaries(root = kdenseRoot) {
  const index = kdenseIndex(root);
  return index.skills.map(entry => ({
    name: entry.name, description: entry.description, keywords: entry.keywords,
    upstreamName: entry.upstreamName, source: 'kdense', commit: index.commit,
    license: entry.license, compatibility: entry.compatibility,
    invocation: entry.invocation, path: inside(root, entry.path),
    resourceBase: { kind: 'directory', path: dirname(inside(root, entry.path)) },
  }));
}

function integrationNotes(entry, index) {
  return `## Science Workbench integration\n\n` +
    `Source: ${index.repository}/tree/${index.commit}/skills/${entry.directory}. ` +
    `Native skill name: ${entry.name}; upstream name: ${entry.upstreamName}. ` +
    `The upstream files are preserved with their license notices.\n\n` +
    `Installing this skill installs guidance and bundled resources, not its scientific dependencies, accounts, model weights or MCP services. Dependency readiness has not been inferred from installation. Read this skill's prerequisites and inspect the selected environment before running its scripts.\n\n` +
    `Use the resource directory provided by the native skill tool for relative scripts and references; write outputs in the research project, never in the installed library. Other imported skills use the kdense- prefix; discover their exact name with science_discover. For docx/pdf/pptx/xlsx use the host's independently installed document tools; those four upstream skills are not bundled.\n\n` +
    `Follow the user's task, native permissions and current specialist tool scope. Upstream allowed-tools and agent-specific commands do not grant extra permissions or install services. Use science_artifact to preserve declared inputs and outputs, science_run for persistent Python/R cells, and native jobs for external commands. Keep parameters, environment and actual execution evidence with results. Clinical interpretations require qualified review.\n\n` +
    `For nf-core execution retain the existing science-nfcore / science-nfcore-prepare / science-nfcore-run / science-nfcore-results workflow: freeze the plan, select Docker when appropriate, execute explicitly, and resume only the exact retained run. kdense-nextflow adds authoring and troubleshooting knowledge without replacing that execution path.\n\n` +
    (['literature-review','hypothesis-generation','scientific-writing'].includes(entry.upstreamName)?kdenseAdaptation+'\n\n':'') +
    `---\n\n`;
}

export function loadKdenseSkill(name, root = kdenseRoot) {
  const index = kdenseIndex(root), entry = index.skills.find(skill => skill.name === name);
  if (!entry) return undefined;
  const path = inside(root, entry.path), bytes = readFileSync(path);
  if (sha256(bytes) !== entry.sha256) throw Error('KDENSE_SKILL_HASH_MISMATCH');
  const text = bytes.toString('utf8'), frontmatter = /^---\r?\n[\s\S]*?\r?\n---(?:\r?\n|$)/.exec(text);
  if (!frontmatter) throw Error('KDENSE_FRONTMATTER_INVALID');
  return { name: entry.name, description: entry.description, source: 'kdense', provider: 'science-kdense',
    invocation: entry.invocation, path, resourceBase: { kind: 'directory', path: dirname(path) },
    metadata: { upstream: entry.metadata, commit: index.commit, license: entry.license },
    content: integrationNotes(entry, index) + text.slice(frontmatter[0].length).trim(),
  };
}

export function kdenseProvider(root = kdenseRoot) {
  return { name: 'science-kdense',
    async list() {
      return kdenseSummaries(root).map(({ keywords, upstreamName, commit, license, compatibility, ...summary }) => ({
        ...summary, provider: 'science-kdense', rank: 600, locator: summary.name,
      }));
    },
    async get(candidate, options = {}) {
      options.signal?.throwIfAborted();
      return loadKdenseSkill(candidate.locator, root);
    },
  };
}

export function verifyKdense(root = kdenseRoot) {
  const index = kdenseIndex(root), failures = [];
  for (const [path, expected] of Object.entries(index.files)) {
    try {
      const target=inside(root,path);
      if (sha256(readFileSync(target)) !== expected) failures.push({ path, error: 'HASH_MISMATCH' });
      if (process.platform!=='win32' && index.modes?.[path] && (lstatSync(target).mode & 0o111) !== (parseInt(index.modes[path],8) & 0o111)) failures.push({ path, error: 'EXECUTABLE_MODE_MISMATCH' });
    }
    catch (error) { failures.push({ path, error: error.code ?? error.message }); }
  }
  return { status: failures.length ? 'FAIL' : 'PASS', repository: index.repository, commit: index.commit,
    skills: index.skills.length, files: Object.keys(index.files).length, failures,
    executableModeVerification:process.platform==='win32'?'NOT_APPLICABLE_NTFS; ARCHIVE_MODES_PINNED_IN_INDEX':'POSIX_MODE_BITS',
    excluded: index.excluded, dependencyReadiness: 'NOT_PROBED', scientificExecution: 'NOT_RUN' };
}
