"""Historical scoped closeout helper, retained as audit evidence.

The task workspace has since been recycled. Do not rerun inventory() or the
historical archive/recycle steps; consult the final closeout report instead.
Importing sha/save/record does not rerun inventory. This is not a generic tool.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import Counter
import hashlib
import json
import os
import stat
ROOT = Path(_ptp_config.value('input_4d705c793f'))
WORK = ROOT / _ptp_config.value('input_0992061d37')
SKILL = Path(_ptp_config.value('input_a671c3605b'))
DURABLE = ROOT / '解析报告/PeriodCube_PSV_字体修订_20261203'
CLOSE = DURABLE / '收尾记录'
CLOSE.mkdir(exist_ok=True)

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def record(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S +08:00')
    note = f'\n\n### {stamp} · Period Cube PSV 已验收归档清理\n{text}\n'
    for path in (CLOSE / '进度.md', ROOT.parent / 'BBBBB/还没做/任务进度记录.md'):
        with path.open('a', encoding='utf-8') as output:
            output.write(note)
    print(text, flush=True)

def inventory():
    release = json.loads((WORK / 'release_v1_0_1.json').read_text(encoding='utf-8'))
    assert sha(release['archive']) == release['sha256']
    intake = json.loads((WORK / 'intake.json').read_text(encoding='utf-8'))
    input_exists = Path(intake['input_patch']).is_file()
    if input_exists:
        assert sha(intake['input_patch']) == intake['input_patch_sha256']
    original = Path(intake['source_game_pkg'])
    assert original.is_file() and original.stat().st_size == 2871288048
    files = []
    directories = []
    for directory, subdirs, filenames in os.walk(WORK, followlinks=False):
        path = Path(directory)
        for name in subdirs + filenames:
            item = path / name
            attrs = item.lstat()
            assert not attrs.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, item
        directories.extend((str((path / name).relative_to(WORK)) for name in subdirs))
        for name in filenames:
            item = path / name
            files.append(dict(path=item.relative_to(WORK).as_posix(), size=item.stat().st_size))
    counts = Counter()
    sizes = Counter()
    for item in files:
        group = item['path'].split('/')[0] if '/' in item['path'] else '(工作区根目录)'
        counts[group] += 1
        sizes[group] += item['size']
    report = dict(workspace=str(WORK.resolve()), files=len(files), directories=len(directories), bytes=sum((item['size'] for item in files)), groups=[dict(name=k, files=counts[k], bytes=sizes[k]) for k in sorted(counts)], files_inventory=files, release=release, protected=dict(original_pkg=str(original), original_pkg_bytes=original.stat().st_size, input_patch=intake['input_patch'], input_patch_sha256=intake['input_patch_sha256'], input_patch_at_historical_path=input_exists, accepted_patch=release['archive'], accepted_patch_sha256=release['sha256'], shared_fonts=str(ROOT / '_shared/fonts'), source_extraction_read_only=str(ROOT / '提取结果')), user_accepted=True, user_acceptance_recorded_at='2026-12-03', runtime_tested_by_agent=False, cleanup_authorized=True, action='archive reusable material first, then OS Recycle Bin only')
    save(CLOSE / '清理前清单.json', report)
    baseline_status = '旧v1.0.0当前hash吻合' if input_exists else '旧v1.0.0不在历史路径，按用户管理状态记录，不搜索或恢复'
    record(f"用户已验收并授权归档/清理。确认成品SHA={release['sha256']}；{baseline_status}。当前任务工作区{len(files)}文件、{report['bytes']:,}字节；将先保存通用工具、题目专属证据与脚本，再仅回收此精确工作区。共享字体、原游戏、原译库/提取结果、已验收补丁均保留。")
    print(json.dumps({k: v for k, v in report.items() if k not in ('files_inventory', 'release', 'protected')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    inventory()
