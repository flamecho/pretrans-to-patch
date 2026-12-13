from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
import hashlib, json, zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_05efe0039a'))
PARENT = Path(_ptp_config.value('input_d4525620a5'))
GAME = next((p for p in PARENT.iterdir() if p.is_dir() and p.name.startswith('[PC-CN]')))
state = json.loads((GAME / '.grimmdc-zhcn-install-state.json').read_text(encoding='utf-8-sig'))
GAME = Path(state['game_directory'])
RELEASE = Path(_ptp_config.value('input_4576b8e6ab'))
ZIP = RELEASE / 'GrimmDC_PC_简体中文直覆盖补丁_20261207_v2.zip'
STAGE = WORK / 'direct-copy-stage' / 'payload'
files = {'grimmDC.exe': STAGE / 'grimmDC.exe', 'system/exec.dat': GAME / 'system' / 'exec.dat', 'malie.ini': GAME / 'malie.ini', 'fonts/GrimmDC-Chinese/GrimmDC-SourceHanSansSC-Regular.otf': GAME / 'fonts' / 'GrimmDC-Chinese' / 'GrimmDC-SourceHanSansSC-Regular.otf'}
expected = {'grimmDC.exe': 'e584f7a7a7e1a09e4d6cfb3c68d03956ec7d2b62f0b8190946efb85f1ba66af7', 'system/exec.dat': '51d137a8e0929b6828abf05c757ba07f8ef85f577c0c30327d9213d3b5dbe356', 'malie.ini': state['installed_malie_ini_sha256'], 'fonts/GrimmDC-Chinese/GrimmDC-SourceHanSansSC-Regular.otf': 'd60e321cb93fd601e4b53ed8a1e3a0d27c539a2ca777910838a3fa9a0a926c46'}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
if RELEASE.exists():
    assert {p.name for p in RELEASE.iterdir()} in (set(), {ZIP.name}), [p.name for p in RELEASE.iterdir()]
    if ZIP.exists():
        ZIP.unlink()
for name, path in files.items():
    assert path.is_file(), path
    assert sha(path) == expected[name], (name, sha(path), expected[name])
RELEASE.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(ZIP, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for name, path in files.items():
        z.write(path, arcname=name)
with zipfile.ZipFile(ZIP, 'r') as z:
    entries = z.infolist()
    names = [e.filename for e in entries]
    assert len(names) == len(set(names)) and set(names) == set(files)
    assert z.testzip() is None
    payload = {e.filename: hashlib.sha256(z.read(e)).hexdigest() for e in entries}
    assert payload == expected, (payload, expected)
manifest = {'title': "絶対迷宮グリム ～七つの鍵と楽園の乙女～ Director's Cut版 PC 简体中文直覆盖补丁", 'version': '2026-12-07-v2', 'deployment': 'manual file overlay; no installer/helper scripts; click grimmDC.exe after copying', 'runtime_tested': False, 'supported_original_sha256': {'grimmDC.exe': 'da3d8da3dc602ece81d86826a61b41cdcaa86f33b57fe6a48700f0868a3f6d25', 'system/exec.dat': '88bece26fc65a5cd56426263e83212a3a89a9e7239b50a4457ed1eb4a36f54eb', 'malie.ini': '144a5cb85a16dcacc9a7f9c9fde3cc965dd14edf74980b5d0f133eafd324cf31'}, 'files': {name: {'sha256': payload[name], 'bytes': files[name].stat().st_size} for name in names}, 'font_loading': 'grimmDC.exe loads the bundled OTF through AddFontResourceExW with FR_PRIVATE (0x10) before the original entry point; no persistent Windows font installation'}
(RELEASE / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
readme = _ptp_config.value('text_data_2a328396b9')
(RELEASE / '直覆盖安装说明.txt').write_text(readme, encoding='utf-8-sig')
sums = ''.join((f'{payload[name]}  {name}\n' for name in names))
(RELEASE / 'SHA256SUMS.txt').write_text(sums, encoding='ascii')
report = {'release_directory': str(RELEASE), 'zip': str(ZIP), 'zip_bytes': ZIP.stat().st_size, 'zip_sha256': sha(ZIP), 'payload_sha256': payload, 'runtime_tested': False, 'entries': names}
(RELEASE / 'build-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, ensure_ascii=False, indent=2))
