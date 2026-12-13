from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import hashlib
import importlib.util
import json
import shutil
import zipfile
from pathlib import Path
verifier_path = Path(__file__).resolve().with_name('verify_natalia_patch.py')
verifier_spec = importlib.util.spec_from_file_location('verify_natalia_patch', verifier_path)
if verifier_spec is None or verifier_spec.loader is None:
    raise ImportError(f'Could not load {verifier_path}')
verifier_module = importlib.util.module_from_spec(verifier_spec)
verifier_spec.loader.exec_module(verifier_module)
verify = verifier_module.verify

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def copy_payload(source: Path, stage: Path, relative: str) -> Path:
    if not source.is_file():
        raise FileNotFoundError(source)
    target = stage / Path(relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return target

def main() -> None:
    parser = argparse.ArgumentParser(description='Package a source-hash-bound manual overlay patch for [PC-JP]ナタリア.')
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--source-exe', type=Path, required=True)
    parser.add_argument('--live-dll', type=Path, required=True)
    parser.add_argument('--source-rar', type=Path, required=True)
    parser.add_argument('--delta', type=Path, required=True)
    parser.add_argument('--xdelta', type=Path, required=True)
    parser.add_argument('--xdelta-license', type=Path, required=True)
    parser.add_argument('--stage-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build_dir = args.build_dir.resolve()
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite a release: {output}')
    source_exe = args.source_exe.resolve()
    live_dll = args.live_dll.resolve()
    source_rar = args.source_rar.resolve()
    delta = args.delta.resolve()
    xdelta = args.xdelta.resolve()
    audit = json.loads((build_dir / 'build_audit.json').read_text(encoding='utf-8'))
    translated_exe = build_dir / 'MyGame_zhCN_v0.1.0.exe'
    hook = build_dir / 'NataliaTextHook.dll'
    font = build_dir / 'Natalia-LXGW-WenKai.ttf'
    if sha256_file(source_exe) != audit['source_exe']['sha256']:
        raise ValueError('The source EXE changed after the patch was built')
    if sha256_file(live_dll) != audit['live_dll']['sha256']:
        raise ValueError('The source live.dll changed after the patch was built')
    if not translated_exe.is_file() or not hook.is_file() or (not font.is_file()):
        raise FileNotFoundError('The validated build output is incomplete')
    stage = args.stage_dir.resolve()
    if stage.exists():
        raise FileExistsError(f'The staging folder already exists: {stage}')
    stage.mkdir(parents=True)
    payload_sources = [(Path(__file__).resolve().parent / 'perwork' / 'natalia' / 'README_CN.md', 'README_CN.md'), (Path(__file__).resolve().parent / 'perwork' / 'natalia' / 'Natalia_简体中文启动.cmd', 'Natalia_简体中文启动.cmd'), (build_dir / 'translation_ledger.csv', 'translation_ledger.csv'), (build_dir / 'cp932_pua_map.json', 'cp932_pua_map.json'), (build_dir / 'layout_audit.json', 'layout_audit.json'), (build_dir / 'build_audit.json', 'build_audit.json'), (delta, 'patches/MyGame.exe.xdelta'), (xdelta, 'tools/xdelta3.exe'), (hook, 'overlay/NataliaTextHook.dll'), (font, 'overlay/Natalia-LXGW-WenKai.ttf'), (build_dir / 'LXGW-WenKai-OFL.txt', 'LICENSES/LXGW-WenKai-OFL.txt'), (args.xdelta_license.resolve(), 'LICENSES/COPYING-xdelta3.txt')]
    for source, relative in payload_sources:
        copy_payload(source, stage, relative)
    delta_rel = 'patches/MyGame.exe.xdelta'
    hook_rel = 'overlay/NataliaTextHook.dll'
    font_rel = 'overlay/Natalia-LXGW-WenKai.ttf'
    xdelta_rel = 'tools/xdelta3.exe'
    manifest = {'schema_version': 1, 'title': audit['title'], 'version': 'v0.3.0', 'release_date': '2026-11-25', 'target_platform': 'native Windows PC', 'install_mode': 'one_click_self_patch_and_launch', 'patch_format': audit['native_patch_format'], 'source': {'exe': {'filename': 'MyGame.exe', 'bytes': audit['source_exe']['bytes'], 'sha256': audit['source_exe']['sha256']}, 'live_dll': {'filename': 'live.dll', 'bytes': audit['live_dll']['bytes'], 'sha256': audit['live_dll']['sha256']}, 'archive': {'filename': source_rar.name, 'bytes': source_rar.stat().st_size, 'sha256': sha256_file(source_rar)}, 'vf_version': audit['source_archive']['vf_version'], 'lmscript_version': audit['translated_story']['script_version']}, 'artifact': {'filename': 'MyGame.exe', 'bytes': translated_exe.stat().st_size, 'sha256': sha256_file(translated_exe), 'delta': {'path': delta_rel, 'bytes': delta.stat().st_size, 'sha256': sha256_file(delta)}}, 'payloads': {'xdelta': {'path': xdelta_rel, 'filename': 'xdelta3.exe', 'bytes': xdelta.stat().st_size, 'sha256': sha256_file(xdelta)}, 'hook': {'path': hook_rel, 'filename': hook.name, 'bytes': hook.stat().st_size, 'sha256': sha256_file(hook)}, 'font': {'path': font_rel, 'filename': font.name, 'bytes': font.stat().st_size, 'sha256': sha256_file(font)}, 'launcher': {'path': 'Natalia_简体中文启动.cmd', 'filename': 'Natalia_简体中文启动.cmd', 'bytes': (Path(__file__).resolve().parent / 'perwork' / 'natalia' / 'Natalia_简体中文启动.cmd').stat().st_size, 'sha256': sha256_file(Path(__file__).resolve().parent / 'perwork' / 'natalia' / 'Natalia_简体中文启动.cmd')}}, 'coverage': audit['coverage'], 'changed_vf_members': audit['source_archive']['changed_members'], 'unchanged_vf_members_byte_identical': audit['source_archive']['unchanged_members_byte_identical'], 'layout': audit['layout'], 'runtime_tested': False, 'known_limitations': audit['known_limitations'], 'files': {}}
    staged_files = sorted((path for path in stage.rglob('*') if path.is_file()))
    manifest['files'] = {path.relative_to(stage).as_posix(): sha256_file(path) for path in staged_files}
    manifest_path = stage / 'manifest.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    checksum_lines = []
    for path in sorted((item for item in stage.rglob('*') if item.is_file())):
        relative = path.relative_to(stage).as_posix()
        checksum_lines.append(f'{sha256_file(path)}  {relative}')
    (stage / 'SHA256SUMS.txt').write_text('\n'.join(checksum_lines) + '\n', encoding='utf-8')
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_zip = stage / (output.name + '.partial')
    if temporary_zip.exists():
        raise FileExistsError(f'The temporary ZIP already exists: {temporary_zip}')
    with zipfile.ZipFile(temporary_zip, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted((item for item in stage.rglob('*') if item.is_file())):
            if path == temporary_zip:
                continue
            archive.write(path, path.relative_to(stage).as_posix())
    verify(temporary_zip)
    temporary_zip.replace(output)
    stage_report = verify(output)
    stage_report['sha256'] = sha256_file(output)
    print(json.dumps(stage_report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
