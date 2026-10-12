import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('classroom', Path(__file__).resolve().parents[2] / 'packages/dsh-science-workbench/workers/classroom.py')
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class ClassroomRawData(unittest.TestCase):
    def setUp(self):
        self.cwd = Path.cwd()
        self.area = tempfile.TemporaryDirectory()
        os.chdir(self.area.name)
        self.raw = gzip.compress(b'@read1\nACGN\n+\nIIII\n@read2\nACGT\n+\n!!!!\n', mtime=0)
        self.item = {'run': 'SRR123456', 'name': 'SRR123456_1.fastq.gz',
                     'url': 'https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR123/SRR123456/SRR123456_1.fastq.gz',
                     'bytes': len(self.raw), 'md5': hashlib.md5(self.raw).hexdigest()}
        Path('lesson').mkdir()
        Path('lesson/manifest.json').write_text(json.dumps({'schemaVersion': 'science-classroom-raw/1', 'case': 'airway', 'files': [self.item]}))

    def tearDown(self):
        os.chdir(self.cwd)
        self.area.cleanup()

    def test_budget_stops_before_any_transfer(self):
        with patch.object(worker, 'open_url') as request:
            with self.assertRaisesRegex(ValueError, 'BUDGET_EXCEEDED'):
                worker.download('lesson/manifest.json', ['SRR123456'], 1)
            request.assert_not_called()
        self.assertFalse(Path('lesson/raw').exists())

    def test_download_verifies_then_reuses_original_bytes(self):
        with patch.object(worker, 'open_url', return_value=io.BytesIO(self.raw)) as request:
            result = worker.download('lesson/manifest.json', ['SRR123456'], len(self.raw))
            self.assertEqual(result['status'], 'RAW_DOWNLOAD_VERIFIED')
            self.assertEqual(result['analysisStatus'], 'NOT_RUN')
            worker.download('lesson/manifest.json', ['SRR123456'], len(self.raw))
            self.assertEqual(request.call_count, 1)
        self.assertEqual(Path('lesson/raw/SRR123456_1.fastq.gz').read_bytes(), self.raw)
        result = worker.qc('lesson/manifest.json', ['SRR123456'], 1)
        self.assertEqual(result['results'][0]['observedReads'], 1)
        self.assertEqual(result['results'][0]['meanPhred33'], 40)
        self.assertEqual(result['results'][0]['fractionN'], 0.25)
        self.assertIn('NOT_FULL_LIBRARY_QC', result['scope'])

    def test_invalid_checksum_never_publishes_a_raw_file(self):
        with patch.object(worker, 'open_url', return_value=io.BytesIO(b'x' * len(self.raw))):
            with self.assertRaisesRegex(ValueError, 'CHECKSUM_MISMATCH'):
                worker.download('lesson/manifest.json', ['SRR123456'], len(self.raw))
        self.assertEqual(list(Path('lesson/raw').iterdir()), [])

    def test_existing_partial_file_is_preserved(self):
        Path('lesson/raw').mkdir()
        partial = Path('lesson/raw/SRR123456_1.fastq.gz.part')
        partial.write_bytes(b'another active download')
        with self.assertRaises(FileExistsError):
            worker.download('lesson/manifest.json', ['SRR123456'], len(self.raw))
        self.assertEqual(partial.read_bytes(), b'another active download')

    def test_manifest_cannot_download_arbitrary_hosts_or_paths(self):
        for url in ['https://127.0.0.1/data.fastq.gz', 'https://ftp.sra.ebi.ac.uk/vol1/fastq/../../secret', 'http://ftp.sra.ebi.ac.uk/vol1/fastq/SRR123456_1.fastq.gz']:
            with self.assertRaisesRegex(ValueError, 'URL_DENIED'):
                worker.validate_file({**self.item, 'url': url})
        with self.assertRaisesRegex(ValueError, 'RELATIVE_WORKSPACE'):
            worker.workspace_path('../elsewhere')

    def test_inspection_only_fetches_metadata(self):
        row = {'run_accession': self.item['run'], 'fastq_ftp': self.item['url'].removeprefix('https://'),
               'fastq_bytes': str(self.item['bytes']), 'fastq_md5': self.item['md5']}
        with patch.object(worker, 'metadata', return_value=json.dumps([row]).encode()) as request:
            result = worker.inspect('airway', 'inspection')
        self.assertEqual(result['status'], 'METADATA_ONLY_NOT_DOWNLOADED')
        self.assertEqual(request.call_count, 1)
        self.assertIn('/ena/portal/api/filereport?', request.call_args.args[0])
        self.assertFalse(Path('inspection/raw').exists())


if __name__ == '__main__':
    unittest.main()
