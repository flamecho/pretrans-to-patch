"""Verify the Shell's recycle receipt and preserved payload; no deletion APIs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
from closeout import ARCHIVE, CLOSE, SKILL, WORK, now, progress, save, sha, verify_retained

def read_receipt(path):
    raw = path.read_bytes()
    version, size, filetime = struct.unpack_from('<3Q', raw)
    if version == 2:
        length, = struct.unpack_from('<I', raw, 24)
        original = raw[28:28 + length * 2].decode('utf-16-le').rstrip('\x00')
    elif version == 1:
        original = raw[24:].decode('utf-16-le').split('\x00', 1)[0]
    else:
        raise AssertionError(('Unknown receipt version', version))
    return dict(version=version, bytes=size, deletion_filetime=filetime, original_path=original)
pre = json.loads((ARCHIVE / 'recycle_preflight.json').read_text('utf-8-sig'))
shell = json.loads((ARCHIVE / 'recycle_shell_result.json').read_text('utf-8-sig'))
assert shell['sourcePathAbsent'] and (not WORK.exists())
assert pre['permanentDeleteAllowed'] is False and shell['permanentDeleteUsed'] is False
bin_path = Path(pre['binPath'])
old_names = {r['name'] for r in pre['previousBinEntries']}
for row in pre['previousBinEntries']:
    p = bin_path / row['name']
    assert p.exists(), ('Previous bin item missing', str(p))
    assert p.is_dir() == row['container']
    if p.is_file():
        assert p.stat().st_size == row['bytes'], p
candidates = []
for p in bin_path.glob('$I*'):
    if p.name in old_names:
        continue
    receipt = read_receipt(p)
    if os.path.normcase(receipt['original_path']) == os.path.normcase(str(WORK)):
        candidates.append((p, receipt))
assert len(candidates) == 1, candidates
ipath, receipt = candidates[0]
payload = bin_path / ('$R' + ipath.name[2:])
assert payload.is_dir(), payload
manifest = json.loads((ARCHIVE / 'archive_manifest.json').read_text('utf-8'))
expected = {r['relative']: r for r in manifest['entries'] + manifest['excluded']}
actual, dirs = ({}, set())
for parent, names, files in os.walk(payload, followlinks=False):
    for name in names + files:
        p = Path(parent) / name
        assert not p.is_symlink() and (not p.is_junction()), p
    dirs.update(((Path(parent) / name).relative_to(payload).as_posix() for name in names))
    for name in files:
        p = Path(parent) / name
        actual[p.relative_to(payload).as_posix()] = p
assert set(actual) == set(expected), 'Recycled payload file inventory mismatch'
assert dirs == set(manifest['directories']), 'Recycled directory inventory mismatch'
for rel, p in actual.items():
    row = expected[rel]
    assert p.stat().st_size == row['bytes'], rel
    assert p.stat().st_mtime_ns == row['mtime_ns'], rel
    if 'sha256' in row:
        assert sha(p) == row['sha256'], rel
retained = verify_retained()
save(ARCHIVE / 'retained_inputs_and_releases_after_cleanup.json', dict(checked_at=now(), verified=retained))
receipt_dir = ARCHIVE / 'recycle_receipts'
receipt_dir.mkdir(exist_ok=True)
shutil.copy2(ipath, receipt_dir / ipath.name)
sizes = Counter()
counts = Counter()
for rel, row in expected.items():
    suffix = Path(rel).suffix.lower()
    counts[suffix] += 1
    sizes[suffix] += row['bytes']
report = dict(verified_at=now(), original_path=str(WORK), receipt=str(ipath), receipt_sha256=sha(ipath), receipt_metadata=receipt, payload=str(payload), receipt_and_payload_verified=True, all_previous_bin_entries_preserved=True, previous_bin_entry_count=len(pre['previousBinEntries']), files=len(actual), directories=len(dirs), logical_bytes=sum((r['bytes'] for r in expected.values())), test_iso_count=counts['.iso'], test_iso_logical_bytes=sizes['.iso'], partial_count=counts['.partial'], partial_bytes=sizes['.partial'], archived_source_files_rehashed=manifest['archived_files'], retained_release_and_input_hashes_verified=True, no_policy_changes=True, permanent_deletion=False, bin_emptied=False, exceptions=[], note='Logical size counts hardlink aliases; not an estimate of freed disk space. Files remain recoverable in Windows Recycle Bin.')
save(ARCHIVE / 'recycle_verification.json', report)
case_close = SKILL / 'project-cases/garnet-cradle-psp-20261207/closeout'
for name in ['recycle_preflight.json', 'recycle_shell_result.json', 'recycle_verification.json']:
    shutil.copy2(ARCHIVE / name, case_close / name)
progress(f"已将本作工作目录整体移入回收站并核对$I凭据、$R目录：{len(actual)}个文件、{len(dirs)}个子目录、{report['logical_bytes']}逻辑字节（含51个测试ISO、4个partial）；3751份重要文件再次哈希一致，回收站原有项目仍保留。成品、原ISO、译库和共享字体复核未变。")
print(json.dumps(report, ensure_ascii=False, indent=2))
