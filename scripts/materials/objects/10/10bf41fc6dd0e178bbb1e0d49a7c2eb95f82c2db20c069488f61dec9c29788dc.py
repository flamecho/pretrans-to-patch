"""Reconcile actual recycle payloads and retain an immutable closeout report."""
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
HERE = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_f50d061b47'))
CASE = SKILL / 'project-cases/beasts-princesses-ns-20261205'

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def record(path):
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)}

def checked_copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    assert not dst.exists(), dst
    shutil.copy2(src, dst)
    assert sha(src) == sha(dst)
    return record(dst)

def inventory(path):
    files = directories = size = 0
    for folder, dirs, names in os.walk(path, followlinks=False):
        directories += 1
        for name in dirs + names:
            p = Path(folder) / name
            st = p.lstat()
            assert not st.st_file_attributes & 1024, p
            if p.is_file():
                assert st.st_nlink == 1, p
                files += 1
                size += st.st_size
    return {'files': files, 'directories': directories, 'bytes': size}

def main():
    assert not (HERE / 'completed.json').exists(), 'Read completed closeout instead of replaying.'
    receipts = load(HERE / 'recycle-receipts.json')
    config = load(HERE / 'cleanup-manifest.json')
    assert receipts['status'] == 'RECYCLED_AND_VERIFIED' and receipts['target_count'] == 2
    assert receipts['no_permanent_delete'] and (not receipts['quota_changed'])
    for row in load(HERE / 'archive-gate.json')['files']:
        assert sha(row['path']) == row['sha256'], row['path']
    protected_after = []
    for row in config['protected_hashes']:
        p = Path(row['path'])
        assert p.stat().st_size == row['bytes'] and sha(p) == row['sha256'], p
        protected_after.append(record(p))
    for row in config['protected_inventory']:
        st = Path(row['path']).stat()
        assert st.st_size == row['bytes']
        assert st.st_mtime_ns // 100 + 621355968000000000 == row['last_write_ticks']
    save(HERE / 'protected_artifacts_after.json', protected_after)
    recovered = []
    for row in receipts['items']:
        assert not Path(row['original_path']).exists()
        raw = Path(row['metadata']).read_bytes()
        version, logical_bytes, filetime = struct.unpack_from('<3Q', raw)
        assert version in (1, 2)
        original = raw[28 if version == 2 else 24:].decode('utf-16-le').split('\x00', 1)[0]
        assert original == row['original_path']
        actual = inventory(row['payload'])
        assert actual == {k: row[k] for k in ('files', 'directories', 'bytes')}
        assert row['transfer_flags'] & 128
        recovered.append({**row, 'independent_payload_inventory': actual, 'metadata_original_path_matches': True, 'metadata_bytes': logical_bytes, 'metadata_filetime': filetime})
    prior = load(HERE / 'recycle-before-apply.json')['entries']
    prior_payloads = [Path(r['payload']) for r in prior if r['payload_exists']]
    assert all((p.exists() for p in prior_payloads))
    after = {'status': 'PASS', 'accepted_and_historical_releases_unchanged': True, 'shared_font_inputs_unchanged': True, 'original_current_locations_unchanged': True, 'archive_gate_rechecked': True, 'recycle_only': True, 'preexisting_payloads_still_present': len(prior_payloads), 'files': sum((r['files'] for r in recovered)), 'bytes': sum((r['bytes'] for r in recovered)), 'items': recovered, 'runtime_tested': False, 'user_accepted': True}
    save(HERE / 'postcleanup_verification.json', after)
    copies = []
    for name in ['archive_preparation.json', 'archive_verification.json', 'skill_regression_checks.json', 'source_and_compact_archive_manifest.json', 'additional_source_archive_manifest.json', 'durable_supplement_manifest.json', 'workspace_inventory.json', 'cleanup-manifest.json', 'recycle-plan.json', 'recycle-receipts.json', 'postcleanup_verification.json', 'original_input_disposition.json', 'protected_artifacts_after.json']:
        copies.append(checked_copy(HERE / name, CASE / 'closeout' / name))
    for name in ['archive_case.py', 'verify_archive.py', 'prepare_cleanup.py', 'run_skill_checks.py', 'recycle_workspace.ps1', 'recycle_only_native.cs', 'finalize_closeout.py']:
        copies.append(checked_copy(HERE / name, CASE / 'sources/closeout' / name))
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    release = load(HERE / '用户验收与成品保护.json')
    report = f"# 猛獣たちとお姫様：验收归档及清理完成\n\n完成时间：{stamp}。用户已验收；本任务未启动游戏、模拟器或实机，`runtime_tested: false`。\n\n## 成品保护\n\n- 补丁：`{release['archive']}`\n- 大小：{release['archive_bytes']:,} 字节。\n- SHA-256：`{release['archive_sha256']}{_ptp_config.value('input_65ff31607a')}{SKILL / 'SKILL.md'}{_ptp_config.value('text_data_a894c21d2d')}{len(prior_payloads)}{_ptp_config.value('text_data_9257559c4a')}"
    (HERE / '结项报告.md').write_text(report, encoding='utf-8')
    copies.append(checked_copy(HERE / '结项报告.md', CASE / 'closeout/结项报告.md'))
    save(HERE / 'closeout_archive_manifest.json', copies)
    all_case = [record(p) for p in sorted(CASE.rglob('*')) if p.is_file() and p.name != 'archive_manifest.json']
    save(CASE / 'archive_manifest.json', {'status': 'PASS', 'files': all_case, 'excludes_manifest_itself': True, 'recycle_verified': True, 'release_modified': False})
    for r in load(CASE / 'archive_manifest.json')['files']:
        assert sha(r['path']) == r['sha256']
    completed = {'status': 'COMPLETE', 'accepted_patch': release['archive'], 'accepted_patch_sha256': release['archive_sha256'], 'release_modified': False, 'case_archive_files': len(all_case), 'durable_compressed_audits': 171, 'recycled_roots': [r['original_path'] for r in recovered], 'recycled_files': after['files'], 'recycled_bytes': after['bytes'], 'report': str(HERE / '结项报告.md'), 'runtime_tested': False, 'time': stamp}
    save(HERE / 'completed.json', completed)
    for p in (HERE / '进度.md', Path(_ptp_config.value('input_6ae78e7256'))):
        with p.open('a', encoding='utf-8') as f:
            f.write(f"\n- {stamp}{_ptp_config.value('text_data_357d00733c')}{HERE / '结项报告.md'}。\n")
    print(json.dumps(completed, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
