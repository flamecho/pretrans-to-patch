"""Verify recycle payload hashes, retained releases, skill archives and links."""
import _ptp_source_config_2d6f900037 as _ptp_config
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import zipfile
ROOT = Path(_ptp_config.value('input_533b78d63e'))
CLOSE = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_108dec8c8e'))
CASE = SKILL / 'project-cases/yamiiro-ns-20261206'

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    config = json.loads((CLOSE / 'cleanup-manifest.json').read_text('utf-8-sig'))
    receipts = json.loads((CLOSE / 'recycle-receipts.json').read_text('utf-8-sig'))
    assert receipts['status'] == 'RECYCLED_AND_VERIFIED'
    assert receipts['no_permanent_delete'] and (not receipts['quota_changed'])
    by_original = {row['original_path']: row for row in receipts['items']}
    assert len(by_original) == len(config['targets']) == 16
    verified_count = verified_bytes = 0
    with gzip.open(CLOSE / '待回收文件逐项清单.jsonl.gz', 'rt', encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            receipt = by_original[row['target']]
            original = Path(row['target']) / row['path']
            recycled = Path(receipt['payload']) / row['path']
            assert not original.exists()
            assert recycled.stat().st_size == row['bytes']
            assert sha(recycled) == row['sha256'], str(recycled)
            verified_count += 1
            verified_bytes += row['bytes']
    assert verified_count == int(receipts['files']) == 712
    assert verified_bytes == int(receipts['bytes'])
    for target in config['targets']:
        assert not Path(target['path']).exists()
    for row in config['protected_hashes']:
        assert sha(Path(row['path'])) == row['sha256'], row['path']
    before = json.loads((CLOSE / 'recycle-before-apply.json').read_text('utf-8-sig'))
    previous_payloads = [row for row in before['entries'] if row['payload_exists']]
    assert all((Path(row['payload']).exists() for row in previous_payloads))
    archive_manifest = json.loads((CASE / 'archive_manifest.json').read_text('utf-8'))
    for row in archive_manifest['files']:
        assert sha(CASE / row['path']) == row['sha256']
    durable = json.loads((CLOSE / '完整审计归档索引.json').read_text('utf-8'))
    assert sha(Path(durable['path'])) == durable['sha256']
    with zipfile.ZipFile(durable['path']) as archive:
        assert archive.testzip() is None
        for row in durable['members']:
            assert hashlib.sha256(archive.read(row['member'])).hexdigest() == row['sha256']
    changed_markdown = [SKILL / 'SKILL.md', SKILL / 'references/native-font-regression-and-sparse-fill.md', SKILL / 'references/cases/yamiiro-ns-20261206.md', SKILL / 'references/font-replacement-workflow.md', SKILL / 'references/reusable-assets.md']
    local_links = 0
    for path in changed_markdown:
        for match in re.finditer('\\[[^\\]]*\\]\\(([^)]+)\\)', path.read_text('utf-8')):
            target = match[1].split('#', 1)[0].strip('<>')
            if not target or '://' in target or target.startswith('/'):
                continue
            assert (path.parent / target).resolve().exists(), (str(path), target)
            local_links += 1
    spec = importlib.util.spec_from_file_location('final_zip_audit', SKILL / 'scripts/verify_patch_zip.py')
    auditor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(auditor)
    acceptance = json.loads((CLOSE / '用户验收记录.json').read_text('utf-8'))
    release = acceptance['accepted_release']
    zip_result = auditor.verify(release['path'], 'patch_manifest.json', ['atmosphere/'])
    assert sha(Path(release['path'])) == release['sha256']
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    result = {'status': 'PASS', 'verified_at': stamp, 'recycled_targets': len(by_original), 'recycled_files': verified_count, 'recycled_bytes': verified_bytes, 'all_recycle_payload_file_hashes_match': True, 'no_permanent_delete': True, 'recycle_quota_changed': False, 'preexisting_recycle_payloads_preserved': len(previous_payloads), 'protected_file_hashes_verified': len(config['protected_hashes']), 'accepted_release_and_installed_payloads_unchanged': True, 'skill_archived_source_evidence_files': len(archive_manifest['files']), 'full_audit_members_verified': len(durable['members']), 'local_markdown_links_verified': local_links, 'portable_helper_synthetic_tests': 7, 'portable_helper_real_atlas_tests': 65, 'skill_structure_validation': json.loads((CLOSE / '技能结构校验.json').read_text('utf-8')), 'accepted_zip_recheck': zip_result, 'runtime_tested_by_builder': False, 'user_accepted': True}
    write_json(CLOSE / '清理后核验.json', result)
    relocated = [{'historical_source': row['source'], 'archived_copy': str(CASE / row['path']), 'sha256': row['sha256']} for row in archive_manifest['files']]
    write_json(CLOSE / '归档路径迁移索引.json', {'files': relocated, 'large_generated_payloads': 'Temporary binary stages/readbacks/backups are in the Recycle Bin with receipts. Current accepted files remain in Eden and the protected final ZIP.', 'full_text_and_ledger_archive': durable['path'], 'full_text_archive_index': str(CLOSE / '完整审计归档索引.json')})
    entry = f"\n- {stamp}{_ptp_config.value('text_data_785bf4c2db')}{len(durable['members'])}项另存项目ZIP。16批/{verified_count}文件/{verified_bytes}{_ptp_config.value('text_data_dc436d99ce')}{CLOSE / '清理后核验.json'}`。\n"
    for path in (CLOSE / '进度.md', CLOSE.parent / '黑屏修复台账.md', Path(_ptp_config.value('input_1b6426c6ba'))):
        with path.open('a', encoding='utf-8') as target:
            target.write(entry)
    summary = f"{_ptp_config.value('text_data_4bf6385b9b')}{release['path']}`\n- SHA-256：`{release['sha256']}{_ptp_config.value('text_data_98d02e7f00')}{CASE}`，216项源码与紧凑证据；不包含游戏本体、main/NSO、密钥、SQLite、完整字图/字体或发布ZIP。\n- 完整文字审计：`{durable['path']}{_ptp_config.value('text_data_0b32e8d342')}{verified_count}文件、{verified_bytes:,}字节（约{verified_bytes / 1024 ** 3:.2f}{_ptp_config.value('text_data_59ea03e221')}"
    (CLOSE / '结项说明.md').write_text(summary, encoding='utf-8')
    for path in (CLOSE.parent / 'B版旧字体补字_交付记录_20261206.md',):
        with path.open('a', encoding='utf-8') as target:
            target.write(f"\n\n## 2026-12-06 用户验收及归档\n\n用户已验收，已安装成品保持。临时工作目录已回收；源码/证据的新路径见`{CLOSE / '归档路径迁移索引.json'}`，结项说明见`{CLOSE / '结项说明.md'}`。\n")
    source_files = [CLOSE / name for name in ('archive_and_plan.py', 'post_cleanup_verify.py', 'recycle_workspace.ps1', 'recycle_only_native.cs')]
    closeout_files = [CLOSE / name for name in ('用户验收记录.json', '受保护成品与历史包.json', '回收工具来源.json', 'cleanup-manifest.json', 'recycle-plan.json', 'recycle-receipts.json', '清理后核验.json', '通用工具真实字库验证.json', '技能结构校验.json', '待回收文件逐项清单.jsonl.gz', '结项说明.md')]
    closure = []
    for source in source_files + closeout_files:
        sub = 'sources/closeout' if source in source_files else 'closeout'
        target = CASE / sub / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert sha(target) == sha(source), f'Existing case file drift: {target}'
        else:
            shutil.copy2(source, target)
        assert sha(target) == sha(source)
        closure.append({'path': target.relative_to(CASE).as_posix(), 'sha256': sha(target), 'bytes': target.stat().st_size})
    generated = CASE / 'reproduction-map.json'
    closure.append({'path': generated.relative_to(CASE).as_posix(), 'sha256': sha(generated), 'bytes': generated.stat().st_size})
    skill_files = [str(path.relative_to(SKILL)).replace('\\', '/') for path in changed_markdown]
    skill_files += ['scripts/verify_sparse_raster_patch.py', 'scripts/test_sparse_raster_patch.py']
    write_json(CASE / 'closeout-manifest.json', {'status': 'PASS', 'case_files': closure, 'skill_files': [{'path': name, 'sha256': sha(SKILL / name)} for name in skill_files]})
    for row in closure:
        assert sha(CASE / row['path']) == row['sha256']
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
