"""Preserve reusable PSV work before a separately authorized Recycle Bin move.

This script only reads the old project. Identical retained files share one ZIP
blob; every original relative path, size and SHA-256 remains in the manifest.
"""
from __future__ import annotations
import _ptp_source_config_54717ae2da as _ptp_config
import hashlib
import json
import zipfile
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OLD = Path(_ptp_config.value('input_91ffd37660'))
SDK_OUT = Path(_ptp_config.value('input_4d646da88e'))
SOURCE_OUT = ROOT / 'reference_psv' / 'psv_sources_evidence_20261208.zip'
TEXT_EXT = {'.py', '.c', '.h', '.cpp', '.cs', '.ps1', '.md', '.json', '.txt', '.java', '.inc', '.xml'}

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(2 ** 20), b''):
            h.update(chunk)
    return h.hexdigest()

def retained(p: Path) -> str | None:
    rel = p.relative_to(OLD)
    top = rel.parts[0]
    if top == 'toolchain':
        return 'sdk' if p.suffix.lower() in TEXT_EXT else None
    if '__pycache__' in rel.parts or p.suffix.lower() == '.pyc':
        return None
    if top in {'evidence', 'ghidra', 'toolchain-bootstrap'}:
        return 'reference'
    if top in {'src', 'tests'} and p.suffix.lower() in TEXT_EXT | {'.png'}:
        return 'reference'
    if len(rel.parts) == 1 and p.suffix.lower() in TEXT_EXT:
        return 'reference'
    return None

def write_archive(path: Path, rows: list[dict]) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f'Refusing to overwrite archive: {path}')
    seen: set[str] = set()
    manifest = {'schema': 1, 'source_root': str(OLD), 'files': rows, 'r83_status': 'unverified candidate; not compiled or run', 'runtime_tested': False, 'mode': 'deduplicated SHA-256 blobs'}
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        for i, row in enumerate(rows):
            if row['sha256'] not in seen:
                z.write(OLD / row['path'], 'blobs/' + row['sha256'])
                seen.add(row['sha256'])
            if i and i % 1000 == 0:
                print(f'{path.name}: {i}/{len(rows)}', flush=True)
        z.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError('ZIP CRC failed')
        for sha in seen:
            h = hashlib.sha256()
            with z.open('blobs/' + sha) as f:
                for chunk in iter(lambda: f.read(2 ** 20), b''):
                    h.update(chunk)
            if h.hexdigest() != sha:
                raise ValueError('Archive readback SHA mismatch: ' + sha)
        assert json.loads(z.read('manifest.json'))['files'] == rows
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest(path), 'files': len(rows), 'source_bytes': sum((r['bytes'] for r in rows)), 'unique_blobs': len(seen), 'all_members_hash_verified': True}

def main() -> None:
    if OLD.resolve().parent != Path(_ptp_config.value('input_a7d31222e9')).resolve():
        raise ValueError('Unexpected old project root')
    inventory = []
    groups: dict[str, list[dict]] = {'reference': [], 'sdk': []}
    for p in sorted(OLD.rglob('*')):
        if p.is_symlink() or p.is_junction():
            raise ValueError('Refusing linked path: ' + str(p))
        if not p.is_file():
            continue
        keep = retained(p)
        row = {'path': p.relative_to(OLD).as_posix(), 'bytes': p.stat().st_size, 'mtime_ns': p.stat().st_mtime_ns, 'disposition': keep or 'recycle_only'}
        if keep:
            row['sha256'] = digest(p)
            groups[keep].append(row.copy())
        inventory.append(row)
    evidence = ROOT / 'evidence'
    (evidence / 'psv-cleanup-inventory.json').write_text(json.dumps({'source_root': str(OLD), 'files': inventory, 'file_count': len(inventory), 'bytes': sum((r['bytes'] for r in inventory)), 'top_level_files': dict(Counter((r['path'].split('/')[0] for r in inventory)))}, ensure_ascii=False, indent=2), encoding='utf-8')
    results = [write_archive(SOURCE_OUT, groups['reference']), write_archive(SDK_OUT, groups['sdk'])]
    report = {'created_at': datetime.now(timezone(timedelta(hours=8))).isoformat(), 'old_workspace': str(OLD), 'new_workspace': str(ROOT), 'archives': results, 'recycle_performed': False, 'excluded_generated': ['build/', 'converted_media_r14/', 'prepared_media_r14/', 'tests/*.exe, *.dll, *.mp4, *.o', '__pycache__/'], 'r83_status': 'unverified candidate, retained without promoting validation status'}
    (evidence / 'psv-archive-validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=True, indent=2), flush=True)
if __name__ == '__main__':
    main()
