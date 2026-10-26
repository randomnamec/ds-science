import { now } from './store.mjs';

export function reproductionBundle(service,scope,runId) {
  const {store}=service,run=store.get(runId,scope.project,'run');
  const cells=[...(run.priorCells??[]),{code:run.code,cellId:run.cellId}];
  const replayInputs=[...new Set([...(run.priorCells??[]).flatMap(c=>c.inputs??[]),...(run.inputs??[])])];
  const artifacts=[...new Set([...replayInputs,...(run.outputs??[])])].map(id=>store.get(id,scope.project,'artifact'));
  return {format:'science-reproduction-bundle/1',captured:now(),run,cells,replayInputs,
    computeEvidence:service.compute?.evidenceSnapshot(scope,run.computeJobIds??[])??{status:'NOT_AVAILABLE_LEGACY_RECORD'},
    runtimeProvenance:service.runtime?.lineage.snapshot(scope,[run.id,...artifacts.map(a=>a.id)])??{coverage:'NOT_AVAILABLE'},
    artifacts,...store.exportArtifacts(artifacts),reproducibility:'NOT_RUN',caveats:[
      'Exact submitted cells, including earlier failed cells, are recorded; external reads and hidden mutable inputs may be missing.',
      'Package versions describe the observed runtime, not a complete environment lock.',
      'Re-run in a new directory and compare outputs before claiming reproduction.',
    ]};
}
