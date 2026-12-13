from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import csv
import hashlib
import io
import json
import shutil
import zipfile
from pathlib import Path, PurePosixPath
WORK = Path(_ptp_config.value('input_7f02cff1f7'))
BASE_BUILD = WORK / 'build_v028_20261212'
BUILD = WORK / 'build_v029_chartunlock_20261212'
SOURCE = WORK / 'update' / 'Data' / 'StreamingAssets' / 'Setting' / 'STORYFLOW.csv'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
DEST = Path(_ptp_config.value('input_41c6f9853c'))
OLD_ZIP = DEST / f'{GAME}_简体中文补丁_v0.1.9_20261212_Atmosphere_SD根目录版.zip'
ZIP = DEST / f'{GAME}_简体中文补丁_v0.1.10_20261212_Atmosphere_SD根目录版.zip'
EXPECTED_OLD_ZIP_SHA256 = '3c6694d3ff04c8b1a2704fe7197eb91efa8c7cb1f2bbd25c3ff22b5f0506eed5'
EXPECTED_SOURCE_SHA256 = '8e18a6ae5bb7abc28469afc97d26420245c181b40487a8cc56dba6c556a61c9c'
ENDING_CONDITIONS = {'EV901-000': (b'IF( 0400 || 0401 || 0402 ) && IF( 1404 )', b'IF( 1404 )'), 'EV901-001': (b'IF( 0403 || 0404 || 0405 ) && IF( 1405 )', b'IF( 1405 )'), 'EV901-002': (b'IF( 0406 || 0407 || 0408 ) && IF( 1406 )', b'IF( 1406 )'), 'EV901-003': (b'IF( 0409 || 0410 || 0411 ) && IF( 1407 )', b'IF( 1407 )'), 'EV901-004': (b'IF( 0412 || 0413 || 0414 ) && IF( 1408 )', b'IF( 1408 )')}

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
if BUILD.exists():
    raise SystemExit(f'refusing to overwrite {BUILD}')
if ZIP.exists():
    raise SystemExit(f'refusing to overwrite {ZIP}')
if sha256(OLD_ZIP) != EXPECTED_OLD_ZIP_SHA256:
    raise SystemExit('accepted v0.1.9 package hash does not match the frozen input')
if sha256(SOURCE) != EXPECTED_SOURCE_SHA256:
    raise SystemExit('STORYFLOW.csv source hash does not match the frozen input')
shutil.copytree(BASE_BUILD / 'payload', BUILD / 'payload')
PAYLOAD = BUILD / 'payload'
ROMFS = PAYLOAD / 'romfs'
REL = 'Data/StreamingAssets/Setting/STORYFLOW.csv'
OUT = ROMFS / REL
OUT.parent.mkdir(parents=True, exist_ok=True)
source_bytes = SOURCE.read_bytes()
patched_bytes = source_bytes
for event, (old, new) in ENDING_CONDITIONS.items():
    if patched_bytes.count(old) != 1:
        raise SystemExit(f'expected one frozen condition for {event}')
    patched_bytes = patched_bytes.replace(old, new, 1)
OUT.write_bytes(patched_bytes)
source_rows = list(csv.reader(io.StringIO(SOURCE.read_text(encoding='utf-8-sig'), newline='')))
patch_rows = list(csv.reader(io.StringIO(OUT.read_text(encoding='utf-8-sig'), newline='')))
if len(source_rows) != len(patch_rows):
    raise SystemExit('STORYFLOW.csv row count changed')
changed = {}
for i, (old_row, new_row) in enumerate(zip(source_rows, patch_rows), 1):
    if len(old_row) != len(new_row):
        raise SystemExit(f'STORYFLOW.csv schema changed at row {i}')
    deltas = [(j, a, b) for j, (a, b) in enumerate(zip(old_row, new_row)) if a != b]
    if deltas:
        if len(deltas) != 1 or deltas[0][0] != 3:
            raise SystemExit(f'unexpected STORYFLOW.csv edit at row {i}: {deltas}')
        changed[old_row[2]] = deltas[0][2]
if changed != {event: f'IF( {1404 + i} )' for i, event in enumerate(ENDING_CONDITIONS)}:
    raise SystemExit(f'unexpected branch condition result: {changed}')
manifest_path = PAYLOAD / 'patch-manifest.json'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
if manifest.get('version') != '0.1.9':
    raise SystemExit(f"expected baseline 0.1.9, got {manifest.get('version')}")
manifest['version'] = '0.1.10'
manifest['date'] = '2026-12-12'
manifest['runtime_tested'] = False
manifest['revision_note'] = 'For the five EV901 common-route interludes below Decision, removed the matching route-ending prerequisite while preserving each corresponding character-selection flag. The selected interlude is now eligible after its option is chosen; the other four remain unavailable.'
manifest['artifact'] = {'filename': ZIP.name, 'runtime_tested': False}
manifest['payload_files'].append({'path': f'atmosphere/contents/{TITLE}/romfs/{REL}', 'source': 'v0.1.10 Chart branch eligibility revision', 'source_sha256': hashlib.sha256(source_bytes).hexdigest(), 'patch_sha256': hashlib.sha256(patched_bytes).hexdigest(), 'source_bytes': len(source_bytes), 'patch_bytes': len(patched_bytes)})
install = PAYLOAD / '安装说明.txt'
install.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.10\n将 ZIP 内的 atmosphere 文件夹复制到 microSD 卡根目录，运行路径：sd:/atmosphere/contents/{TITLE}/romfs/。需安装更新 Title ID {UPDATE}{_ptp_config.value('text_data_a1a1c1112f')}{TITLE}/。\n", encoding='utf-8', newline='')
manifest['support_files'] = []
for path in [PAYLOAD / 'FONT-LICENSE.txt', install]:
    manifest['support_files'].append({'path': path.name, 'bytes': path.stat().st_size, 'sha256': sha256(path)})
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
DEST.mkdir(parents=True, exist_ok=True)
building = ZIP.with_suffix('.building')
if building.exists():
    raise SystemExit(f'refusing to overwrite {building}')
with zipfile.ZipFile(building, 'x') as archive:
    for path in [PAYLOAD / 'FONT-LICENSE.txt', manifest_path, install]:
        archive.write(path, path.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for path in sorted(ROMFS.rglob('*')):
        if not path.is_file():
            continue
        rel = path.relative_to(ROMFS).as_posix()
        member = f'atmosphere/contents/{TITLE}/romfs/{rel}'
        compress = zipfile.ZIP_DEFLATED if path.suffix.lower() in {'.txt', '.json', '.csv', '.h', '.md'} else zipfile.ZIP_STORED
        archive.write(path, member, compress_type=compress, compresslevel=6 if compress == zipfile.ZIP_DEFLATED else None)
building.replace(ZIP)
with zipfile.ZipFile(ZIP) as archive:
    if archive.testzip() is not None:
        raise SystemExit('ZIP CRC verification failed')
    names = archive.namelist()
    if len(names) != len(set(names)):
        raise SystemExit('duplicate ZIP members')
    for name in names:
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts:
            raise SystemExit(f'unsafe ZIP member path: {name}')
    member = f'atmosphere/contents/{TITLE}/romfs/{REL}'
    package_bytes = archive.read(member)
    if hashlib.sha256(package_bytes).hexdigest() != hashlib.sha256(patched_bytes).hexdigest():
        raise SystemExit('sealed package STORYFLOW.csv does not match the patched build')
    package_rows = list(csv.reader(io.StringIO(package_bytes.decode('utf-8-sig'), newline='')))
    if package_rows != patch_rows:
        raise SystemExit('sealed package STORYFLOW.csv parsed rows differ from the build')
    if len(names) != 180:
        raise SystemExit(f'expected 180 ZIP members, got {len(names)}')
receipt = {'version': '0.1.10', 'zip': str(ZIP), 'zip_sha256': sha256(ZIP), 'zip_bytes': ZIP.stat().st_size, 'members': 180, 'runtime_tested': False, 'changed_runtime_files': [REL], 'changed_storyflow_conditions': changed, 'source_storyflow_sha256': hashlib.sha256(source_bytes).hexdigest(), 'patch_storyflow_sha256': hashlib.sha256(patched_bytes).hexdigest()}
(BUILD / 'revision_receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
(BUILD / 'progress.md').write_text(_ptp_config.value('text_data_e032f2af20'), encoding='utf-8')
print(json.dumps(receipt, ensure_ascii=False, indent=2))
