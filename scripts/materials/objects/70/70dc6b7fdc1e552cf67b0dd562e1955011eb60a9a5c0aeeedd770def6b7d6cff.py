"""Stage verified GHP v0.2.3, then install after Eden exits naturally."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import configparser
from datetime import datetime
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import time
import zipfile
from deploy_eden_ready_repairs import checked_child, digest, japanese_config
from build_ghp_repair import checkpoint
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / _ptp_config.value('input_38e9966191')
TITLE = '01002AB02254C000'
MOD = 'ChineseFix_v0.2.3'
PREFIX = 'atmosphere/exefs_patches/GHP_zh_023/'
PROGRESS = _ptp_config.value('text_data_84ba44ea28')
VERSION = '0.2.3'
LABEL = 'GHPLogInstall'

def eden_running():
    process = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return any((('"' + name + '"').encode() in process.stdout.lower() for name in ('eden.exe', 'eden-cli.exe')))

def save(path, report):
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def prepare():
    verified = json.loads((OUT / 'independent_verification.json').read_text('utf-8'))
    assert verified['status'] == 'independent_readback_pass' and verified['version'] == VERSION
    checks = [('spacing_verification.json', 'native_spacing_comparison_pass'), ('name_fill_verification.json', 'native_name_fill_pass'), ('prefixed_log_verification.json', 'native_prefixed_log_pass')]
    if VERSION in ('0.2.4', '0.2.5'):
        checks.append(('vertical_verification.json', 'native_vertical_layout_pass'))
    if VERSION == '0.2.5':
        checks.append(('fd_verification.json', 'native_fd_layout_pass'))
    for name, status in checks:
        check = json.loads((OUT / name).read_text('utf-8'))
        assert check['status'] == status and check['archive_sha256'] == verified['archive_sha256']
        assert check['version'] == VERSION
    source = Path(verified['archive'])
    assert digest(source) == verified['archive_sha256']
    delivery = Path(_ptp_config.value('input_9918eb5cee')) / source.name
    assert not delivery.exists()
    shutil.copy2(source, delivery)
    assert digest(delivery) == verified['archive_sha256']
    stamp = datetime.now().astimezone().strftime('%Y%m%d_%H%M%S')
    stage = ROOT / '_deploy_eden' / (stamp + '_' + LABEL) / MOD
    checked_child(stage, ROOT / '_deploy_eden')
    stage.mkdir(parents=True, exist_ok=False)
    report = dict(created_at=datetime.now().astimezone().isoformat(), title_id=TITLE, version=VERSION, archive=str(delivery), archive_sha256=verified['archive_sha256'], stage=str(stage), status='staged_waiting_for_eden_exit', runtime_tested=False, files=[])
    with zipfile.ZipFile(delivery) as archive:
        assert archive.testzip() is None
        manifest = {n: h for h, n in (line.split('  ', 1) for line in archive.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert manifest == verified['payloads']
        for name, checksum in manifest.items():
            resource_prefix = f'atmosphere/contents/{TITLE}/'
            if name.startswith(resource_prefix + 'romfs/'):
                relative = name[len(resource_prefix):]
            elif name.startswith(PREFIX) and name.endswith('.ips'):
                relative = 'exefs/' + PurePosixPath(name).name
            else:
                raise ValueError(name)
            target = stage.joinpath(*PurePosixPath(relative).parts)
            checked_child(target, stage)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))
            assert digest(target) == checksum
            report['files'].append(dict(path=relative, sha256=checksum, bytes=target.stat().st_size))
        assert len(report['files']) == 4
        for name in archive.namelist():
            if '/' not in name:
                (stage / name).write_bytes(archive.read(name))
    path = OUT / 'pending_eden_install.json'
    assert not path.exists()
    save(path, report)
    print(str(path), flush=True)
    if not eden_running():
        install(path, report)

def install(plan_path, report):
    assert not eden_running(), 'Eden is running'
    assert report['title_id'] == TITLE and report['version'] == VERSION
    assert digest(Path(report['archive'])) == report['archive_sha256']
    stage = Path(report['stage']).resolve()
    checked_child(stage, ROOT / '_deploy_eden')
    for row in report['files']:
        file = stage / row['path']
        checked_child(file, stage)
        assert digest(file) == row['sha256'] and file.stat().st_size == row['bytes']
    profile = Path(os.environ['APPDATA']) / 'eden'
    config_path = profile / 'config/qt-config.ini'
    original_config = config_path.read_bytes()
    config = configparser.ConfigParser(interpolation=None, strict=False)
    config.read_string(original_config.decode('utf-8-sig'))
    load = Path(config['Data%20Storage']['load_directory']).resolve()
    assert load == (profile / 'load').resolve()
    for key, value in config['DisabledAddOns'].items():
        if key.endswith('\\title_id') and value == str(int(TITLE, 16)):
            disabled = key.split('\\')[0] + '\\disabled\\'
            assert not any((v == MOD for k, v in config['DisabledAddOns'].items() if k.startswith(disabled)))
    root = load / TITLE
    target = root / MOD
    checked_child(target, load)
    assert not target.exists()
    stamp = datetime.now().astimezone().strftime('%Y%m%d_%H%M%S')
    backup = ROOT / '_eden_patch_backups' / (stamp + '_' + LABEL)
    checked_child(backup, ROOT / '_eden_patch_backups')
    backup.mkdir(parents=True, exist_ok=False)
    wanted = {r['path'].casefold() for r in report['files']}
    conflicts = []
    for child in root.iterdir():
        checked_child(child, load)
        if child.name.lower() in ('romfs', 'exefs'):
            conflicts.append(child)
        elif child.is_dir():
            files = {p.relative_to(child).as_posix().casefold() for p in child.rglob('*') if p.is_file()}
            if files & wanted:
                conflicts.append(child)
    custom = profile / 'config/custom' / (TITLE + '.ini')
    original_custom = custom.read_bytes() if custom.exists() else b''
    (backup / (TITLE + '.ini')).write_bytes(original_custom)
    report.update(status='installing', backup=str(backup), mod_directory=str(target), old_mod_backups=[])
    save(plan_path, report)
    assert not eden_running(), 'Eden reopened before installation'
    for child in conflicts:
        destination = backup / child.name
        checked_child(child, load)
        checked_child(destination, backup)
        assert not destination.exists()
        child.rename(destination)
        report['old_mod_backups'].append(str(destination))
        save(plan_path, report)
    stage.rename(target)
    assert (custom.read_bytes() if custom.exists() else b'') == original_custom
    custom.parent.mkdir(parents=True, exist_ok=True)
    custom.write_bytes(japanese_config(original_custom))
    for row in report['files']:
        file = target / row['path']
        assert digest(file) == row['sha256'] and file.stat().st_size == row['bytes']
    assert config_path.read_bytes() == original_config
    report.update(status='installed_verified', verified_payloads=4, completed_at=datetime.now().astimezone().isoformat())
    save(plan_path, report)
    save(backup / 'installation.json', report)
    save(ROOT / '解析报告' / ('Eden_GHP补丁安装_' + stamp + '.json'), report)
    checkpoint(PROGRESS)
    with (ROOT / '任务进度状态.txt').open('a', encoding='utf-8') as f:
        f.write('\n' + report['completed_at'] + '：' + PROGRESS + '\n')
    with (ROOT / '继续修复检查点.md').open('a', encoding='utf-8') as f:
        f.write('\n## ' + report['completed_at'] + ' GHP v' + VERSION + ' 已安装\n\n' + PROGRESS + '\n')
    print('INSTALLED', str(target), flush=True)

def main():
    global OUT, MOD, PREFIX, PROGRESS, VERSION, LABEL
    p = argparse.ArgumentParser()
    p.add_argument('--prepare', action='store_true')
    p.add_argument('--watch-plan', type=Path)
    p.add_argument('--version', choices=('0.2.3', '0.2.4', '0.2.5'), default=VERSION)
    args = p.parse_args()
    VERSION = args.version
    if VERSION == '0.2.4':
        OUT = OUT.with_name('repair_v0.2.4')
        MOD = 'ChineseFix_v0.2.4'
        PREFIX = 'atmosphere/exefs_patches/GHP_zh_024/'
        LABEL = 'GHPVerticalInstall'
        PROGRESS = _ptp_config.value('text_data_2af5706351')
    if VERSION == '0.2.5':
        OUT = OUT.with_name('repair_v0.2.5')
        MOD = 'ChineseFix_v0.2.5'
        PREFIX = 'atmosphere/exefs_patches/GHP_zh_025/'
        LABEL = 'GHPFDLayoutInstall'
        PROGRESS = _ptp_config.value('text_data_b67499e37f')
    if args.prepare:
        prepare()
    else:
        assert args.watch_plan
        path = args.watch_plan.resolve()
        checked_child(path, OUT)
        report = json.loads(path.read_text('utf-8'))
        if report['status'] == 'installed_verified':
            return
        report['watcher_pid'] = os.getpid()
        save(path, report)
        try:
            while eden_running():
                time.sleep(2)
            install(path, report)
        except Exception as error:
            report.update(status='installation_error', error=str(error))
            save(path, report)
            raise
if __name__ == '__main__':
    main()
