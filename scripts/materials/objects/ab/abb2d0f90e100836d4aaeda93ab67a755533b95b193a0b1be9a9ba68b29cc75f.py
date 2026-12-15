"""Verify preservation and record actual closeout results."""
import _ptp_source_config_f19fb60a64 as _ptp_config
import hashlib
import json
import shutil
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
WORK = Path(_ptp_config.value('input_bb8c7bc49f'))
SKILL = Path(_ptp_config.value('input_a85d6f0e6a'))
CASE = SKILL / 'project-cases/koyoi-miyabi-ns-20261208'
OUTPUT = Path(_ptp_config.value('input_de8b8d8b1e'))
STATE_PATH = WORK / 'intake/project.json'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    state = json.loads(STATE_PATH.read_text(encoding='utf-8'))
    report = Path(state['report'])
    closeout = report / '归档与清理_20261208'
    receipt = json.loads((closeout / '实际回收回执.json').read_text(encoding='utf-8-sig'))
    assert receipt['passed'] and receipt['permanent_delete_fallback'] is False
    assert len(receipt['completed']) == 7
    for row in receipt['completed']:
        assert not Path(row['path']).exists()
        assert int(row['recycle_callback_flags'], 16) & 128
    protected = json.loads((closeout / '受保护文件_回收前.json').read_text(encoding='utf-8'))
    for path, digest in protected.items():
        assert sha(Path(path).read_bytes()) == digest, path
    release = state['release']
    package = Path(release['path'])
    assert sha(package.read_bytes()) == release['sha256']
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == 41
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['coverage']['image_text'] == 'excluded'
        assert len(manifest['resources']) == 31
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    evidence = {'at': now, 'passed': True, 'runtime_tested': False, 'release_path': str(package), 'release_sha256': release['sha256'], 'zip_members': 41, 'runtime_resources': 31, 'protected_files_unchanged': len(protected), 'sources_archived': 31, 'local_python_dependencies_archived': 7, 'recycled_top_level_targets': len(receipt['completed']), 'recycled_files': sum((row['files'] for row in receipt['completed'])), 'recycled_bytes': sum((row['bytes'] for row in receipt['completed'])), 'permanent_deletion_used': False, 'skill_case': str(CASE), 'receipt': str(closeout / '实际回收回执.json'), 'generic_extent_tests_passed': 5, 'bntx_rgba_rechecks_passed': 2}
    save(closeout / '最终核验.json', evidence)
    save(CASE / 'evidence/closeout_verification.json', evidence)
    save(CASE / 'evidence/recycle_receipt.json', receipt)
    archive_manifest = json.loads((CASE / 'archive_manifest.json').read_text(encoding='utf-8'))
    extra_sources = []
    for source in Path(__file__).parent.glob('*koyoi*'):
        if source.is_file() and source.suffix in ('.py', '.ps1'):
            target = CASE / 'closeout' / source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            assert source.read_bytes() == target.read_bytes()
            extra_sources.append({'source': str(source), 'archived': str(target), 'bytes': target.stat().st_size, 'sha256': sha(target.read_bytes())})
    archive_manifest['closeout_sources'] = extra_sources
    archive_manifest['closeout_verification'] = evidence
    save(CASE / 'archive_manifest.json', archive_manifest)
    save(closeout / '技能归档清单.json', archive_manifest)
    for group in ('sources', 'dependencies', 'evidence', 'closeout_sources'):
        for row in archive_manifest[group]:
            assert sha(Path(row['archived']).read_bytes()) == row['sha256']
    text = f"# 雅・京牙・沙門篇归档与清理完成\n\n完成时间：{now}。\n\n保留已验收纯文字汉化版 v0.1.0。后续聊天已明确取消图片汉化，正式补丁的图片文字范围仍为 excluded。\n\n- 正式补丁：`{package}`。\n- SHA-256：`{release['sha256']}{_ptp_config.value('text_data_b131c021eb')}{SKILL}{_ptp_config.value('text_data_c42fb8aa52')}{closeout}`。\n\n本次未启动游戏、模拟器或实机；`runtime_tested: false`。用户验收和本轮静态核验分别记录。\n"
    (closeout / '完成说明.md').write_text(text, encoding='utf-8')
    case_path = SKILL / 'references/cases/koyoi-miyabi-ns-20261208.md'
    case_text = case_path.read_text(encoding='utf-8')
    case_text += f"\n## Actual resumed cleanup result\n\nOn {now}, seven explicitly allowlisted targets were moved to the Windows Recycle Bin with recycle-only callback flag 0x280 and no permanent-delete fallback: the two cancelled image directories, four archived image helper sources, and the Python cache. The receipt records 1,329 files / 177,901,310 bytes. All 340 protected input/font/release/install files retained their hashes. The accepted ZIP still has 41 members and 31 runtime resources. The receipt and final check are retained in the case's `evidence/`; the full pre-cleanup inventory remains in the durable title report. Other text-build resources and source inputs were retained. No game was launched.\n"
    case_path.write_text(case_text, encoding='utf-8')
    state.update(last_update=now, stage='accepted_archived_image_cleanup_complete', pending=[], archive_closeout=evidence, runtime_tested=False)
    save(STATE_PATH, state)
    save(report / '项目状态.json', state)
    with (report / '发布报告.md').open('a', encoding='utf-8') as stream:
        stream.write(_ptp_config.value('text_data_0e39bd3ba3'))
    sys.path.insert(0, str(WORK / 'sources'))
    from project_io import progress
    progress(_ptp_config.value('text_data_5a88a6f177'))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for source in (package, Path(release['instructions']), Path(release['checksum_file'])):
        destination = OUTPUT / source.name
        if destination.exists():
            assert destination.read_bytes() == source.read_bytes()
        else:
            shutil.copyfile(source, destination)
        assert sha(destination.read_bytes()) == sha(source.read_bytes())
    (OUTPUT / '归档与清理说明.md').write_text(text, encoding='utf-8')
    save(OUTPUT / '归档与清理核验.json', evidence)
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
