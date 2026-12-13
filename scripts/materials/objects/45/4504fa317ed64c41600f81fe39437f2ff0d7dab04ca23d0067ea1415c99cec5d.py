"""Prepare the v15 Source Han Sans SC ISO patcher and embed its font license."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil
ROOT = Path(__file__).resolve().parent
BUILD = ROOT / 'build_release_sourcehan_v18_20261203'
OUTPUT = ROOT / 'pyinstaller_sourcehan_v18_20261203'
SOURCE_DIR = OUTPUT / 'source'
PATCH_DIR = SOURCE_DIR / 'iso_patcher_bundle' / 'patch'
LICENSE = ROOT / 'audit_font_candidate_v15_20261203' / 'LICENSE-SourceHanSans.txt'
LICENSE_DIR = SOURCE_DIR / 'licenses'
LICENSE_NAME = 'SIL-OFL-SourceHanSans.txt'
SPEC = OUTPUT / 'Chronostasia_PSP_ISO汉化工具_思源黑体16px350柔和黑描边版_20261203.spec'
EXE_NAME = 'Chronostasia_PSP_ISO汉化工具_思源黑体16px350柔和黑描边版_20261203'
APP_TITLE = 'クロノスタシア PSP 中文补丁工具 · 2026.12.03 思源黑体16px 350 柔和黑描边'
PATCHES = (('/PSP_GAME/SYSDIR/EBOOT.BIN', 'PSP_GAME/SYSDIR/EBOOT.BIN'), ('/PSP_GAME/USRDIR/MES.DAT', 'PSP_GAME/USRDIR/MES.DAT'), ('/PSP_GAME/USRDIR/RES.DAT', 'PSP_GAME/USRDIR/RES.DAT'))
ORIGINAL_SHA256 = {'/PSP_GAME/SYSDIR/EBOOT.BIN': 'b7e0dce0f1bf4cc7c0c13c6dfd15f0aed86a184fdf81849a4c3be97399768b79', '/PSP_GAME/USRDIR/MES.DAT': '4a7145de4a99665c51733cff42a7cdb94b35c74b199bb55847d4a2a9f16cbfe3', '/PSP_GAME/USRDIR/RES.DAT': 'cb20d40b7e6af0c0391286486a75d8bcfbcdf6364d0b0c3b03565ba641843fbd'}

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    if not LICENSE.is_file():
        raise FileNotFoundError(LICENSE)
    PATCH_DIR.mkdir(parents=True)
    LICENSE_DIR.mkdir(parents=True)
    patch_hashes = {}
    for iso_path, relative_path in PATCHES:
        source = BUILD / Path(relative_path).name
        if not source.is_file():
            raise FileNotFoundError(source)
        destination = PATCH_DIR / Path(relative_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        assert destination.read_bytes() == source.read_bytes()
        patch_hashes[iso_path] = sha256(destination.read_bytes())
    license_destination = LICENSE_DIR / LICENSE_NAME
    shutil.copyfile(LICENSE, license_destination)
    assert license_destination.read_bytes() == LICENSE.read_bytes()
    template = (ROOT / 'iso_patch_gui.py').read_text(encoding='utf-8')
    block_start = template.index('APP_TITLE = ')
    block_end = template.index('\n\n\ndef runtime_root', block_start)
    constants = [f'APP_TITLE = {APP_TITLE!r}', 'PATCH_FILES = {']
    constants.extend((f'    {iso_path!r}: {relative_path!r},' for iso_path, relative_path in PATCHES))
    constants.append('}')
    constants.append('ORIGINAL_SHA256 = {')
    constants.extend((f'    {path!r}: {digest!r},' for path, digest in ORIGINAL_SHA256.items()))
    constants.append('}')
    constants.append('PATCH_SHA256 = {')
    constants.extend((f'    {path!r}: {digest!r},' for path, digest in patch_hashes.items()))
    constants.append('}')
    source = template[:block_start] + '\n'.join(constants) + template[block_end:]
    source_path = SOURCE_DIR / 'iso_patch_gui.py'
    source_path.write_text(source, encoding='utf-8')
    spec_text = f"# -*- mode: python ; coding: utf-8 -*-\na = Analysis(\n    [{str(source_path).replace(chr(92), '/')!r}],\n    pathex=[],\n    binaries=[],\n    datas=[\n        ({str(PATCH_DIR).replace(chr(92), '/')!r}, 'patch'),\n        ({str(LICENSE_DIR).replace(chr(92), '/')!r}, 'licenses'),\n    ],\n    hiddenimports=[],\n    hookspath=[],\n    hooksconfig={{}},\n    runtime_hooks=[],\n    excludes=[],\n    noarchive=False,\n    optimize=0,\n)\npyz = PYZ(a.pure)\nexe = EXE(\n    pyz, a.scripts, a.binaries, a.datas, [],\n    name={EXE_NAME!r},\n    debug=False,\n    bootloader_ignore_signals=False,\n    strip=False,\n    upx=True,\n    upx_exclude=[],\n    runtime_tmpdir=None,\n    console=False,\n    disable_windowed_traceback=False,\n    argv_emulation=False,\n    target_arch=None,\n    codesign_identity=None,\n    entitlements_file=None,\n)\n"
    SPEC.write_text(spec_text, encoding='utf-8')
    report = {'title_id': 'ULJM06359', 'version': '1.01', 'app_title': APP_TITLE, 'font': {'family': 'Source Han Sans SC', 'weight_axis': 350, 'size_px': 16, 'black_outline_radius_px': 0.75, 'outline_smoothing': 'GaussianBlur radius 2 at 8x supersampling', 'horizontal_offset_px': -1.0, 'baseline_px': 16.5}, 'source': str(source_path), 'source_sha256': sha256(source.encode('utf-8')), 'spec': str(SPEC), 'patch_count': len(PATCHES), 'original_file_hashes': ORIGINAL_SHA256, 'embedded_payloads': {relative_path: {'size': (BUILD / Path(relative_path).name).stat().st_size, 'sha256': patch_hashes[iso_path]} for iso_path, relative_path in PATCHES}, 'embedded_license': {'name': LICENSE_NAME, 'size': license_destination.stat().st_size, 'sha256': sha256(license_destination.read_bytes()), 'license': 'SIL Open Font License 1.1'}, 'param_sfo_is_left_untouched': True, 'exe_name': EXE_NAME + '.exe'}
    (OUTPUT / 'prepared_build.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
