"""Re-extract and reinstall all four mod roots, backing up any current copies."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import datetime
import json
import os
import zipfile
from pathlib import Path
from install_bootfix_v011 import EDEN, IDS, NEW_MOD, OLD_MOD, assert_eden_closed, assert_plain, load_ini, parse_resources, verify_plain_tree
from project_io import REPORT, WORK, progress, save_json, sha, update_state
from release_bootfix_v011 import read_json

def snapshot(root):
    assert root.is_dir()
    assert_plain(root)
    result = {}
    for path in root.rglob('*'):
        assert_plain(path)
        if path.is_file():
            result[path.relative_to(root).as_posix()] = {'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())}
    return result

def main():
    assert_eden_closed()
    release = read_json(WORK / 'analysis/bootfix_v011/release_final.json')
    package = Path(release['path'])
    assert release['version'] == '0.1.1' and release['static_verified']
    assert sha(package.read_bytes()) == release['sha256']
    configs = [EDEN / 'config/qt-config.ini', EDEN / 'config/custom/010068300E08E000.ini']
    config_before = {str(path): sha(path.read_bytes()) for path in configs if path.is_file()}
    config = load_ini(configs[0])
    load = Path(config['Data%20Storage']['load_directory'])
    assert_plain(load)
    load = load.resolve()
    assert load == (EDEN / 'load').resolve() and load.is_dir()
    disabled = config['DisabledAddOns']
    for tid in IDS:
        prefixes = [key.rsplit('\\', 1)[0] for key, value in disabled.items() if key.endswith('\\title_id') and value == str(int(tid, 16))]
        for prefix in prefixes:
            assert int(disabled.get(prefix + '\\disabled\\size', '0')) == 0, tid
    stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%d_%H%M%S_%f')
    stage = (WORK / 'build' / ('eden_v011_reinstall_' + stamp)).resolve()
    backup = (EDEN / '_patch_backups' / ('Koyoi_v011_reinstall_' + stamp)).resolve()
    assert stage.is_relative_to((WORK / 'build').resolve()) and (not stage.exists())
    assert backup.is_relative_to((EDEN / '_patch_backups').resolve())
    assert not backup.is_relative_to(load) and (not backup.exists())
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist())) == 39
        checksums = {}
        for line in archive.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, name = line.split('  ', 1)
            assert name not in checksums and sha(archive.read(name)) == digest
            checksums[name] = digest
        assert checksums.keys() == set(archive.namelist()) - {'SHA256SUMS.txt'}
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['version'] == '0.1.1' and manifest['application_id'] == '010068300E08E000'
        expected = parse_resources(manifest)
        prior = []
        missing = []
        for tid in sorted(IDS):
            parent = load / tid
            assert_plain(parent)
            if parent.exists():
                assert parent.is_dir()
                assert not (parent / 'romfs').exists() and (not (parent / 'exefs').exists()), str(parent)
                for mod in parent.iterdir():
                    assert_plain(mod)
                    if mod.name in (NEW_MOD, OLD_MOD):
                        prior.append((mod, backup / tid / mod.name, snapshot(mod)))
                    elif mod.is_dir():
                        conflicts = [name for name in expected[tid] if (mod / name).exists()]
                        assert not conflicts and (not (mod / 'exefs').exists()), (str(mod), conflicts)
            if not (parent / NEW_MOD).exists():
                missing.append(tid)
            for name, row in expected[tid].items():
                data = archive.read(row['path'])
                assert len(data) == row['bytes'] and sha(data) == row['sha256']
                target = stage / tid / NEW_MOD / name
                assert target.resolve().is_relative_to(stage)
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as handle:
                    handle.write(data)
            verify_plain_tree(stage / tid / NEW_MOD, expected[tid])
    backup.parent.mkdir(parents=True, exist_ok=True)
    assert_plain(backup.parent)
    backup.mkdir(exist_ok=False)
    record = {'version': '0.1.1', 'action': 'forced_reinstall_from_release_zip', 'time': stamp, 'release_zip': str(package), 'release_sha256': release['sha256'], 'load_root': str(load), 'mod_name': NEW_MOD, 'stage': str(stage), 'backup_root': str(backup), 'missing_title_mods_before': missing, 'state': 'staged_verified', 'runtime_tested': False, 'config_sha256_before': config_before, 'operations': [], 'prior_mod_snapshots': [{'path': str(a), 'backup': str(b), 'files': files} for a, b, files in prior]}
    journal = WORK / 'analysis/bootfix_v011' / ('eden_reinstall_' + stamp + '.json')
    save_json(journal, record)
    progress('v0.1.1重装暂存完成：全部39个ZIP成员哈希通过，32个资源重新解出并核验；确认本体模组缺失，三个DLC当前副本已记录快照，开始备份并实际替换。')
    moves = [(a, b, files, 'backup_current') for a, b, files in prior]
    moves.extend(((stage / tid / NEW_MOD, load / tid / NEW_MOD, {name: {'bytes': row['bytes'], 'sha256': row['sha256']} for name, row in expected[tid].items()}, 'install_new') for tid in sorted(IDS)))
    for source, target, _, operation in moves:
        source_root, target_root = (load, backup) if operation == 'backup_current' else (stage, load)
        assert source.resolve().is_relative_to(source_root)
        assert target.resolve().is_relative_to(target_root)
        assert source.drive.casefold() == target.drive.casefold()
    attempted = []
    assert_eden_closed()
    try:
        record['state'] = 'installing'
        save_json(journal, record)
        for source, target, files, operation in moves:
            assert snapshot(source) == files
            assert not target.exists(), str(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            assert_plain(target.parent)
            step = {'operation': operation, 'source': str(source), 'target': str(target), 'state': 'planned'}
            record['operations'].append(step)
            save_json(journal, record)
            attempted.append((source, target, files))
            os.rename(source, target)
            assert snapshot(target) == files
            step['state'] = 'moved_verified'
            save_json(journal, record)
        installed = []
        for tid in sorted(IDS):
            target = load / tid / NEW_MOD
            verify_plain_tree(target, expected[tid])
            assert not (load / tid / OLD_MOD).exists()
            installed.append({'title_id': tid, 'mod_path': str(target), 'files': len(expected[tid])})
        for _, target, files in prior:
            assert snapshot(target) == files
        for path, digest in config_before.items():
            assert sha(Path(path).read_bytes()) == digest
        assert sha(package.read_bytes()) == release['sha256']
    except Exception as error:
        record.update(state='recovery_in_progress', error=repr(error))
        save_json(journal, record)
        recovery_errors = []
        for source, target, files in reversed(attempted):
            try:
                if target.exists() and (not source.exists()):
                    assert snapshot(target) == files
                    source.parent.mkdir(parents=True, exist_ok=True)
                    os.rename(target, source)
                    assert snapshot(source) == files
                else:
                    assert source.exists() and (not target.exists()) and (snapshot(source) == files)
            except Exception as recovery_error:
                recovery_errors.append(repr(recovery_error))
        record.update(state='rollback_incomplete' if recovery_errors else 'rolled_back', recovery_errors=recovery_errors)
        save_json(journal, record)
        raise
    record.update(state='installed_verified', installed=installed, total_files=32, actual_replacement_performed=True, configuration_unchanged=True, mod_enabled_by_configuration=True, release_zip_unchanged=True)
    record['files'] = [{'path': str(load / tid / NEW_MOD / name), 'sha256': row['sha256'], 'bytes': row['bytes']} for tid in sorted(IDS) for name, row in expected[tid].items()]
    save_json(journal, record)
    save_json(WORK / 'analysis/bootfix_v011/eden_reinstallation_latest.json', record)
    save_json(REPORT / ('Eden重新安装_v0.1.1_' + stamp + '.json'), record)
    update_state(stage='bootfix_v011_reinstalled_awaiting_user_boot_retest', eden_installed=True, eden_installation={key: value for key, value in record.items() if key not in ('files', 'operations', 'prior_mod_snapshots')}, runtime_tested=False, pending=['User boot retest on Eden and Switch hardware'])
    progress(_ptp_config.value('text_data_41cd9d5929'))
    print(json.dumps({key: value for key, value in record.items() if key not in ('files', 'operations', 'prior_mod_snapshots', 'config_sha256_before')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
