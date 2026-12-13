"""Package an overwrite-ready PC patch without an installer or xdelta step."""
from __future__ import annotations
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
import shutil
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
    parser.add_argument('--game-exe', type=Path, required=True)
    parser.add_argument('--hook', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--version', default='0.1.3')
    parser.add_argument('--source-archive-sha256')
    return parser.parse_args()

def build(arguments: argparse.Namespace) -> dict[str, object]:
    build_dir: Path = arguments.build_dir
    report = json.loads((build_dir / 'build_report.json').read_text(encoding='utf-8'))
    if report.get('runtime_tested') is not False:
        raise ValueError('Build report must explicitly declare runtime_tested:false')
    output = arguments.output
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = output.with_suffix('')
    if staging.exists():
        raise ValueError(f'Refusing to overwrite existing staging directory: {staging}')
    staging.mkdir(parents=True)
    payloads = {'scenario': build_dir / 'scenario.zh', 'version.dll': arguments.hook, 'clepsydra_zh_map.txt': build_dir / 'clepsydra_zh_map.txt', 'clepsydra_zh_names.txt': build_dir / 'clepsydra_zh_names.txt'}
    for destination, source in payloads.items():
        if not source.is_file():
            raise FileNotFoundError(source)
        shutil.copy2(source, staging / destination)
    manifest = {'title': '[PC-JP]クレプシドラ～光と影の十字架～（硬盘版）', 'version': arguments.version, 'platform': 'PC-JP', 'install_type': 'native_overwrite', 'source_archive_sha256': arguments.source_archive_sha256 or sha256(arguments.source_exe), 'source_game_exe_sha256': sha256(arguments.game_exe), 'source_scenario_sha256': report['source_scenario_sha256'], 'translated_scenario_sha256': report['translated_scenario_sha256'], 'translated_scenario_size': report['translated_scenario_size'], 'hook_sha256': sha256(arguments.hook), 'map_sha256': report['map_sha256'], 'names_sha256': report['names_sha256'], 'dialogue_files': report['dialogue_files'], 'dialogue_lines': report['dialogue_lines'], 'manual_entries': report['manual_entries'], 'font_policy': {'method': 'check the active HFONT for every mapped text run; retain it when glyphs exist and otherwise use a blank-face GB2312_CHARSET fallback with the original LOGFONT metrics and style', 'preserves_game_font_for_supported_glyphs': True, 'hardcoded_font_family': False}, 'runtime_tested': False, 'contains_original_game_executable': False, 'contains_original_game_data': False}
    (staging / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    readme = f"クレプシドラ～光と影の十字架～（硬盘版）简体中文原生覆盖补丁 v{arguments.version}{_ptp_config.value('text_data_3fd3eb4d28')}{arguments.version}{_ptp_config.value('text_data_b0c7ba41c8')}"
    (staging / 'README_简体中文.txt').write_text(readme, encoding='utf-8-sig', newline='\r\n')
    checksums = {path.name: sha256(path) for path in sorted(staging.iterdir()) if path.is_file()}
    (staging / 'SHA256SUMS.txt').write_text(''.join((f'{digest}  {name}\n' for name, digest in sorted(checksums.items()))), encoding='utf-8', newline='\n')
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(staging.iterdir()):
            if path.is_file():
                archive.write(path, arcname=path.name)
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError('ZIP CRC check failed')
        names = set(archive.namelist())
        required = set(payloads) | {'manifest.json', 'README_简体中文.txt'}
        if not required.issubset(names):
            raise ValueError(f'ZIP missing required files: {sorted(required - names)}')
        forbidden = {'patch.ps1', 'unpatch.ps1', 'patch.cmd', 'unpatch.cmd', 'xdelta3.exe', 'scenario.xdelta'}
        if names & forbidden:
            raise ValueError(f'Overwrite package unexpectedly contains installer files: {sorted(names & forbidden)}')
        if sha256_bytes(archive.read('scenario')) != manifest['translated_scenario_sha256']:
            raise ValueError('Packaged scenario does not match build report SHA-256')
    return {'output': str(output), 'size': output.stat().st_size, 'sha256': sha256(output), 'manifest': manifest, 'entries': sorted(names)}

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
if __name__ == '__main__':
    print(json.dumps(build(parse_args()), ensure_ascii=False, indent=2))
