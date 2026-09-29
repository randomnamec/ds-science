/** Readiness facts, never a credential reader or a transport switch. */
import {MODEL_ROUTE,CAPACITY_BOUND} from './model-budget.mjs';
export const LIVE_BLOCKERS=Object.freeze(['EXPLICIT_AUTHENTICATED_LAUNCH_REQUIRED']);
export function modelReadiness(runtime){const active=runtime?.enabled===true;return {authorization:'PHASE3B_USD_0_60_APPROVED',approved_budget_USD:'0.60',access:active?'NATIVE_TRANSPORT_CONFIGURED_PER_REQUEST_GATE_REQUIRED':'DISABLED_BY_DEFAULT_AUTH_TRANSPORT_REQUIRED',transport_mode:runtime?.mode??'NOT_OBSERVED',route:MODEL_ROUTE,capacity_bound:CAPACITY_BOUND,credential_reference:'env:DSH_SCIENCE_DEEPSEEK_API_KEY',blockers:active?[]:[...LIVE_BLOCKERS],credentials:'ONLY_AUTH_COMPONENT_CAN_RESOLVE',actual_model_requests:'CONSULT_PERSISTENT_TRANSPORT_LEDGER'};}
export function denyExternalModel(){throw Error('SCIENCE_EXTERNAL_MODEL_DISABLED_'+LIVE_BLOCKERS.join('__'));}
