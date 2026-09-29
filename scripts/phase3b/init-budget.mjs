/** One authorized ledger for the entire stage, never reset by a new process or build. */
import {readFileSync,writeFileSync,existsSync} from 'node:fs';import {createHash} from 'node:crypto';import {pathToFileURL} from 'node:url';
const root=new URL('../../',import.meta.url),L=JSON.parse(readFileSync(new URL('.phase3b/layout.json',root)));
const {PersistentModelBudget,createGrant}=await import(pathToFileURL(L.area+'/dsh-home/profiles/science/node_modules/dsh-lab-science/src/model-budget.mjs'));
const hash=p=>createHash('sha256').update(readFileSync(new URL(p,root))).digest('hex');
const g=createGrant({authorization_sha256:hash('PHASE3B_AUTHORIZATION.md'),proposal_sha256:hash('docs/PHASE3_MODEL_BUDGET_PROPOSAL.md'),plan_sha256:hash('docs/PHASE3B_TEST_PLAN.json')});
if(!existsSync(L.model_ledger)&&existsSync(new URL('audit/phase3b/MODEL_BUDGET_LEDGER.json',root)))throw Error('LEDGER_MISSING_RESTORE_EXISTING_NO_RESET');
const b=existsSync(L.model_ledger)?new PersistentModelBudget(L.model_ledger,g):PersistentModelBudget.create(L.model_ledger,g);
b.recoverAbandoned();writeFileSync(new URL('audit/phase3b/MODEL_BUDGET_LEDGER.json',root),JSON.stringify(b.snapshot(),null,2)+'\n');b.close();console.log('PASS authorized USD0.60 cumulative ledger opened without resetting; live access BLOCKED');
