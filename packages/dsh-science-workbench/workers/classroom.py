#!/usr/bin/env python3
"""Public raw-read lesson helper. No download occurs during metadata inspection.

inspect --case airway --out .science-lessons/airway
download --manifest .../manifest.json --runs SRR... SRR... --max-bytes N
qc --manifest .../manifest.json --runs SRR... --reads 50000
Full assay analysis uses the workbench's managed workflows, not this QC preview.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.parse
import urllib.request

CASES = {
    'airway': {'pmid': '24926665', 'geo': 'GSE52778', 'sra': 'SRP033351'},
    'pbmc': {'pmid': '28091601', 'geo': None, 'sra': 'SRP073767'},
    'dlpfc': {'pmid': '33558695', 'geo': 'GSE144136', 'sra': None},
    'atac': {'pmid': '24097267', 'geo': 'GSE47753', 'sra': None},
}
MAX_METADATA = 8 * 1024 * 1024
RUN = re.compile(r'(?:SRR|ERR|DRR)\d+\Z')
STUDY = re.compile(r'(?:SRP|ERP|DRP|PRJNA|PRJEB|PRJDB)\d+\Z')


def fail(message):
    raise ValueError('CLASSROOM_' + message)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        fail('REDIRECT_REQUIRES_SOURCE_RECHECK')


def open_url(url):
    return urllib.request.build_opener(NoRedirect).open(
        urllib.request.Request(url, headers={'User-Agent': 'Science-Workbench-Classroom/1'}), timeout=45)


def metadata(url):
    with open_url(url) as response:
        data = response.read(MAX_METADATA + 1)
    if len(data) > MAX_METADATA:
        fail('METADATA_LIMIT')
    return data


def workspace_path(value):
    path = Path(value)
    if path.is_absolute() or '..' in path.parts:
        fail('RELATIVE_WORKSPACE_PATH_REQUIRED')
    resolved = path.resolve()
    if not resolved.is_relative_to(Path.cwd().resolve()):
        fail('PATH_OUTSIDE_WORKSPACE')
    return resolved


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + '.new')
    with partial.open('x', encoding='utf8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    os.replace(partial, path)


def files_from_rows(rows):
    files = []
    if not isinstance(rows, list) or len(rows) > 10000:
        fail('INVALID_ARCHIVE_RESPONSE')
    for row in rows:
        run = row.get('run_accession', '')
        if not RUN.fullmatch(run):
            fail('INVALID_RUN_ACCESSION')
        urls = row.get('fastq_ftp', '').split(';') if row.get('fastq_ftp') else []
        hashes = row.get('fastq_md5', '').split(';') if row.get('fastq_md5') else []
        sizes = row.get('fastq_bytes', '').split(';') if row.get('fastq_bytes') else []
        if not (len(urls) == len(hashes) == len(sizes)):
            fail('MISSING_FILE_METADATA')
        for url, md5, size in zip(urls, hashes, sizes):
            item = {'run': run, 'url': 'https://' + url.removeprefix('https://'),
                    'md5': md5, 'bytes': int(size), 'name': url.rsplit('/', 1)[-1]}
            validate_file(item)
            files.append(item)
    if not files:
        fail('NO_ORIGINAL_FASTQ_FILES_FOUND')
    if len({item['name'] for item in files}) != len(files):
        fail('DUPLICATE_ARCHIVE_FILENAMES')
    return files


def validate_file(item):
    url = urllib.parse.urlparse(item.get('url', ''))
    run = item.get('run', '')
    if (url.scheme != 'https' or url.hostname != 'ftp.sra.ebi.ac.uk' or
            url.port not in (None, 443) or url.username or url.password or url.query or url.fragment or
            not url.path.startswith('/vol1/fastq/') or '..' in url.path.split('/')):
        fail('RAW_DATA_URL_DENIED')
    name = item.get('name', '')
    if (not RUN.fullmatch(run) or not re.fullmatch(re.escape(run) + r'(?:_\d+)?\.fastq\.gz', name) or
            name != url.path.rsplit('/', 1)[-1] or
            not re.fullmatch(r'[a-fA-F0-9]{32}', item.get('md5', '')) or
            type(item.get('bytes')) is not int or item['bytes'] <= 0):
        fail('INVALID_RAW_FILE_METADATA')


def inspect(case, out):
    source = CASES[case]
    study = source['sra']
    source_urls = ['https://pubmed.ncbi.nlm.nih.gov/' + source['pmid'] + '/']
    if not study:
        geo_url = 'https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?' + urllib.parse.urlencode(
            {'acc': source['geo'], 'targ': 'self', 'form': 'text', 'view': 'full'})
        record = metadata(geo_url).decode('utf8', errors='replace')
        hits = re.findall(r'\b(?:SRP|ERP|DRP)\d+\b', record)
        if not hits:
            hits = re.findall(r'\b(?:PRJNA|PRJEB|PRJDB)\d+\b', record)
        if len(set(hits)) != 1:
            fail('GEO_RAW_STUDY_UNRESOLVED_CHECK_AUTHORITATIVE_RECORD')
        study = hits[0]
        source_urls.append(geo_url)
    if not STUDY.fullmatch(study):
        fail('INVALID_STUDY_ACCESSION')
    url = 'https://www.ebi.ac.uk/ena/portal/api/filereport?' + urllib.parse.urlencode({
        'accession': study, 'result': 'read_run', 'format': 'json',
        'fields': 'run_accession,study_accession,sample_accession,sample_alias,sample_title,experiment_title,library_layout,library_strategy,fastq_ftp,fastq_md5,fastq_bytes'})
    rows = json.loads(metadata(url))
    files = files_from_rows(rows)
    directory = workspace_path(out)
    directory.mkdir(parents=True, exist_ok=True)
    manifest = {'schemaVersion': 'science-classroom-raw/1', 'case': case, 'study': study,
                'publication': source, 'sources': source_urls + [url], 'runs': rows, 'files': files,
                'totalBytesInArchive': sum(item['bytes'] for item in files),
                'selectedRuns': [], 'status': 'METADATA_ONLY_NOT_DOWNLOADED',
                'selectionRequired': 'Choose the named assay/sample libraries from verified metadata; never blindly download the mixed study.'}
    save(directory / 'manifest.json', manifest)
    return {'manifest': str((directory / 'manifest.json').relative_to(Path.cwd())),
            'runs': len(rows), 'files': len(files), 'totalBytesInArchive': manifest['totalBytesInArchive'],
            'status': manifest['status'], 'selectionRequired': manifest['selectionRequired']}


def load_manifest(path, runs):
    path = workspace_path(path)
    data = path.read_bytes()
    if len(data) > MAX_METADATA:
        fail('MANIFEST_LIMIT')
    manifest = json.loads(data)
    if manifest.get('schemaVersion') != 'science-classroom-raw/1' or manifest.get('case') not in CASES:
        fail('INVALID_MANIFEST')
    if not runs or any(not RUN.fullmatch(run) for run in runs) or len(set(runs)) != len(runs):
        fail('SELECTED_RUNS_REQUIRED')
    files = manifest.get('files', [])
    for item in files:
        validate_file(item)
    selected = [item for item in files if item['run'] in runs]
    if set(runs) != {item['run'] for item in selected}:
        fail('SELECTED_RUN_MISSING')
    return path, manifest, selected


def digest(path):
    md5 = hashlib.md5()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            md5.update(block)
    return md5.hexdigest()


def download(path, runs, max_bytes):
    manifest_path, manifest, selected = load_manifest(path, runs)
    total = sum(item['bytes'] for item in selected)
    if max_bytes <= 0 or total > max_bytes:
        fail('DOWNLOAD_BUDGET_EXCEEDED_BEFORE_TRANSFER')
    directory = manifest_path.parent / 'raw'
    if directory.is_symlink():
        fail('RAW_DIRECTORY_SYMLINK_DENIED')
    directory.mkdir(exist_ok=True)
    receipts = []
    for item in selected:
        target = directory / item['name']
        if target.is_symlink():
            fail('RAW_FILE_SYMLINK_DENIED')
        if target.exists():
            if target.stat().st_size != item['bytes'] or digest(target).lower() != item['md5'].lower():
                fail('EXISTING_RAW_FILE_CHECKSUM_MISMATCH')
            receipts.append({**item, 'path': str(target.relative_to(Path.cwd())), 'status': 'VERIFIED_REUSED'})
            continue
        partial = target.with_name(target.name + '.part')
        received = 0
        md5 = hashlib.md5()
        created_partial = False
        try:
            with partial.open('xb') as output:
                created_partial = True
                with open_url(item['url']) as response:
                    for chunk in iter(lambda: response.read(1024 * 1024), b''):
                        received += len(chunk)
                        if received > item['bytes']:
                            fail('RAW_FILE_EXCEEDS_DECLARED_SIZE')
                        md5.update(chunk)
                        output.write(chunk)
            if received != item['bytes'] or md5.hexdigest().lower() != item['md5'].lower():
                fail('RAW_FILE_CHECKSUM_MISMATCH')
            os.rename(partial, target)
        finally:
            if created_partial and partial.exists():
                partial.unlink()
        receipts.append({**item, 'path': str(target.relative_to(Path.cwd())), 'status': 'VERIFIED_DOWNLOADED'})
    result = {'schemaVersion': 'science-classroom-download/1', 'selectedRuns': runs,
              'bytes': total, 'files': receipts, 'status': 'RAW_DOWNLOAD_VERIFIED',
              'analysisStatus': 'NOT_RUN'}
    save(manifest_path.parent / 'download-receipt.json', result)
    return result


def qc(path, runs, reads):
    manifest_path, manifest, selected = load_manifest(path, runs)
    if not 1 <= reads <= 1000000:
        fail('QC_READ_LIMIT')
    results = []
    for item in selected:
        target = manifest_path.parent / 'raw' / item['name']
        if target.is_symlink() or not target.is_file() or not target.resolve().is_relative_to(Path.cwd().resolve()):
            fail('VERIFIED_RAW_FILE_REQUIRED')
        if target.stat().st_size != item['bytes'] or digest(target).lower() != item['md5'].lower():
            fail('RAW_FILE_CHECKSUM_MISMATCH')
        count = 0
        bases = 0
        n_bases = 0
        q_sum = 0
        lengths = []
        with gzip.open(target, 'rt', encoding='ascii') as stream:
            while count < reads:
                header = stream.readline().rstrip('\r\n')
                if not header:
                    break
                sequence = stream.readline().rstrip('\r\n')
                plus = stream.readline().rstrip('\r\n')
                quality = stream.readline().rstrip('\r\n')
                if not header.startswith('@') or not plus.startswith('+') or not sequence or len(sequence) != len(quality):
                    fail('INVALID_FASTQ_RECORD')
                scores = [ord(character) - 33 for character in quality]
                if min(scores) < 0 or max(scores) > 93:
                    fail('INVALID_PHRED33_QUALITY')
                count += 1
                bases += len(sequence)
                lengths.append(len(sequence))
                n_bases += sequence.upper().count('N')
                q_sum += sum(scores)
        if not count:
            fail('EMPTY_FASTQ')
        results.append({'file': item['name'], 'observedReads': count, 'observedBases': bases,
                        'readLengthMin': min(lengths), 'readLengthMax': max(lengths),
                        'fractionN': n_bases / bases, 'meanPhred33': q_sum / bases})
    result = {'scope': 'FIRST_READS_TEACHING_EXERCISE_NOT_FULL_LIBRARY_QC',
              'requestedReadsPerFile': reads, 'results': results,
              'limits': 'A prefix is not a random sample. These metrics do not establish mapping quality, barcode validity, duplicates, cell QC or assay-specific library quality.'}
    save(manifest_path.parent / 'qc-preview.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    inspect_parser = commands.add_parser('inspect')
    inspect_parser.add_argument('--case', choices=CASES, required=True)
    inspect_parser.add_argument('--out', required=True)
    download_parser = commands.add_parser('download')
    download_parser.add_argument('--manifest', required=True)
    download_parser.add_argument('--runs', nargs='+', required=True)
    download_parser.add_argument('--max-bytes', type=int, required=True)
    qc_parser = commands.add_parser('qc')
    qc_parser.add_argument('--manifest', required=True)
    qc_parser.add_argument('--runs', nargs='+', required=True)
    qc_parser.add_argument('--reads', type=int, default=50000)
    args = parser.parse_args()
    if args.command == 'inspect':
        result = inspect(args.case, args.out)
    elif args.command == 'download':
        result = download(args.manifest, args.runs, args.max_bytes)
    else:
        result = qc(args.manifest, args.runs, args.reads)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
