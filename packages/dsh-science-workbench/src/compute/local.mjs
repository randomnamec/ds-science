import { windows, pythonExecutable } from '../platform.mjs';
import { SSHBackend } from './ssh.mjs';
import { rpcJSON } from './transport.mjs';
import { resourcePath } from '../executor.mjs';
export class LocalBackend extends SSHBackend{
  constructor(config,call=rpcJSON){super(config,{request:request=>call(windows?(config.runner_executable??pythonExecutable()):'/usr/bin/python3',[resourcePath(windows?'workers/compute/runner_windows.py':'workers/compute/runner.py'),'--policy',config.policy_path],request,{timeoutMs:30000,maxBytes:48*1024*1024})});}
  async probe(){return this.transport.request({action:'probe'});}
}
