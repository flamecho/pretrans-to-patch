"""Freeze a release-ready Miyako delta and licenses into one Windows GUI EXE.

Does not run unless a real frozen source/target manifest is supplied. Build and
dist paths are always explicit children of a newly created output directory.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import importlib
import json
import marshal
import shutil
import subprocess
import sys
from pathlib import Path
from miyako_delta import file_sha, validate_manifest
from miyako_iso_patcher import APP_TITLE, SOURCE_IDENTITY
HERE = Path(__file__).resolve().parent

def probe_runtime():
    modules = {}
    for name in ('tkinter', 'tkinter.ttk', 'pycdlib', 'PyInstaller'):
        module = importlib.import_module(name)
        modules[name] = {'path': str(Path(module.__file__).resolve()), 'version': getattr(module, '__version__', None)}
    import tkinter
    interpreter = tkinter.Tcl()
    return {'executable': sys.executable, 'version': sys.version, 'modules': modules, 'tcl_version': interpreter.eval('info patchlevel'), 'tcl_initialization': 'PASS'}

def code_strings(code):
    from types import CodeType
    if not isinstance(code, CodeType):
        return
    for value in code.co_consts:
        if isinstance(value, str):
            yield value
        elif isinstance(value, CodeType):
            yield from code_strings(value)

def verify_exe(exe, bundle):
    from PyInstaller.archive.readers import CArchiveReader
    archive = CArchiveReader(str(exe))
    normalized = {name.replace('\\', '/'): name for name in archive.toc}
    if len(normalized) != len(archive.toc):
        raise ValueError('Duplicate normalized EXE members')
    expected = {}
    for path in bundle.rglob('*'):
        if not path.is_file():
            continue
        member = 'bundle/' + path.relative_to(bundle).as_posix()
        if member not in normalized:
            raise ValueError(f'EXE lost bundled file: {member}')
        data = archive.extract(normalized[member])
        import hashlib
        actual = {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        if actual != {'size': path.stat().st_size, 'sha256': file_sha(path)}:
            raise ValueError(f'EXE payload mismatch: {member}')
        expected[member] = actual
    required_tk = {'_tkinter_extension': any(('_tkinter' in name and name.endswith('.pyd') for name in normalized)), 'tcl_init': any((name.endswith('/init.tcl') for name in normalized)), 'tk_init': any((name.endswith('/tk.tcl') for name in normalized))}
    if not all(required_tk.values()):
        raise ValueError(f'EXE is missing GUI dependencies: {required_tk}')
    entry = normalized.get('miyako_iso_patcher')
    if entry is None:
        raise ValueError('EXE entry missing')
    constants = set(code_strings(marshal.loads(archive.extract(entry))))
    if APP_TITLE not in constants or SOURCE_IDENTITY['sha256'] not in constants:
        raise ValueError('EXE title or pinned source identity changed')
    return {'status': 'PASS', 'exe': str(exe), 'size': exe.stat().st_size, 'sha256': file_sha(exe), 'embedded_files': expected, 'tk_dependencies': required_tk, 'visible_gui_tested': False, 'real_iso_generation_tested': False, 'game_runtime_tested': False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--name', default='雅恋 ～MIYAKO～ あわゆきのうたげ_PSP_汉化补丁')
    parser.add_argument('--license', action='append', required=True, type=Path)
    args = parser.parse_args()
    if Path(args.name).name != args.name or '/' in args.name or '\\' in args.name or args.name.lower().endswith('.exe'):
        raise ValueError('Use a filename stem without directories or .exe')
    manifest_path = args.manifest.resolve(strict=True)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    validate_manifest(manifest)
    if manifest.get('release_ready') is not True or manifest['source'] != SOURCE_IDENTITY:
        raise ValueError('The final source/target resources must be frozen for this exact Miyako PSP release first')
    delta = manifest_path.parent / manifest['delta']['filename']
    if delta.stat().st_size != manifest['delta']['size'] or file_sha(delta) != manifest['delta']['sha256']:
        raise ValueError('Delta does not match release manifest')
    licenses = [path.resolve(strict=True) for path in args.license]
    if any((not path.is_file() for path in licenses)):
        raise ValueError('Every font license must be a regular file')
    preflight = probe_runtime()
    output = args.output_dir.absolute()
    output.mkdir(parents=True, exist_ok=False)
    staging = output / 'source'
    staging.mkdir()
    bundle = staging / 'bundle'
    (bundle / 'licenses').mkdir(parents=True)
    for name in ('miyako_delta.py', 'miyako_iso_patcher.py'):
        shutil.copy2(HERE / name, staging / name)
    shutil.copy2(delta, bundle / manifest['delta']['filename'])
    records = []
    for index, path in enumerate(licenses, 1):
        filename = f'{index:02d}_{path.name}'
        shutil.copy2(path, bundle / 'licenses' / filename)
        records.append({'filename': filename, 'size': path.stat().st_size, 'sha256': file_sha(path)})
    manifest['licenses'] = records
    (bundle / 'release_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (output / 'runtime_preflight.json').write_text(json.dumps(preflight, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    spec = output / 'miyako_release.spec'
    spec.write_text(f"# -*- mode: python ; coding: utf-8 -*-\na = Analysis([{str(staging / 'miyako_iso_patcher.py')!r}], pathex=[{str(staging)!r}], binaries=[], datas=[({str(bundle)!r}, 'bundle')], hiddenimports=[], hookspath=[], hooksconfig={{}}, runtime_hooks=[], excludes=[], noarchive=False, optimize=0)\npyz = PYZ(a.pure)\nexe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name={args.name!r}, debug=False, bootloader_ignore_signals=False, strip=False, upx=False, console=False, disable_windowed_traceback=False, argv_emulation=False, target_arch=None, codesign_identity=None, entitlements_file=None)\n", encoding='utf-8')
    command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--workpath', str(output / 'work'), '--distpath', str(output / 'dist'), str(spec)]
    result = subprocess.run(command, cwd=output, capture_output=True, text=True, encoding='utf-8', errors='replace')
    (output / 'pyinstaller.log').write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(f"EXE build failed; inspect {output / 'pyinstaller.log'}")
    exe = output / 'dist' / (args.name + '.exe')
    report = verify_exe(exe, bundle)
    (output / 'exe_static_validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
