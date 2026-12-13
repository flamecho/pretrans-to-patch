"""Preserve accepted quote-repair evidence and plan one explicitly authorized recycle target."""
import _ptp_source_config_0ac724754d as _ptp_config
import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT = Path(_ptp_config.value('input_bac4ef167d'))
REPORT = Path(_ptp_config.value('input_917da96240'))
ARCHIVE = REPORT / '验收归档_20261209'
SKILL_CASE = Path(_ptp_config.value('input_9f03acb5ea'))
DELIVERY = Path(_ptp_config.value('input_28840d4a65'))
GAME = Path(_ptp_config.value('input_ca45ac4b08'))
RELEASE_SHA = 'c7a7b44a3ae2fb4655dee9eddb2aa9cfc8a4ffb6fd4391b22cd4a847f0b0480c'

def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 << 20), b''):
            value.update(chunk)
    return value.hexdigest()

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def copy_checked(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        assert source.read_bytes() == destination.read_bytes(), str(destination)
    else:
        shutil.copyfile(source, destination)
    assert digest(source) == digest(destination)
    return {'source': str(source), 'archived': str(destination), 'bytes': destination.stat().st_size, 'sha256': digest(destination)}

def main():
    assert ROOT.resolve() == Path(_ptp_config.value('input_bac4ef167d')).resolve()
    assert ROOT.resolve().parent == Path(_ptp_config.value('input_124e5fafe2')).resolve()
    assert not ROOT.is_symlink()
    state = json.loads((ROOT / 'analysis/project.json').read_text(encoding='utf-8'))
    release = state['release']
    package = DELIVERY / Path(release['path']).name
    assert package.is_file() and digest(package) == RELEASE_SHA == release['sha256']
    protected = [path for path in DELIVERY.iterdir() if path.is_file()]
    original = Path(_ptp_config.value('input_fc406ed9e4'))
    assert original.is_file() and digest(original) == 'bad09f6e3205889ca66ab88b07f25fc066661aaccb925f747bc81d6cef63f9db'
    protected.append(original)
    protected.extend((path for path in original.parent.glob('20261209*.jpg') if path.is_file()))
    sidecar = Path(release['path']).with_suffix('.zip.sha256')
    if sidecar.is_file():
        protected.append(sidecar)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f"\n- {now}{_ptp_config.value('text_data_2da2a4b2d8')}"
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_9ad01ce81b'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == 335
        manifest = json.loads(archive.read('manifest.json'))
        assert len(manifest['files']) == 334
        runtime = [row for row in manifest['files'] if row['path'].startswith('补丁/')]
        assert len(runtime) == 330
        current_matches = 0
        for row in manifest['files']:
            raw = archive.read(row['path'])
            assert hashlib.sha256(raw).hexdigest() == row['sha256'] and len(raw) == row['size']
        for row in runtime:
            path = GAME / row['path'][len('补丁/'):]
            if path.is_file():
                protected.append(path)
                current_matches += digest(path) == row['sha256']
    snapshots = {str(path): {'bytes': path.stat().st_size, 'sha256': digest(path)} for path in sorted(set(protected))}
    save(ARCHIVE / '受保护文件_清理前.json', snapshots)
    acceptance = {'at': now, 'accepted_by_user': True, 'user_text': '可以了 清理吧', 'runtime_tested': False, 'package': str(package), 'sha256': RELEASE_SHA, 'historical_release_path': release['path'], 'historical_path_currently_present': Path(release['path']).is_file(), 'historical_path_not_recreated': True, 'current_game_runtime_matches_v15': current_matches, 'game_files_in_manifest': 330, 'game_not_modified_by_cleanup': True}
    save(ARCHIVE / '用户验收记录.json', acceptance)
    state.update(stage='accepted_archiving_before_recycle', accepted_by_user=True, user_acceptance_text='可以了 清理吧', runtime_tested=False, source_archive=str(ARCHIVE), skill_archive=str(SKILL_CASE), retained_release_copy=str(package), acceptance=acceptance)
    save(ARCHIVE / '项目状态.json', state)
    sources = []
    for path in sorted((ROOT / 'sources').glob('*.py')):
        sources.append(copy_checked(path, ARCHIVE / 'sources' / path.name))
        copy_checked(path, SKILL_CASE / 'sources' / path.name)
    for name in ('charset.json', 'glyph-advance-and-layout.txt', 'glyph-draw-dispatch.txt', 'final_audit.py'):
        source = ROOT / 'analysis' / name
        if source.is_file():
            sources.append(copy_checked(source, ARCHIVE / 'support' / name))
            copy_checked(source, SKILL_CASE / 'support' / name)
    for source in sorted(REPORT.iterdir()):
        if source.is_file():
            copy_checked(source, SKILL_CASE / 'evidence' / source.name)
    copy_checked(ARCHIVE / '用户验收记录.json', SKILL_CASE / 'evidence/用户验收记录.json')
    copy_checked(ARCHIVE / '项目状态.json', SKILL_CASE / 'evidence/项目状态.json')
    all_files = []
    for path in sorted(ROOT.rglob('*')):
        assert not path.is_symlink()
        if path.is_file():
            all_files.append({'path': str(path.resolve()), 'bytes': path.stat().st_size, 'sha256': digest(path)})
    target = {'path': str(ROOT.resolve()), 'files': len(all_files), 'bytes': sum((row['bytes'] for row in all_files)), 'members': all_files}
    save(ARCHIVE / '回收前清单.json', {'at': now, 'authorized_scope': 'this quote-repair temporary workspace only', 'targets': [target]})
    skill_index = []
    for path in sorted(SKILL_CASE.rglob('*')):
        if path.is_file():
            skill_index.append({'path': path.relative_to(SKILL_CASE).as_posix(), 'sha256': digest(path), 'bytes': path.stat().st_size})
    save(SKILL_CASE / 'archive_manifest.json', {'at': now, 'historical_title_scoped_sources': True, 'accepted_by_user': True, 'runtime_tested': False, 'files': skill_index})
    save(ARCHIVE / '归档清单.json', {'sources': sources, 'skill_case': str(SKILL_CASE), 'skill_files': skill_index})
    print(json.dumps({'planned_targets': 1, 'planned_files': target['files'], 'planned_bytes': target['bytes'], 'protected_files': len(snapshots), 'archived_sources': len(sources), 'current_game_runtime_matches_v15': current_matches, 'preserved_release': str(package), 'original_release_path_absent': not Path(release['path']).is_file()}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
