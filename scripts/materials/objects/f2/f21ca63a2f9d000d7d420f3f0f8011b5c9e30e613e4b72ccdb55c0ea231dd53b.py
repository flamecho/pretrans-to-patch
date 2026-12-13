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

def main() -> None:
    parser = argparse.ArgumentParser(description='Repackage a validated Natalia patch as a one-click self-patching launcher release.')
    parser.add_argument('--source-stage', type=Path, required=True)
    parser.add_argument('--readme', type=Path, required=True)
    parser.add_argument('--launcher', type=Path, required=True)
    parser.add_argument('--stage-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    source = args.source_stage.resolve()
    readme = args.readme.resolve()
    launcher = args.launcher.resolve()
    stage = args.stage_dir.resolve()
    output = args.output.resolve()
    if not source.is_dir():
        raise FileNotFoundError(source)
    if not readme.is_file():
        raise FileNotFoundError(readme)
    if not launcher.is_file():
        raise FileNotFoundError(launcher)
    if stage.exists():
        raise FileExistsError(f'The staging folder already exists: {stage}')
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite a release: {output}')
    stage.mkdir(parents=True)
    for item in sorted((path for path in source.rglob('*') if path.is_file())):
        relative = item.relative_to(source).as_posix()
        if relative in {'manifest.json', 'SHA256SUMS.txt', 'install_patch.ps1', 'README_CN.md'}:
            continue
        if relative.startswith('files/'):
            relative = 'overlay/' + relative.removeprefix('files/')
        target = stage / Path(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)
    shutil.copy2(readme, stage / 'README_CN.md')
    shutil.copy2(launcher, stage / launcher.name)
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    manifest['version'] = 'v0.3.0'
    manifest['install_mode'] = 'one_click_self_patch_and_launch'
    manifest['artifact']['filename'] = manifest['source']['exe']['filename']
    manifest['artifact']['replacement_mode'] = 'first launch verifies, backs up, replaces original, and starts game'
    manifest['payloads']['hook']['path'] = 'overlay/NataliaTextHook.dll'
    manifest['payloads']['font']['path'] = 'overlay/Natalia-LXGW-WenKai.ttf'
    manifest['payloads']['launcher'] = {'path': launcher.name, 'filename': launcher.name, 'bytes': launcher.stat().st_size, 'sha256': sha256_file(launcher)}
    payload_files = sorted((path for path in stage.rglob('*') if path.is_file()))
    manifest['files'] = {path.relative_to(stage).as_posix(): sha256_file(path) for path in payload_files}
    (stage / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    checksum_paths = sorted((path for path in stage.rglob('*') if path.is_file()))
    checksum_lines = [f'{sha256_file(path)}  {path.relative_to(stage).as_posix()}' for path in checksum_paths]
    (stage / 'SHA256SUMS.txt').write_text('\n'.join(checksum_lines) + '\n', encoding='utf-8')
    temporary_zip = output.with_name(output.name + '.partial')
    if temporary_zip.exists():
        raise FileExistsError(f'The temporary ZIP already exists: {temporary_zip}')
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(temporary_zip, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for item in sorted((path for path in stage.rglob('*') if path.is_file())):
            archive.write(item, item.relative_to(stage).as_posix())
    verify(temporary_zip)
    temporary_zip.replace(output)
    report = verify(output)
    report['sha256'] = sha256_file(output)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
