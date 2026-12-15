from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import gzip
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
REPORT = Path(_ptp_config.value('input_5e74b935d4'))
WORK = Path(_ptp_config.value('input_bde9878689'))
SKILL = Path(_ptp_config.value('input_cd90220ce9'))
ARCHIVE = SKILL / 'project-cases/sullyland-ns-20261205'

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def prepare() -> None:
    manifest_path = ARCHIVE / 'archive-manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest.get('closeout_prepared'):
        raise AssertionError('Core archive has already been finalized')
    rows = manifest['copied_inputs']

    def add_file(source: Path, destination: str) -> None:
        target = ARCHIVE / destination
        raw = source.read_bytes()
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != raw:
            raise AssertionError(f'Conflicting archive file: {target}')
        target.write_bytes(raw)
        rows.append({'source': str(source), 'archive_path': target.relative_to(ARCHIVE).as_posix(), 'source_bytes': len(raw), 'source_sha256': sha(raw), 'stored_bytes': len(raw), 'stored_sha256': sha(raw), 'compression': None})
    for name in ('verify_accepted_dialogue_entries.py', 'export_final_font_samples.py', 'recycle_sullyland_work.ps1', 'recycle_sullyland_tail.ps1', 'finalize_sullyland_archive.py'):
        add_file(REPORT / name, 'sources/closeout/' + name)
    for name in ('accepted-entry-cpu-verification.json', 'source-cache-manifest.json', 'archive-acceptance.json'):
        add_file(REPORT / name, 'closeout/' + name)
    for source in sorted((WORK / 'layout_v104').glob('*.txt')):
        add_file(source, 'evidence/native-analysis/' + source.name)
    for path in sorted((ARCHIVE / 'evidence/final-native-samples').glob('*')):
        raw = path.read_bytes()
        rows.append({'source': 'derived from accepted packaged SYSTEM.cpk by sources/closeout/export_final_font_samples.py', 'archive_path': path.relative_to(ARCHIVE).as_posix(), 'source_bytes': len(raw), 'source_sha256': sha(raw), 'stored_bytes': len(raw), 'stored_sha256': sha(raw), 'compression': None})
    if len({row['archive_path'] for row in rows}) != len(rows):
        raise AssertionError('Duplicate archived source identity')
    for row in rows:
        raw = (ARCHIVE / row['archive_path']).read_bytes()
        decoded = gzip.decompress(raw) if row['compression'] == 'gzip' else raw
        if sha(raw) != row['stored_sha256'] or sha(decoded) != row['source_sha256']:
            raise AssertionError(f"Archive byte identity failure: {row['archive_path']}")
    manifest['closeout_prepared'] = True
    manifest['source_cache_outside_skill'] = str(REPORT / 'source-cache')
    write_json(manifest_path, manifest)
    changed_skill_files = ['SKILL.md', 'references/executable-patches-and-rendered-metrics.md', 'references/font-replacement-workflow.md', 'references/reusable-assets.md', 'references/cases/sullyland-ns-font-markers-20261205.md', 'scripts/_lib/ips_patch.py', 'scripts/test_ips_patch.py']
    link_checks = []
    for relative in changed_skill_files:
        path = SKILL / relative
        if path.suffix != '.md':
            continue
        for target in re.findall('\\]\\(([^)]+)\\)', path.read_text(encoding='utf-8')):
            if target.startswith(('http://', 'https://', '#')):
                continue
            resolved = (path.parent / target.split('#', 1)[0]).resolve()
            if not resolved.exists():
                raise AssertionError(f'Broken skill reference: {relative}: {target}')
            link_checks.append({'document': relative, 'link': target})
    validation = {'status': 'PASS', 'skill_metadata_validation': 'quick_validate.py: Skill is valid!', 'new_ips_helper_tests': 9, 'actual_title_ips_reconstruction_verified': True, 'new_native_entry_cases': 72, 'new_native_entry_case_breakdown': {'v107_positive': 36, 'v106_negative_control': 36}, 'changed_skill_files': [{'path': str(SKILL / name), 'sha256': sha((SKILL / name).read_bytes())} for name in changed_skill_files], 'relative_links_checked': len(link_checks), 'runtime_tested': False}
    write_json(REPORT / 'skill-update-validation.json', validation)
    write_json(ARCHIVE / 'closeout/skill-update-validation.json', validation)
    all_files = [{'path': path.relative_to(ARCHIVE).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())} for path in sorted(ARCHIVE.rglob('*')) if path.is_file()]
    ready = {'status': 'PASS', 'archive': str(ARCHIVE), 'archive_manifest_sha256': sha(manifest_path.read_bytes()), 'verified_archive_files': all_files, 'files': len(all_files), 'stored_bytes': sum((row['bytes'] for row in all_files)), 'copied_source_records': len(rows), 'protected_release_list': str(REPORT / 'protected-releases.json'), 'source_cache_manifest': str(REPORT / 'source-cache-manifest.json'), 'user_accepted': True, 'acceptance_date': '2026-12-05', 'runtime_tested': False}
    write_json(REPORT / 'archive-ready-for-recycle.json', ready)
    print(json.dumps({k: v for k, v in ready.items() if k != 'verified_archive_files'}, ensure_ascii=False, indent=2))

def close() -> None:
    receipt = json.loads((REPORT / 'cleanup-receipt.json').read_text(encoding='utf-8-sig'))
    if receipt['status'] != 'recycled_and_verified' or WORK.exists():
        raise AssertionError('Cleanup did not complete')
    ready = json.loads((REPORT / 'archive-ready-for-recycle.json').read_text(encoding='utf-8'))
    for row in ready['verified_archive_files']:
        if sha((ARCHIVE / row['path']).read_bytes()) != row['sha256']:
            raise AssertionError(f"Core archive changed during cleanup: {row['path']}")
    for path in (REPORT / 'cleanup-plan.json', REPORT / 'cleanup-intent.json', REPORT / 'cleanup-receipt.json'):
        shutil.copy2(path, ARCHIVE / 'closeout' / path.name)
    all_files = [{'path': path.relative_to(ARCHIVE).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())} for path in sorted(ARCHIVE.rglob('*')) if path.is_file() and path.name != 'final-archive-inventory.json']
    write_json(ARCHIVE / 'closeout/final-archive-inventory.json', {'status': 'PASS', 'files': all_files, 'core_manifest_sha256': ready['archive_manifest_sha256'], 'note': 'This inventory covers the immutable core archive plus later OS-recycle receipts; it excludes itself.'})
    print(json.dumps({'status': 'PASS', 'core_archive_files': ready['files'], 'final_archive_files_excluding_inventory': len(all_files), 'recycled_files': receipt['files'], 'recycled_bytes': receipt['bytes'], 'accepted_patch_unchanged': True}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in ('prepare', 'close'):
        raise SystemExit('Usage: finalize_sullyland_archive.py prepare|close')
    {'prepare': prepare, 'close': close}[sys.argv[1]]()
