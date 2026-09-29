/** Preserved Phase 1 wire contracts; Phase 2 execution contracts live in scientific-tools.mjs. */
export const VERSION = '0.3.1-phase3b.16';
export const SCHEMA_VERSION = '1.0';
export const HOST_VERSION = '0.1.7-rc.2';
const string = { type: 'string' };
const object = (properties, required = Object.keys(properties)) => ({
  type: 'object', properties, required, additionalProperties: false,
});
const envelope = data => object({
  schema_version: { type: 'string', const: SCHEMA_VERSION },
  status: { type: 'string', const: 'ok' },
  data,
  warnings: { type: 'array', items: string },
});
export const CONTRACTS = {
  science_doctor: {
    description: 'Inspect the local science plugin without installing, reading file contents or calling any model. Unprobed capabilities are explicitly NOT_RUN.',
    parameters: object({}),
    output: envelope(object({
      plugin_version: string, host_version: string, checked_at: string,
      project_id: { oneOf: [{ type: 'string' }, { type: 'null' }] },
      storage: object({ status: string, method: string }),
      filesystem: string, policy: object({ mode: string, network: string, isolation: string }),
      capabilities: object({ model_live: string, python: string, r: string, connectors: string, reviewer: string, remote_compute: string }),
    })),
  },
  science_project_open: {
    description: 'Bind this session to one startup-authorized project alias matching its workspace. Model input cannot grant a new directory.',
    parameters: object({ project: string }),
    output: envelope(object({ project_id: string, project: string, revision: { type: 'integer' }, bound_to_session: { type: 'boolean' } })),
  },
  science_file_fingerprint: {
    description: 'Compute SHA-256 from one ordinary file in the bound project, up to 16 MiB by default. Reject links, traversal and changing files. Returns no contents. A fingerprint is not scientific reproduction.',
    parameters: object({ project_id: string, relative_path: string }),
    output: envelope(object({
      project_id: string, relative_path: string, bytes: { type: 'integer' },
      algorithm: { type: 'string', const: 'SHA-256' }, sha256: string,
      started_at: string, finished_at: string, duration_ms: { type: 'integer' },
      stability: { type: 'string', const: 'METADATA_CHECKED_NOT_SNAPSHOT' },
    })),
  },
};

/** Reject surplus or malformed model fields instead of accepting a model-supplied digest. */
export function argumentsValid(name, args) {
  if (args === null || typeof args !== 'object' || Array.isArray(args)) return false;
  const fields = CONTRACTS[name].parameters.properties;
  return Object.keys(args).length === Object.keys(fields).length
    && Object.keys(fields).every(key => typeof args[key] === 'string' && args[key].length > 0 && args[key].length <= 1024);
}

/** Project a canonical value into durable text and metadata for DSH's generic Web card. */
export function outputFor(name) {
  return {
    schema: CONTRACTS[name].output,
    render: (_args, value) => [{ type: 'text', text: JSON.stringify(value, null, 2) }],
    presentationMeta: (_args, value) => ({ kind: 'dsh-lab-science', version: SCHEMA_VERSION, tool: name, result: value }),
  };
}
