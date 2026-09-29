/** TEST ONLY: defense in depth over Seatbelt; real byte streams with a deterministic slow-read window. */
import fs from 'node:fs';
import net from 'node:net';
import childProcess from 'node:child_process';
import { syncBuiltinESMExports } from 'node:module';

globalThis.__phase1Network = [];
globalThis.__phase1Streams = [];
const originalConnect = net.Socket.prototype.connect;
net.Socket.prototype.connect = function (...args) {
  const normalized = Array.isArray(args[0]) ? args[0] : args;
  const first = normalized[0];
  const host = typeof first === 'object' ? first.host : typeof normalized[1] === 'string' ? normalized[1] : 'localhost';
  const path = typeof first === 'object' ? first.path : typeof first === 'string' ? first : undefined;
  if (path || !['127.0.0.1', 'localhost', '::1'].includes(host ?? 'localhost')) {
    globalThis.__phase1Network.push({ operation: 'connect', denied: true, target: 'NON_LOOPBACK_OR_IPC' });
    throw Object.assign(new Error('PHASE1_NETWORK_DENIED'), { code: 'PHASE1_NETWORK_DENIED' });
  }
  return originalConnect.apply(this,args);
};
globalThis.__phase1RawConnect = originalConnect; // Test-only OS-level denial probe.
const originalFetch = globalThis.fetch;
globalThis.fetch = (input, init) => {
  const url = new URL(typeof input === 'string' || input instanceof URL ? input : input.url);
  if (!['127.0.0.1','localhost','[::1]'].includes(url.hostname)) {
    globalThis.__phase1Network.push({ operation:'fetch', denied:true, target: 'NON_LOOPBACK' });
    return Promise.reject(Object.assign(new Error('PHASE1_NETWORK_DENIED'),{code:'PHASE1_NETWORK_DENIED'}));
  }
  return originalFetch(input,init);
};
for (const method of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork']) {
  childProcess[method] = () => { throw Object.assign(new Error('PHASE1_PROCESS_DENIED'), {code:'PHASE1_PROCESS_DENIED'}); };
}
const originalReadStream = fs.createReadStream;
fs.createReadStream = function(path, options) {
  const monitored = String(path).startsWith(process.env.PHASE1_PROJECT_A+'/') || String(path).startsWith(process.env.PHASE1_PROJECT_B+'/');
  if (!monitored) return originalReadStream(path,options);
  const slow = /\/(cancel|changing|timeout)\.bin$/.test(String(path));
  const record = { file: String(path).split('/').at(-1), opened: false, closed: false, bytes:0 };
  globalThis.__phase1Streams.push(record);
  const stream = originalReadStream(path,{...options, ...(slow ? {highWaterMark:64} : {})});
  if (slow) {
    const read = stream._read;
    stream._read = function(size) { setTimeout(() => { if (!stream.destroyed) read.call(stream,size); }, 75); };
  }
  stream.once('open',()=>{record.opened=true;});
  stream.on('data',chunk=>{record.bytes+=chunk.length;});
  stream.once('close',()=>{record.closed=true;});
  return stream;
};
syncBuiltinESMExports();
