"""Contract tests with an explicitly synthetic Nextflow/nf-core executable pair."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"packages/dsh-science-workbench/skills/science-nfcore/scripts"))
import version_policy

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "packages/dsh-science-workbench/skills/science-nfcore/scripts/nfcore.py"
spec = importlib.util.spec_from_file_location("science_nfcore", SCRIPT)
nf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nf)

STUB = r'''
import json,os,sys,time
from pathlib import Path
args=sys.argv[1:]
if Path(sys.argv[0]).name=='java' and args==['-version']:
 print('openjdk version "21.0.0"');sys.exit(0)
if args in [['-version'],['--version']]:
 print('Nextflow version 25.10.0' if Path(sys.argv[0]).name=='nextflow' else 'nf-core 4.1.0');sys.exit(0)
if Path(sys.argv[0]).name=='nf-core':
 assert args[:3]==['pipelines','schema','validate']
 json.loads(Path(args[3]).read_text());json.loads(Path(args[4]).read_text())
 sys.exit(9 if os.environ.get('SCIENCE_NF_FIXTURE_MODE')=='schema-fail' else 0)
Path('nextflow-started.json').write_text(json.dumps(args))
params=json.loads(Path(args[args.index('-params-file')+1]).read_text())
Path('.nextflow/cache').mkdir(parents=True,exist_ok=True)
Path(args[args.index('-work-dir')+1]).mkdir(exist_ok=True)
mode=os.environ.get('SCIENCE_NF_FIXTURE_MODE')
if mode=='timeout':time.sleep(30)
if mode=='execution-fail':sys.exit(7)
out=Path(params['outdir']);out.mkdir(exist_ok=True)
if mode!='missing-output':(out/'counts.tsv').write_text('gene\tsynthetic\nTEST\t1\n')
for flag in ['-with-report','-with-timeline']:Path(args[args.index(flag)+1]).write_text('<p>SYNTHETIC FIXTURE ONLY</p>')
trace=Path(args[args.index('-with-trace')+1])
if mode!='missing-trace':trace.write_text('task_id\tname\tstatus\texit\tnative_id\tattempt\n1\tfake\tFAILED\t1\tfixture-1\t1\n2\tfake\tCOMPLETED\t0\tfixture-2\t2\n3\tcache\tCACHED\t0\tfixture-3\t1\n')
sys.exit(0)
'''


class NfcoreContracts(unittest.TestCase):
    def test_python_ftp_numeric_directory_requires_a_non_prerelease_archive(self):
        import version_policy
        from unittest.mock import patch
        class Response:
            def __init__(self,text):self.text=text
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,*args):return self.text.encode()
        def response(request,**kwargs):
            url=request.full_url
            return Response('<a href="Python-3.99.0rc1.tgz">rc</a>' if url.endswith('/3.99.0/') else '<a href="Python-3.14.6.tgz">stable</a>' if url.endswith('/3.14.6/') else '<a href="3.99.0/">future</a><a href="3.14.6/">stable</a>')
        with patch.object(version_policy.urllib.request,'urlopen',side_effect=response):self.assertEqual(version_policy.official('https://www.python.org/ftp/python/','python'),'3.14.6')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="science-nfcore-")
        self.directory = Path(self.temp.name).resolve()
        self.inspection = self.directory / "inspection"
        self.inspection.mkdir()
        schema = b'{"type":"object","properties":{"input":{"type":"string"},"outdir":{"type":"string"}}}'
        (self.inspection / "nextflow_schema.json").write_bytes(schema)
        nf.save(self.inspection / "inspection.json", {"format": "science-nfcore-inspection/1", "pipeline": "nf-core/rnaseq", "commit": "a" * 40,
                "requestedRevision": "1.0.0", "files": {"nextflow_schema.json": {"sha256": nf.digest(schema)}}})
        self.params = self.directory / "params.json"
        self.params.write_text('{}')
        self.fastq1 = self.directory / 'read one,$(never-execute).fastq.gz'
        self.fastq2 = self.directory / "read two.fastq.gz"
        for path in [self.fastq1,self.fastq2]:path.write_text("synthetic bytes, not FASTQ validation")
        self.sheet = self.directory / "samples.csv"
        self.sheet.write_text('sample,fastq_1,fastq_2\nsample_a,"'+self.fastq1.name+'",'+self.fastq2.name+'\n')
        self.bin = self.directory / "bin"
        self.bin.mkdir()
        for name in ["nextflow", "nf-core", "java"]:
            path = self.bin / name
            path.write_text("#!" + sys.executable + "\n" + STUB)
            path.chmod(0o755)
        self.env = {"PATH": str(self.bin) + ":/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1","SCIENCE_VERSION_AUTHORITY":str(self.directory/"authority")}

    def tearDown(self):
        self.temp.cleanup()

    def plan(self, *extra):
        args = nf.parser().parse_args(["prepare", "--inspection", str(self.inspection / "inspection.json"),
            "--params", str(self.params), "--samplesheet", str(self.sheet), "--required-columns", "sample,fastq_1", "--path-columns", "fastq_1,fastq_2",
            "--profile", "docker", "--run-dir", str(self.directory / "run with spaces; literal"), "--expect", "counts.tsv", *extra])
        with patch.dict(os.environ,self.env):
            observed=version_policy.observe();versions={r["id"]:r["currentVersion"] for r in observed["software"]};versions["nf-core/rnaseq"]="1.0.0"
            def fixed(url,kind):
                if kind=="github":return "25.10.0" if "nextflow-io" in url else "1.0.0"
                if kind=="pypi":return "4.1.0"
                if kind=="python":return versions["python"]
                return versions["java"].split(".")[0]
            with patch.object(version_policy,"official",fixed):return nf.prepare(args)

    def execute(self, plan, mode=None, resume=None, extra=()):
        directory = Path(plan["runDirectory"])
        env = dict(self.env)
        if mode:env['SCIENCE_NF_FIXTURE_MODE'] = mode
        args = [sys.executable, str(directory / "nfcore-helper.py"), "resume" if resume else "launch", "--run-dir", str(directory),
                "--expected-plan-sha256", plan["planSha256"], "--execute"]
        if resume:args += ["--from-run", resume]
        result = subprocess.run([*args,*extra], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, text=True)
        return result.returncode, json.loads(result.stdout)

    def test_inspection_pins_official_paths_and_refuses_mutable_branch(self):
        requests = []
        original = nf.fetch
        def fake(url):
            requests.append(url)
            if '/commits/' in url:return json.dumps({'sha':'b'*40}).encode()
            self.assertIn('/'+'b'*40+'/',url)
            return b'{}' if url.endswith('.json') else b'# synthetic metadata'
        nf.fetch=fake
        try:
            with self.assertRaisesRegex(ValueError,'RELEASE_OR_COMMIT'):nf.inspect_pipeline('nf-core/rnaseq','master',self.directory/'bad')
            result=nf.inspect_pipeline('nf-core/rnaseq','1.0.0',self.directory/'live-like')
            self.assertEqual(result['commit'],'b'*40)
            self.assertTrue(all(x.startswith(('https://api.github.com/repos/nf-core/','https://raw.githubusercontent.com/nf-core/')) for x in requests))
            self.assertEqual(result['pipelineExecution'],'NOT_RUN')
        finally:nf.fetch=original

    def test_csv_quoted_paths_optional_mates_and_lane_repeats_are_preserved(self):
        third=self.directory/'third.fq';third.write_text('another lane')
        with self.sheet.open('a') as stream:stream.write('sample_a,third.fq,\n')
        result=nf.samplesheet(self.sheet,['sample','fastq_1'],['fastq_1','fastq_2'])
        self.assertEqual(len(result['rows']),2);self.assertEqual(result['rows'][0]['fastq_1'],str(self.fastq1))
        self.assertEqual(result['rows'][1]['fastq_2'],'')
        self.assertTrue(result['sampleCountNotInferred'])

    def test_samplesheet_rejects_missing_files_duplicate_rows_and_column_mismatch(self):
        data=self.sheet.read_text();self.sheet.write_text(data+data.splitlines()[-1]+'\n')
        with self.assertRaisesRegex(ValueError,'DUPLICATE_COMPLETE_ROW'):nf.samplesheet(self.sheet)
        self.sheet.write_text(data)
        with self.assertRaisesRegex(ValueError,'COLUMNS_MISSING'):nf.samplesheet(self.sheet,['patient'])
        self.fastq1.unlink()
        with self.assertRaisesRegex(ValueError,'MISSING_OR_EMPTY'):nf.samplesheet(self.sheet,path_columns=['fastq_1'])

    def test_tsv_preparation_keeps_delimiter_and_matching_extension(self):
        sheet = self.directory / 'samples.tsv'
        sheet.write_text('sample\tread\nsynthetic\tread two.fastq.gz\n')
        result = subprocess.run([sys.executable, str(SCRIPT), 'prepare', '--inspection', str(self.inspection / 'inspection.json'),
            '--params', str(self.params), '--samplesheet', str(sheet), '--delimiter', 'tab', '--required-columns', 'sample,read',
            '--path-columns', 'read', '--profile', 'docker', '--run-dir', str(self.directory / 'tab-run'), '--expect', 'counts.tsv'],
            capture_output=True, text=True, check=True)
        prepared = json.loads(result.stdout)
        params = nf.read_json(Path(prepared['runDirectory']) / 'params.json')
        self.assertTrue(params['input'].endswith('/samplesheet.tsv'))
        checked = nf.samplesheet(params['input'], ['sample', 'read'], ['read'], '\t')
        self.assertEqual(checked['rows'][0]['read'], str(self.fastq2))

    def test_remote_paths_remain_unverified_and_need_explicit_scope(self):
        self.sheet.write_text('sample,fastq_1\ns1,s3://example-synthetic-bucket/fake.fastq.gz\n')
        with self.assertRaisesRegex(ValueError,'REMOTE_INPUT'):nf.samplesheet(self.sheet,path_columns=['fastq_1'])
        result=nf.samplesheet(self.sheet,path_columns=['fastq_1'],allow_remote=True)
        self.assertEqual(result['identities'][0]['verification'],'REMOTE_CONTENT_NOT_CHECKED')

    def test_frozen_plan_guards_parameter_input_schema_and_helper_changes(self):
        plan=self.plan();directory=Path(plan['runDirectory'])
        self.assertEqual(plan['status'],'PREPARED_NOT_RUN')
        self.assertFalse((directory/'nextflow-started.json').exists())
        nf.verify_plan(directory,plan['planSha256'])
        with self.assertRaisesRegex(ValueError,'PLAN_HASH'):nf.verify_plan(directory,'0'*64)
        params=directory/'params.json';saved=params.read_bytes();params.write_text('{}')
        with self.assertRaisesRegex(ValueError,'FROZEN_FILE_CHANGED'):nf.verify_plan(directory,plan['planSha256'])
        params.write_bytes(saved);self.fastq1.write_text('changed raw input')
        with self.assertRaisesRegex(ValueError,'INPUT_CHANGED'):nf.verify_plan(directory,plan['planSha256'])

    def test_ordered_configs_and_literal_paths_reach_argv_without_shell_interpolation(self):
        c1=self.directory/'one.config';c1.write_text('process.cpus = 1')
        c2=self.directory/'two.config';c2.write_text('process.memory = "1 GB"')
        plan=self.plan('--config',str(c1),'--config',str(c2));code,result=self.execute(plan)
        self.assertEqual(code,0,result);self.assertEqual(result['state'],'EXECUTION_COMPLETED_OUTPUTS_PRESENT')
        argv=result['argv'];self.assertEqual(argv[argv.index('-r')+1],'a'*40)
        self.assertEqual(argv[argv.index('-c')+1],','.join(str(Path(plan['runDirectory'])/x) for x in ['infrastructure-0.config','infrastructure-1.config']))
        self.assertEqual(result['scientificValidation'],'NOT_RUN');self.assertNotIn('-bg',argv)
        self.assertEqual(result['trace']['attemptStatusCounts']['FAILED'],1)
        self.assertEqual(result['trace']['attemptStatusCounts']['CACHED'],1)

    def test_schema_failure_prevents_nextflow_launch(self):
        plan=self.plan();code,result=self.execute(plan,'schema-fail')
        self.assertEqual(code,2);self.assertEqual(result['state'],'PARAMETER_VALIDATION_FAILED');self.assertFalse(result['nextflowStarted'])
        self.assertFalse((Path(plan['runDirectory'])/'nextflow-started.json').exists())

    def test_zero_cli_exit_cannot_accept_parameters_that_violate_schema(self):
        schema = nf.read_json(self.inspection/'nextflow_schema.json')
        schema['properties']['threads'] = {'type':'integer'}
        raw = json.dumps(schema).encode(); (self.inspection/'nextflow_schema.json').write_bytes(raw)
        inspection = nf.read_json(self.inspection/'inspection.json')
        inspection['files']['nextflow_schema.json']['sha256'] = nf.digest(raw)
        nf.save(self.inspection/'inspection.json', inspection)
        self.params.write_text('{"threads":"invalid"}')
        plan=self.plan();code,result=self.execute(plan)
        self.assertEqual(code,2);self.assertEqual(result['validation']['cliExitCode'],0)
        self.assertNotEqual(result['validation']['schemaExitCode'],0)
        self.assertFalse(result['nextflowStarted'])
        self.assertFalse((Path(plan['runDirectory'])/'nextflow-started.json').exists())

    def test_successful_exit_without_declared_output_is_incomplete(self):
        code,result=self.execute(self.plan(),'missing-output')
        self.assertEqual(code,2);self.assertEqual(result['exitCode'],0);self.assertEqual(result['state'],'OUTPUTS_INCOMPLETE')

    def test_successful_exit_without_execution_trace_is_incomplete(self):
        code,result=self.execute(self.plan(),'missing-trace')
        self.assertEqual(code,2);self.assertEqual(result['state'],'EXECUTION_EVIDENCE_INCOMPLETE')

    def test_rnaseq_multiqc_example_accepts_aligner_subdirectory(self):
        commands = (ROOT / 'packages/dsh-science-workbench/skills/science-nfcore/references/commands.md').read_text()
        self.assertIn("--expect 'multiqc/**/multiqc_report.html'", commands)
        run = self.directory / 'nested-multiqc-run'
        report = run / 'results/multiqc/star_salmon/multiqc_report.html'
        report.parent.mkdir(parents=True)
        report.write_text('<p>nested report</p>')
        observed = nf.outputs({'runDirectory': str(run), 'expectedOutputs': ['multiqc/**/multiqc_report.html']})
        self.assertEqual(observed[0]['count'], 1)
        self.assertEqual(observed[0]['matches'][0]['path'], 'multiqc/star_salmon/multiqc_report.html')

    def test_resume_uses_explicit_recorded_run_and_preserves_old_attempt(self):
        plan=self.plan();code,first=self.execute(plan,'execution-fail');self.assertEqual(code,2)
        code,error=self.execute(plan);self.assertEqual(code,1);self.assertIn('EXISTING_ATTEMPT',error['error'])
        code,error=self.execute(plan,resume='made_up');self.assertEqual(code,1);self.assertIn('RECORDED_RUN',error['error'])
        code,second=self.execute(plan,resume=first['runName']);self.assertEqual(code,0,second)
        self.assertEqual(second['argv'][-2:],['-resume',first['runName']]);self.assertNotEqual(second['runName'],first['runName'])
        self.assertEqual(nf.read_json(Path(first['attemptDirectory'])/'result.json')['state'],'EXECUTION_FAILED')
        code,error=self.execute(plan,resume=second['runName']);self.assertEqual(code,1);self.assertIn('ATTEMPT_LIMIT',error['error'])

    def test_resume_rejects_missing_cache(self):
        plan=self.plan();_,first=self.execute(plan,'execution-fail')
        (Path(plan['runDirectory'])/'.nextflow/cache').rmdir()
        code,error=self.execute(plan,resume=first['runName']);self.assertEqual(code,1);self.assertIn('CACHE_AND_WORK',error['error'])

    def test_existing_owner_lock_is_not_deleted_or_reused(self):
        plan=self.plan();lock=Path(plan['runDirectory'])/'run.lock';lock.write_text('{"pid":123,"host":"fixture"}')
        code,error=self.execute(plan);self.assertEqual(code,1);self.assertIn('RUN_LOCK_PRESENT',error['error']);self.assertTrue(lock.exists())

    def test_timeout_remains_unknown_until_explicit_stopped_evidence(self):
        plan=self.plan('--timeout-seconds','1');code,result=self.execute(plan,'timeout')
        self.assertEqual(code,2);self.assertEqual(result['state'],'STOP_REQUESTED_STATE_UNKNOWN');self.assertTrue(result['timedOut'])
        code,error=self.execute(plan,resume=result['runName']);self.assertEqual(code,1);self.assertIn('REQUIRES_VERIFICATION',error['error'])
        proof=self.directory/'stop-evidence.txt';proof.write_text('Synthetic test launcher is stopped. Fixture evidence only, not remote scheduler validation.')
        code,resumed=self.execute(plan,resume=result['runName'],extra=['--prior-stop-evidence',str(proof)]);self.assertEqual(code,0,resumed)
        self.assertEqual(resumed['priorStopObservation']['verification'],'USER_OR_AGENT_REPORTED_NOT_INDEPENDENTLY_CHECKED')

    def test_execute_flag_is_required(self):
        plan=self.plan();result=subprocess.run([sys.executable,str(SCRIPT),'launch','--run-dir',plan['runDirectory'],'--expected-plan-sha256',plan['planSha256']],capture_output=True,text=True,env=self.env)
        self.assertNotEqual(result.returncode,0);self.assertIn('EXPLICIT_EXECUTE_REQUIRED',result.stdout)


if __name__=='__main__':unittest.main(verbosity=2)
