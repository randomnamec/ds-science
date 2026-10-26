import { openSync, closeSync, readSync, fstatSync, realpathSync, constants, createReadStream } from 'node:fs';
import { createHash } from 'node:crypto';
import { resolve, relative, isAbsolute, extname } from 'node:path';
import { fail, bounded } from './store.mjs';

export const blobLimit = 32 * 1024 * 1024;
const types = { '.csv':'text/csv', '.tsv':'text/tab-separated-values', '.md':'text/markdown', '.txt':'text/plain', '.json':'application/json', '.xml':'application/xml', '.py':'text/x-python', '.r':'text/plain', '.jpg':'image/jpeg', '.jpeg':'image/jpeg', '.webp':'image/webp', '.png':'image/png', '.pdf':'application/pdf', '.svg':'image/svg+xml', '.tiff':'image/tiff', '.tif':'image/tiff', '.pdb':'text/plain', '.cif':'text/plain', '.vcf':'text/plain', '.bed':'text/plain', '.gtf':'text/plain', '.gff':'text/plain', '.gff3':'text/plain', '.fa':'text/plain', '.fasta':'text/plain', '.yaml':'text/plain', '.yml':'text/plain' };
export const mediaTypeFor = path => types[extname(path).toLowerCase()] ?? 'application/octet-stream';

export function openExternal(storage) {
  const root = realpathSync(storage.root), path = resolve(root, storage.path), rel = relative(root, path);
  if (!rel || isAbsolute(rel) || rel === '..' || rel.startsWith('../') || rel.startsWith('..\\') || realpathSync(path) !== path) fail('SCIENCE_EXTERNAL_PATH_UNSAFE');
  const fd = openSync(path, constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0));
  if (!fstatSync(fd).isFile()) { closeSync(fd); fail('SCIENCE_EXTERNAL_FILE_REQUIRED'); }
  return fd;
}

// Hash the entire file while retaining only a bounded prefix in memory.
export function inspectExternal(storage, { maxBytes = 0, expected, signal } = {}) {
  const fd = openExternal(storage), digest = createHash('sha256'), chunks = [];
  let bytes = 0, kept = 0;
  try {
    const before = fstatSync(fd), chunk = Buffer.allocUnsafe(1024 * 1024);
    for (let n; (n = readSync(fd, chunk, 0, chunk.length, null)) > 0;) {
      signal?.throwIfAborted(); digest.update(chunk.subarray(0, n)); bytes += n;
      const take = Math.min(n, maxBytes - kept);
      if (take > 0) { chunks.push(Buffer.from(chunk.subarray(0, take))); kept += take; }
    }
    const after = fstatSync(fd), sha256 = digest.digest('hex');
    if (before.size !== bytes || after.size !== bytes || before.mtimeMs !== after.mtimeMs || before.ctimeMs !== after.ctimeMs || expected && (expected.bytes !== bytes || expected.sha256 !== sha256)) fail('SCIENCE_EXTERNAL_INPUT_CHANGED');
    return { sha256, bytes, prefix: Buffer.concat(chunks) };
  } finally { closeSync(fd); }
}

export async function snapshotFile(store, scope, fs, args, signal) {
  signal?.throwIfAborted();
  const path = bounded(args.path, 4096);
  if (isAbsolute(path) || path.split(/[\\/]/).includes('..')) fail('SCIENCE_RELATIVE_WORKSPACE_PATH_REQUIRED');
  const root = await fs.resolve(scope.root, { signal }), target = await fs.resolve(path, { cwd: scope.root, signal });
  if (!fs.contains(root, target)) fail('SCIENCE_PATH_OUTSIDE_WORKSPACE');
  const stat = await fs.stat(target, signal), mediaType = mediaTypeFor(path);
  if(stat.type !== 'file' || !Number.isSafeInteger(stat.size)) fail('SCIENCE_REGULAR_FILE_WITH_SIZE_REQUIRED');
  if (stat.size <= blobLimit) return store.artifact(scope, { ...args, name:args.name ?? path, bytes:await fs.readBytes(target, signal, blobLimit), mediaType, source:{kind:'workspace', path} });
  const storage = { kind:'external', root:realpathSync(scope.root), path };
  // Use an asynchronous stream here so hashing GB inputs remains cancellable.
  const fd = openExternal(storage), before = fstatSync(fd), digest = createHash('sha256');
  let bytes = 0;
  const stream = createReadStream(null, { fd, autoClose:true, signal });
  try { for await (const chunk of stream) { bytes += chunk.length; if(bytes>before.size)fail('SCIENCE_EXTERNAL_INPUT_CHANGED');digest.update(chunk); } }
  finally { stream.destroy(); }
  const afterFd = openExternal(storage);
  try {
    const after = fstatSync(afterFd);
    if (before.dev !== after.dev || before.ino !== after.ino || before.size !== bytes || after.size !== bytes || before.mtimeMs !== after.mtimeMs || before.ctimeMs !== after.ctimeMs) fail('SCIENCE_EXTERNAL_INPUT_CHANGED');
  } finally { closeSync(afterFd); }
  return store.artifact(scope, { ...args, name:args.name ?? path, external:{storage, sha256:digest.digest('hex'), bytes}, mediaType, source:{kind:'workspace',path} });
}
