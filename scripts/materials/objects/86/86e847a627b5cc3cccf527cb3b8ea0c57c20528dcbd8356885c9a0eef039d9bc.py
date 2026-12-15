"""Verify own skill additions/archives and freeze a title-only recycle manifest."""
import _ptp_source_config_a1a52ea8d4 as _ptp_config
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile
HERE = Path(__file__).resolve().parent
CASE = HERE.parent
SKILL = CASE.parents[2]
WORK = Path(_ptp_config.value('input_27d3ae85d4'))
DURABLE = Path(_ptp_config.value('input_35f10c15b7'))

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    assert WORK.is_dir()
    protected = json.loads((HERE / 'protected-inputs-and-releases.json').read_text('utf-8'))
    for row in protected['files']:
        path = Path(row['path'])
        assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256']
        assert path.stat().st_mtime_ns == row['last_write_ns']
    source = protected['source_game']
    assert Path(source['path']).stat().st_size == source['bytes']
    assert Path(source['path']).stat().st_mtime_ns == source['last_write_ns']
    commands = []
    test_command = [sys.executable, '-X', 'utf8', '-B', str(SKILL / 'scripts/test_frozen_soft_breaks.py')]
    validator = [_ptp_config.value('input_ad1907a918'), '-X', 'utf8', '-B', _ptp_config.value('input_7de4f63ada'), str(SKILL)]
    for command in [test_command, validator]:
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8')
        commands.append({'command': command, 'returncode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr})
        dump(HERE / 'validation-commands.json', commands)
        if result.returncode:
            raise RuntimeError(result.stderr or result.stdout)
    dump(HERE / 'validation-commands.json', commands)
    for path in (CASE / 'sources').rglob('*.py'):
        compile(path.read_text('utf-8-sig'), str(path), 'exec')
        relative = path.relative_to(CASE / 'sources')
        assert sha(path) == sha(WORK / relative)
    for path in [SKILL / 'references/takuyo-scr2-patch-workflow.md', SKILL / 'references/cases/sorayume-ns-20261205.md']:
        for destination in re.findall('\\[[^\\]]*\\]\\(([^)]+)\\)', path.read_text('utf-8')):
            target = destination.split('#', 1)[0]
            if target and '://' not in target:
                assert (path.parent / target).resolve().exists(), (path, target)
    routes = {'SKILL.md': ['references/takuyo-scr2-patch-workflow.md', 'references/cases/sorayume-ns-20261205.md'], 'references/reusable-assets.md': ['scripts/audit_frozen_soft_breaks.py', 'project-cases/sorayume-ns-20261205/'], 'references/soft-wrap-and-versioned-release.md': ['../scripts/audit_frozen_soft_breaks.py']}
    for name, needles in routes.items():
        text = (SKILL / name).read_text('utf-8')
        assert all((needle in text for needle in needles))
    forbidden = {'.xci', '.nca', '.nso', '.ips', '.sqlite', '.db', '.keys', '.otf', '.ttf', '.arc', '.bin', '.zip'}
    members = {}
    for path in sorted(CASE.rglob('*')):
        if not path.is_file() or 'closeout' in path.relative_to(CASE).parts:
            continue
        assert path.suffix.lower() not in forbidden and path.name not in ('main', 'main.flat')
        if path.suffix == '.png':
            assert path.stat().st_size < 2000000 and 'atlas' not in path.name.lower()
        name = str(path.relative_to(CASE)).replace('\\', '/')
        members[name] = {'bytes': path.stat().st_size, 'sha256': sha(path)}
    manifest_path = CASE / 'archive-manifest.json'
    assert not manifest_path.exists()
    dump(manifest_path, {'files': members, 'full_game_or_native_font_assets_embedded': False})
    for name, details in members.items():
        path = CASE / name
        assert sha(path) == details['sha256'] and path.stat().st_size == details['bytes']
    durable = json.loads((HERE / 'durable-audit.json').read_text('utf-8'))
    audit_path = Path(durable['path'])
    assert sha(audit_path) == durable['sha256']
    index_path = DURABLE / '完整文本与构建审计_成员清单.json'
    index = json.loads(index_path.read_text('utf-8'))
    assert index['archive_sha256'] == sha(audit_path)
    with zipfile.ZipFile(audit_path) as z:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        assert set(z.namelist()) == set(index['members'])
        for name, expected in index['members'].items():
            data = z.read(name)
            assert len(data) == expected['bytes'] and hashlib.sha256(data).hexdigest() == expected['sha256']
    corpus = json.loads((HERE / 'frozen-soft-break-audit.json').read_text('utf-8'))
    assert corpus['status'] == 'PASS' and corpus['counts']['records'] == 59469
    files, directories, groups = ({}, [], defaultdict(lambda: {'files': 0, 'bytes': 0}))
    assert WORK.resolve() == WORK
    for ancestor in [WORK] + list(WORK.parents):
        assert not ancestor.is_symlink() and (not ancestor.is_junction())
    for root, dirs, names in os.walk(WORK, followlinks=False):
        directory = Path(root)
        assert not directory.is_symlink() and (not directory.is_junction())
        directories.append(str(directory.relative_to(WORK)).replace('\\', '/'))
        for name in dirs:
            assert not (directory / name).is_symlink() and (not (directory / name).is_junction())
        for name in names:
            path = directory / name
            stat = path.stat()
            assert not path.is_symlink() and stat.st_nlink == 1, path
            relative = str(path.relative_to(WORK)).replace('\\', '/')
            files[relative] = {'bytes': stat.st_size, 'sha256': sha(path)}
            group = relative.split('/', 1)[0] if '/' in relative else '[root files]'
            groups[group]['files'] += 1
            groups[group]['bytes'] += stat.st_size
    inventory = {'root': str(WORK), 'files': files, 'directories': directories, 'file_count': len(files), 'directory_count_including_root': len(directories), 'bytes': sum((row['bytes'] for row in files.values())), 'groups': dict(groups), 'reparse_points': 0, 'hardlinked_files': 0}
    dump(HERE / 'workspace-inventory.json', inventory)
    gated_paths = [manifest_path, audit_path, index_path, HERE / 'frozen-soft-break-audit.json', HERE / 'validation-commands.json', SKILL / 'references/takuyo-scr2-patch-workflow.md', SKILL / 'references/cases/sorayume-ns-20261205.md', SKILL / 'scripts/audit_frozen_soft_breaks.py', SKILL / 'scripts/test_frozen_soft_breaks.py']
    gates = {'status': 'PASS', 'case_files': len(members), 'durable_members': len(index['members']), 'files': [{'path': str(p), 'sha256': sha(p)} for p in gated_paths]}
    dump(HERE / 'archive-validation.json', gates)
    cleanup = {'schema_version': 1, 'action': 'os_recycle_only', 'allowed_root': str(WORK), 'archive_gate': str(HERE / 'archive-validation.json'), 'workspace_inventory': str(HERE / 'workspace-inventory.json'), 'workspace_inventory_sha256': sha(HERE / 'workspace-inventory.json'), 'protected_record': str(HERE / 'protected-inputs-and-releases.json'), 'protected_record_sha256': sha(HERE / 'protected-inputs-and-releases.json'), 'targets': [{'path': str(WORK), 'files': len(files), 'directories': len(directories), 'bytes': inventory['bytes']}], 'user_authorization': str(HERE / 'acceptance.json'), 'no_permanent_delete': True, 'no_quota_change': True}
    dump(HERE / 'cleanup-manifest.json', cleanup)
    dump(HERE / 'progress-state.json', {'stop': False, 'phase': '技能验证、完整审计和逐文件工作区清单已通过；正在做回收站容量及只回收门禁，尚未执行回收'})
    print(json.dumps({'status': 'PASS', 'case_files': len(members), 'case_bytes': sum((r['bytes'] for r in members.values())), 'durable_members': len(index['members']), 'cleanup_files': len(files), 'cleanup_directories': len(directories), 'cleanup_bytes': inventory['bytes'], 'protected_files': len(protected['files'])}, ensure_ascii=False))
if __name__ == '__main__':
    main()
