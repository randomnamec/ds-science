"""Read-only monitoring fixtures; no real analysis, SSH or external datasets."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('run_monitor', ROOT / 'packages/dsh-science-workbench/skills/science-nfcore/scripts/run_monitor.py')
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.run = self.root / 'run one'
        self.attempt = self.run / 'attempts/one'
        self.attempt.mkdir(parents=True)
        self.save(self.run / 'plan.json', {'format':'science-nfcore-plan/1', 'pipeline':'nf-core/rnaseq', 'requestedRevision':'3.18.0'})
        self.save(self.run / 'current.json', {'attempt':'attempts/one', 'runName':'science_fixture'})
        self.save(self.attempt / 'result.json', {'state':'RUNNING', 'started':'2026-10-20T01:00:00Z'})

    def tearDown(self):
        self.temp.cleanup()

    def save(self, path, value):
        path.write_text(json.dumps(value))

    def test_launch_events_show_active_tasks_before_trace_completion(self):
        (self.attempt / 'nextflow.log').write_text('Oct-20 DEBUG x - [ab/123456] Submitted process > NFCORE_RNASEQ:RNASEQ:STAR_ALIGN (sample one)\n')
        value = monitor.observe_run(self.root, 'run one')
        self.assertEqual(value['tasks'], [{'name':'NFCORE_RNASEQ:RNASEQ:STAR_ALIGN (sample one)','status':'RUNNING'}])

    def test_trace_latest_retry_wins_and_cache_is_completed_evidence(self):
        (self.attempt / 'trace.tsv').write_text('task_id\tname\tstatus\tattempt\n1\tSTAR (a)\tFAILED\t1\n2\tSTAR (a)\tCOMPLETED\t2\n3\tFASTQC (b)\tCACHED\t1\n')
        tasks, clipped = monitor.tasks(self.attempt)
        self.assertFalse(clipped)
        self.assertEqual({t['name']:t['status'] for t in tasks}, {'STAR (a)':'COMPLETED','FASTQC (b)':'CACHED'})

    def test_running_retry_is_not_overwritten_by_old_failed_trace(self):
        (self.attempt / 'trace.tsv').write_text('name\tstatus\tattempt\nSTAR (a)\tFAILED\t1\n')
        (self.attempt / 'nextflow.log').write_text('Submitted process > STAR (a)\n')
        self.assertEqual(monitor.tasks(self.attempt)[0][0]['status'], 'RUNNING')

    def test_monitor_completion_event_clears_running(self):
        (self.attempt / 'nextflow.log').write_text('Submitted process > STAR (a)\nTask completed > TaskHandler[id: 1; name: STAR (a); status: COMPLETED; exit: 0; workDir: /tmp]\n')
        self.assertEqual(monitor.tasks(self.attempt)[0][0]['status'], 'COMPLETED')

    def test_incomplete_appended_trace_row_is_ignored_until_newline(self):
        (self.attempt / 'trace.tsv').write_text('name\tstatus\nA\tCOMPLETED\nB\tFAIL')
        self.assertEqual(monitor.tasks(self.attempt)[0], [{'name':'A','status':'COMPLETED'}])

    def test_large_log_and_trace_keep_bounded_tail_and_header(self):
        (self.attempt / 'nextflow.log').write_text('x' * 1000 + '\nSubmitted process > STAR (a)\n')
        with patch.object(monitor, 'LIMIT', 64):
            # tail's explicit limit exercises a genuinely truncated read.
            text, clipped = monitor.tail(self.attempt / 'nextflow.log', 64)
        self.assertTrue(clipped)
        self.assertIn('Submitted process > STAR', text)

    def test_resume_reads_only_current_attempt(self):
        (self.attempt / 'trace.tsv').write_text('name\tstatus\nOLD\tFAILED\n')
        second = self.run / 'attempts/two'
        second.mkdir()
        self.save(second / 'result.json', {'state':'RUNNING'})
        (second / 'trace.tsv').write_text('name\tstatus\nNEW\tCACHED\n')
        self.save(self.run / 'current.json', {'attempt':'attempts/two','runName':'resume_fixture'})
        self.assertEqual(monitor.observe_run(self.root, self.run)['tasks'][0]['name'], 'NEW')

    def test_paths_and_symlink_logs_cannot_escape_the_owned_project(self):
        with self.assertRaisesRegex(ValueError, 'OUTSIDE_PROJECT'):
            monitor.observe_run(self.root, self.root.parent)
        self.save(self.run / 'current.json', {'attempt':'../../outside'})
        with self.assertRaisesRegex(ValueError, 'OUTSIDE_RUN'):
            monitor.observe_run(self.root, self.run)
        (self.attempt / 'trace.tsv').symlink_to(self.root / 'plan-outside.json')
        with self.assertRaisesRegex(ValueError, 'LOG_OUTSIDE_ATTEMPT'):
            monitor.tasks(self.attempt)

    def test_one_unreadable_run_does_not_hide_other_runs_or_metrics(self):
        value = monitor.snapshot({'root':str(self.root), 'runs':['missing',str(self.run)]})
        self.assertEqual(value['runs'][0]['state'], 'MONITORING_UNAVAILABLE')
        self.assertEqual(value['runs'][1]['pipeline'], 'nf-core/rnaseq')
        self.assertGreater(value['metrics']['diskTotal'], 0)

    def test_registry_is_stable_on_resume_and_remote_alias_is_preserved(self):
        for _ in range(2):
            monitor.register(self.root, 'runs/owned', alias='PI', remote_project='/data/project')
        files = list((self.root / monitor.REGISTRY).glob('*.json'))
        self.assertEqual(len(files), 1)
        self.assertEqual(json.loads(files[0].read_text())['alias'], 'PI')

    def test_registry_failure_is_nonfatal(self):
        (self.root / '.science').write_text('occupied')
        monitor.register(self.root, self.run)

    def command(self, suffix='1234567890', code='#!/bin/bash\nSTAR --genomeDir reference --readFilesIn sample.fastq.gz\n'):
        work = self.run / 'work/ab' / suffix
        work.mkdir(parents=True, exist_ok=True)
        (work / '.command.sh').write_text(code)
        (work / '.command.run').write_text('WRAPPER MUST NOT BE DISPLAYED')
        return work

    def test_actual_interpolated_task_body_is_read_by_submitted_hash(self):
        code = '#!/usr/bin/env python3\nprint("<script>literal</script>")\n'
        work = self.command(code=code)
        (self.attempt / 'nextflow.log').write_text('[ab/123456] Submitted process > STAR (a)\n')
        item = monitor.observe_run(self.root, self.run)['executingCode'][0]
        self.assertEqual(item['code'], code)
        self.assertEqual(item['language'], 'python')
        self.assertEqual(item['path'], str(work / '.command.sh'))

    def test_latest_retry_uses_new_body_and_missing_hash_does_not_reuse_old_body(self):
        self.command()
        self.command('abcdef1234', 'new retry code\n')
        log = self.attempt / 'nextflow.log'
        log.write_text('[ab/123456] Submitted process > STAR (a)\n[ab/abcdef] Submitted process > STAR (a)\n')
        self.assertEqual(monitor.observe_run(self.root, self.run)['executingCode'][0]['code'], 'new retry code\n')
        with log.open('a') as stream:
            stream.write('Submitted process > STAR (a)\n')
        self.assertIsNone(monitor.observe_run(self.root, self.run)['executingCode'][0]['code'])

    def test_running_trace_hash_is_supported_but_completed_tasks_have_no_live_code(self):
        self.command()
        trace = self.attempt / 'trace.tsv'
        trace.write_text('name\tstatus\thash\nSTAR (a)\tRUNNING\tab/123456\n')
        self.assertTrue(monitor.observe_run(self.root, self.run)['executingCode'][0]['code'])
        trace.write_text('name\tstatus\thash\nSTAR (a)\tCOMPLETED\tab/123456\n')
        self.assertEqual(monitor.observe_run(self.root, self.run)['executingCode'], [])

    def test_ambiguous_hash_and_symlink_code_are_unavailable(self):
        work = self.command()
        other = self.command('123456ffff')
        (self.attempt / 'nextflow.log').write_text('[ab/123456] Submitted process > STAR (a)\n')
        self.assertIsNone(monitor.observe_run(self.root, self.run)['executingCode'][0]['code'])
        (other / '.command.sh').unlink()
        (other / '.command.run').unlink()
        other.rmdir()
        (work / '.command.sh').unlink()
        (work / '.command.sh').symlink_to(self.run / 'plan.json')
        self.assertIsNone(monitor.observe_run(self.root, self.run)['executingCode'][0]['code'])

    def test_work_directory_cannot_escape_run_and_code_reads_are_bounded(self):
        self.command(code='X' * 100)
        (self.attempt / 'nextflow.log').write_text('[ab/123456] Submitted process > STAR (a)\n')
        item = monitor.observe_run(self.root, self.run, [16])['executingCode'][0]
        self.assertEqual(item['code'], 'X' * 16)
        self.assertTrue(item['truncated'])
        (self.run / 'work').rename(self.root / 'outside-work')
        (self.run / 'work').symlink_to(self.root / 'outside-work', target_is_directory=True)
        self.assertIsNone(monitor.observe_run(self.root, self.run)['executingCode'][0]['code'])

    def test_failed_attempt_never_claims_leftover_task_code_is_running(self):
        self.command()
        (self.attempt / 'nextflow.log').write_text('[ab/123456] Submitted process > STAR (a)\n')
        self.save(self.attempt / 'result.json', {'state':'EXECUTION_FAILED'})
        self.assertEqual(monitor.observe_run(self.root, self.run)['executingCode'], [])


if __name__ == '__main__':
    unittest.main()
