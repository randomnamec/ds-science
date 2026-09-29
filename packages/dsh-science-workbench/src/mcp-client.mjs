import * as mcpClient from '@deepseek-ai/dsh-mcp-client';
import { fileURLToPath } from 'node:url';
export const name='science-mcp-client';
export const inject=['tools'];
export function apply(ctx){
  ctx.plugin(mcpClient,{transport:'stdio',serverName:'science',command:process.execPath,
    args:[fileURLToPath(new URL('../mcp/server.mjs',import.meta.url))],env:{},cwd:process.cwd(),
    failOnStartupError:true,toolCallTimeoutMs:40000,maxInstructionBytes:2000});
}
