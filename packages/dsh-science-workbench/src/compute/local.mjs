import { SSHBackend } from './ssh.mjs';
import { rpcJSON } from './transport.mjs';
import { resourcePath } from '../executor.mjs';
export class LocalBackend extends SSHBackend{
  constructor(config,call=rpcJSON){super(config,{request:request=>call('/usr/bin/python3',[resourcePath('workers/compute/runner.py'),'--policy',config.policy_path],request,{timeoutMs:30000,maxBytes:48*1024*1024})});}
  async probe(){return this.transport.request({action:'probe'});}
}
