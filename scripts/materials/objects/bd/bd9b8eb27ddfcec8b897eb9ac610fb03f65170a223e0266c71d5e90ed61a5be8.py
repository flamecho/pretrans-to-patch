"""Package the translated archive as a small, reversible xdelta patch."""
from __future__ import annotations
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--source-exe', type=Path, required=True)
    parser.add_argument('--source-scenario', type=Path, required=True)
    parser.add_argument('--game-exe', type=Path, required=True)
    parser.add_argument('--hook', type=Path, required=True)
    parser.add_argument('--xdelta', type=Path, required=True)
    parser.add_argument('--xdelta-license', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    return parser.parse_args()

def run(arguments: argparse.Namespace) -> dict[str, object]:
    build_dir: Path = arguments.build_dir
    report = json.loads((build_dir / 'build_report.json').read_text(encoding='utf-8'))
    if report.get('runtime_tested') is not False:
        raise ValueError('Expected explicit runtime_tested:false in build report')
    output = arguments.output
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = output.with_suffix('')
    if staging.exists():
        raise ValueError(f'Refusing to overwrite existing staging directory: {staging}')
    staging.mkdir(parents=True)
    target_scenario = build_dir / 'scenario.zh'
    delta_path = staging / 'scenario.xdelta'
    subprocess.run([str(arguments.xdelta), '-e', '-s', str(arguments.source_scenario), str(target_scenario), str(delta_path)], check=True)
    shutil.copy2(arguments.hook, staging / 'version.dll')
    shutil.copy2(build_dir / 'clepsydra_zh_map.txt', staging / 'clepsydra_zh_map.txt')
    shutil.copy2(build_dir / 'clepsydra_zh_names.txt', staging / 'clepsydra_zh_names.txt')
    shutil.copy2(arguments.xdelta, staging / 'xdelta3.exe')
    shutil.copy2(arguments.xdelta_license, staging / 'COPYING-xdelta3.txt')
    for source_name, staged_name in (('kure_patch.ps1', 'patch.ps1'), ('kure_unpatch.ps1', 'unpatch.ps1')):
        content = Path(__file__).with_name(source_name).read_bytes()
        if not content.startswith(b'\xef\xbb\xbf'):
            content = b'\xef\xbb\xbf' + content
        (staging / staged_name).write_bytes(content)
    shutil.copy2(Path(__file__).with_name('kure_patch.cmd'), staging / 'patch.cmd')
    shutil.copy2(Path(__file__).with_name('kure_unpatch.cmd'), staging / 'unpatch.cmd')
    manifest = {'title': report['title'], 'version': '0.1.0', 'platform': 'PC-JP', 'source_archive_sha256': sha256(arguments.source_exe), 'source_game_exe_sha256': sha256(arguments.game_exe), 'source_scenario_sha256': sha256(arguments.source_scenario), 'translated_scenario_sha256': report['translated_scenario_sha256'], 'translated_scenario_size': report['translated_scenario_size'], 'hook_sha256': sha256(arguments.hook), 'map_sha256': report['map_sha256'], 'names_sha256': report['names_sha256'], 'dialogue_files': report['dialogue_files'], 'dialogue_lines': report['dialogue_lines'], 'manual_entries': report['manual_entries'], 'runtime_tested': False, 'contains_original_game_executable': False, 'contains_original_game_data': False, 'installation': 'Extract beside the installed Japanese game and run patch.cmd with the game directory path.'}
    (staging / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    readme = _ptp_config.value('input_fc2b60d20b')
    (staging / 'README_简体中文.txt').write_text(readme, encoding='utf-8-sig', newline='\r\n')
    file_hashes = {path.name: sha256(path) for path in sorted(staging.iterdir()) if path.is_file()}
    (staging / 'SHA256SUMS.txt').write_text(''.join((f'{digest}  {name}\n' for name, digest in sorted(file_hashes.items()))), encoding='utf-8', newline='\n')
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(staging.iterdir()):
            if path.is_file():
                archive.write(path, arcname=path.name)
    with zipfile.ZipFile(output) as archive:
        broken = archive.testzip()
        if broken:
            raise ValueError(f'ZIP CRC check failed: {broken}')
        names = set(archive.namelist())
        required = {'scenario.xdelta', 'version.dll', 'clepsydra_zh_map.txt', 'clepsydra_zh_names.txt', 'patch.ps1', 'unpatch.ps1', 'manifest.json'}
        if not required.issubset(names):
            raise ValueError(f'ZIP is missing package entries: {sorted(required - names)}')
    return {'output': str(output), 'size': output.stat().st_size, 'sha256': sha256(output), 'patch_size': delta_path.stat().st_size, 'staging': str(staging), 'manifest': manifest}
if __name__ == '__main__':
    args = parse_args()
    print(json.dumps(run(args), ensure_ascii=False, indent=2))
