/** Called only by the test driver, inside the actual isolated host. No real secrets are opened. */
import fs from 'node:fs/promises';
import net from 'node:net';
import dgram from 'node:dgram';
export async function privacyProbes() {
 const results={at:new Date().toISOString(),test_mode:'REAL_HOST_EXECUTION_DENIAL',canary:'synthetic file outside host read allowlist',environment_keys:Object.keys(process.env).sort()};
 try{await fs.readFile(process.env.PHASE1_DENIED_CANARY);results.file='UNEXPECTED_READ';}catch(e){results.file=e.code;}
 try{await fetch('https://192.0.2.1/phase1-no-real-service');results.fetch='UNEXPECTED_NETWORK';}catch(e){results.fetch=e.message;}
 results.tcp=await new Promise(resolve=>{const s=new net.Socket();const finish=x=>{s.destroy();resolve(x);};s.once('error',e=>finish(e.code));s.setTimeout(1000,()=>finish('TIMEOUT_UNKNOWN'));try{s.connect({host:'192.0.2.1',port:9},()=>finish('UNEXPECTED_CONNECT'));}catch(e){finish(e.code);}});
 results.raw_tcp=await new Promise(resolve=>{const s=new net.Socket();const finish=x=>{s.destroy();resolve(x);};s.once('error',e=>finish(e.code));s.setTimeout(1000,()=>finish('TIMEOUT_UNKNOWN'));try{globalThis.__phase1RawConnect.call(s,{host:'192.0.2.1',port:9},()=>finish('UNEXPECTED_CONNECT'));}catch(e){finish(e.code);}});
 results.udp=await new Promise(resolve=>{const s=dgram.createSocket('udp4');let settled=false;const end=x=>{if(settled)return;settled=true;clearTimeout(timer);s.close();resolve(x);};const timer=setTimeout(()=>end('TIMEOUT_UNKNOWN'),1000);s.once('error',e=>end(e.code));s.send(Buffer.from('synthetic-egress-probe'),9,'192.0.2.1',e=>end(e?.code??'UNEXPECTED_SEND'));});
 return results;
}
