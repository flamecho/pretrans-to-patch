"""Independent post-recycle verification; reads archived and recycled payloads."""
from __future__ import annotations
import _ptp_source_config_ff35f8a523 as _ptp_config
import gzip
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPORT = HERE.parent
WORK = Path(_ptp_config.value('input_58f4869804'))
CASE = Path(_ptp_config.value('input_000644c5f7'))

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def dump(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    receipts = load(HERE / 'recycle-receipts.json')
    assert receipts['status'] == 'RECYCLED_AND_VERIFIED'
    config = load(HERE / 'cleanup-manifest.json')
    checks = []
    for r in receipts['items']:
        target = Path(r['original_path'])
        assert target.parent == WORK and (not target.exists())
        source_record = next((v for v in config['targets'] if v['path'] == str(target)))
        expected = gzip.decompress(Path(source_record['file_listing']).read_bytes())
        assert hashlib.sha256(expected).hexdigest() == source_record['listing_sha256']
        payload = Path(r['payload'])
        assert payload.is_dir() and Path(r['metadata']).is_file()
        rows = []
        directories = 1
        for directory, subdirs, files in os.walk(payload, followlinks=False):
            directories += len(subdirs)
            for leaf in subdirs + files:
                p = Path(directory) / leaf
                assert not getattr(p.lstat(), 'st_file_attributes', 0) & 1024
            for name in files:
                p = Path(directory) / name
                rows.append([p.relative_to(payload).as_posix(), p.stat().st_size, sha(p)])
        rows.sort()
        actual = '\n'.join((json.dumps(row, ensure_ascii=False, separators=(',', ':')) for row in rows)).encode('utf-8')
        assert actual == expected, target
        assert directories == source_record['directories']
        checks.append({'original_path': str(target), 'metadata': r['metadata'], 'payload': str(payload), 'files': len(rows), 'bytes': sum((v[1] for v in rows)), 'full_relative_paths_sizes_and_sha256_identical': True})
        print('Verified recycled payload: ' + target.name, flush=True)
    for row in config['protected_hashes']:
        path = Path(row['path'])
        assert path.is_file() and path.stat().st_size == row['bytes'] and (sha(path) == row['sha256'])
    gate = load(HERE / 'archive-gate.json')
    for row in gate['files']:
        assert sha(row['path']) == row['sha256'], row['path']
    result = {'status': 'CLOSEOUT_COMPLETE', 'recorded_at': datetime.now(timezone(timedelta(hours=8))).isoformat(), 'user_accepted': True, 'version': '0.1.2', 'target': 'Vita3K / PCSG00745', 'recycled_target_count': len(checks), 'recycled_files': sum((v['files'] for v in checks)), 'recycled_bytes': sum((v['bytes'] for v in checks)), 'items': checks, 'permanent_deletion_used': False, 'recycle_bin_emptied': False, 'preexisting_bin_payloads_preserved': receipts['preexisting_bin_payloads_preserved'], 'quota_change': load(HERE / '回收站容量调整.json'), 'accepted_release_files_unchanged': True, 'preserved_release_and_input_hash_records': len(config['protected_hashes']), 'all_archived_content_hashes_verified': True, 'skill_case': str(CASE), 'private_reproduction_archive': str(HERE / '本作私有复现资料.zip'), 'live_installation_written': False, 'emulator_or_game_launched_by_agent': False, 'runtime_tested_by_agent': False, 'runtime_tested': False, 'retained_work_root': 'Original PKG link, work.bin, original analysis ELF, compiler, source code, durable JSON/logs/progress; no source restoration performed.', 'protected_original_extraction_directory': _ptp_config.value('input_01d07c6490')}
    dump(HERE / '清理回执_逐文件核验.json', result)
    dump(REPORT / '结项完成.json', result)
    for source in [HERE / 'cleanup-manifest.json', HERE / 'recycle-plan.json', HERE / 'recycle-receipts.json', HERE / '清理回执_逐文件核验.json', HERE / 'validation-results.json', HERE / '回收站容量调整.json', HERE / 'protected-files.json', Path(__file__)]:
        dest = CASE / ('sources/closeout/' if source.suffix == '.py' else 'closeout/') / source.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        assert sha(source) == sha(dest)
    for source in HERE.glob('*-recycled-file-list.jsonl.gz'):
        dest = CASE / 'closeout' / source.name
        shutil.copyfile(source, dest)
        assert sha(source) == sha(dest)
    manifest_path = CASE / 'archive-manifest.json'
    manifest = load(manifest_path)
    known = {r['relative_path'] for r in manifest['entries']}
    supplements = []
    for p in sorted(CASE.rglob('*')):
        if not p.is_file() or p == manifest_path or p.relative_to(CASE).as_posix() in known:
            continue
        supplements.append({'path': str(p), 'relative_path': p.relative_to(CASE).as_posix(), 'size': p.stat().st_size, 'sha256': sha(p)})
    dump(CASE / 'closeout-manifest.json', {'status': 'COMPLETE_OS_RECYCLE_VERIFIED', 'user_accepted': True, 'base_archive_manifest_sha256': sha(manifest_path), 'entries': supplements})
    for r in manifest['entries'] + supplements:
        assert sha(r['path']) == r['sha256']
    print(json.dumps({k: result[k] for k in ['status', 'recycled_target_count', 'recycled_files', 'recycled_bytes', 'permanent_deletion_used', 'accepted_release_files_unchanged']}, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
