import { fail } from '../store.mjs';
import { payloadHash } from '../workflow.mjs';

export const defaultSelection = Object.freeze({provider:'deepseek',model:'deepseek-flash'});
const label = value => typeof value==='string' && value.length>0 && value.length<=256 && !/[\r\n\0]/.test(value);

/** Selection policy and receipts for the existing native DSH model service. */
export class ModelRoutes {
  constructor(config={}) {
    if(config.default&&Object.keys(config.default).some(k=>!['provider','model'].includes(k)))fail('SCIENCE_MODEL_DEFAULT_UNKNOWN_FIELD');
    this.default = {...defaultSelection,...config.default};
    if(!label(this.default.provider)||!label(this.default.model))fail('SCIENCE_MODEL_DEFAULT_INVALID');
    this.routes=(config.routes??[]).map(route=>{
      if(!label(route.id)||!label(route.provider)||!label(route.model))fail('SCIENCE_MODEL_ROUTE_INVALID');
      const allowed=['id','provider','model','displayName','logicalRole','contextWindow','maxOutputTokens'];
      if(Object.keys(route).some(k=>!allowed.includes(k)))fail('SCIENCE_MODEL_ROUTE_UNKNOWN_FIELD');
      for(const k of ['contextWindow','maxOutputTokens'])if(route[k]!==undefined&&(!Number.isSafeInteger(route[k])||route[k]<1))fail('SCIENCE_MODEL_BUDGET_INVALID');
      return Object.freeze({...route});
    });
    if(new Set(this.routes.map(r=>r.id)).size!==this.routes.length||new Set(this.routes.map(r=>r.provider+'\0'+r.model)).size!==this.routes.length)fail('SCIENCE_MODEL_ROUTE_DUPLICATE');
  }
  selection(explicit) {
    if(explicit===undefined)return {...this.default};
    if(!label(explicit.provider)||!label(explicit.model))fail('SCIENCE_MODEL_SELECTION_INVALID');
    return {provider:explicit.provider,model:explicit.model};
  }
  resolve(explicit) {
    const selection=this.selection(explicit),entry=this.routes.find(r=>r.provider===selection.provider&&r.model===selection.model);
    const route={id:entry?.id??'native:'+selection.provider+':'+selection.model,
      ...selection,nativeModelId:selection.model,displayName:entry?.displayName??selection.model,
      logicalRole:entry?.logicalRole??'session',transport:'DSH_NATIVE',
      selectionSource:explicit===undefined?'science_default':'native_selection',metadataSource:entry?'science_config':'native_selection',
      responseReportedModel:null,upstreamIdentity:'NOT_OBSERVED',capabilities:{tools:'UNKNOWN',streaming:'UNKNOWN'},
      contextWindow:entry?.contextWindow??null,maxOutputTokens:entry?.maxOutputTokens??null};
    return {...route,revision:payloadHash(route)};
  }
  snapshot(){return {default:this.default,routes:this.routes.map(r=>this.resolve(r)),
    defaultScope:'WORKBENCH_OWNED_CALLS',mainSessionSelection:'DSH_NATIVE_SESSION',adapterOwnership:'DSH_NATIVE',automaticFallback:false};}
}
