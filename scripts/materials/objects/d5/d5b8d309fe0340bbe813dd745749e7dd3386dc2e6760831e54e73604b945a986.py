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
WORK = Path(_ptp_config.value('input_0d4fbb56d7'))
BASE_BUILD = WORK / 'build_v028_20261212'
BUILD = WORK / 'build_v030_chart_restore_20261212'
SOURCE = WORK / 'update' / 'Data' / 'StreamingAssets' / 'Setting' / 'STORYFLOW.csv'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
DEST = Path(_ptp_config.value('input_bc3e4276e0'))
V019 = DEST / f'{GAME}_简体中文补丁_v0.1.9_20261212_Atmosphere_SD根目录版.zip'
V010 = DEST / f'{GAME}_简体中文补丁_v0.1.10_20261212_Atmosphere_SD根目录版.zip'
ZIP = DEST / f'{GAME}_简体中文补丁_v0.1.11_20261212_Atmosphere_SD根目录版.zip'
EXPECTED_V019_SHA256 = '3c6694d3ff04c8b1a2704fe7197eb91efa8c7cb1f2bbd25c3ff22b5f0506eed5'
EXPECTED_V010_SHA256 = '69c2a4d15a1d98699c2ba348445496032f507f1051c921c3821d4484c8cb540d'
EXPECTED_SOURCE_SHA256 = '8e18a6ae5bb7abc28469afc97d26420245c181b40487a8cc56dba6c556a61c9c'
REL = 'Data/StreamingAssets/Setting/STORYFLOW.csv'
ORIGINAL_CONDITIONS = {'EV901-000': 'IF( 0400 || 0401 || 0402 ) && IF( 1404 )', 'EV901-001': 'IF( 0403 || 0404 || 0405 ) && IF( 1405 )', 'EV901-002': 'IF( 0406 || 0407 || 0408 ) && IF( 1406 )', 'EV901-003': 'IF( 0409 || 0410 || 0411 ) && IF( 1407 )', 'EV901-004': 'IF( 0412 || 0413 || 0414 ) && IF( 1408 )'}

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256(path: Path) -> str:
    return sha256_bytes(path.read_bytes())
if BUILD.exists():
    raise SystemExit(f'refusing to overwrite {BUILD}')
if ZIP.exists():
    raise SystemExit(f'refusing to overwrite {ZIP}')
if sha256(V019) != EXPECTED_V019_SHA256:
    raise SystemExit('accepted v0.1.9 package hash does not match the frozen input')
if sha256(V010) != EXPECTED_V010_SHA256:
    raise SystemExit('v0.1.10 package hash does not match the frozen rollback target')
if sha256(SOURCE) != EXPECTED_SOURCE_SHA256:
    raise SystemExit('original STORYFLOW.csv hash does not match the frozen input')
shutil.copytree(BASE_BUILD / 'payload', BUILD / 'payload')
PAYLOAD = BUILD / 'payload'
ROMFS = PAYLOAD / 'romfs'
OUT = ROMFS / REL
OUT.parent.mkdir(parents=True, exist_ok=True)
source_bytes = SOURCE.read_bytes()
OUT.write_bytes(source_bytes)
if OUT.read_bytes() != source_bytes:
    raise SystemExit('original STORYFLOW.csv was not restored byte-for-byte')
rows = list(csv.reader(io.StringIO(source_bytes.decode('utf-8-sig'), newline='')))
conditions = {row[2]: row[3] for row in rows if len(row) > 3 and row[2] in ORIGINAL_CONDITIONS}
if conditions != ORIGINAL_CONDITIONS:
    raise SystemExit(f'original five-branch conditions differ from baseline: {conditions}')
manifest_path = PAYLOAD / 'patch-manifest.json'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
if manifest.get('version') != '0.1.9':
    raise SystemExit(f"expected baseline 0.1.9, got {manifest.get('version')}")
manifest['version'] = '0.1.11'
manifest['date'] = '2026-12-12'
manifest['runtime_tested'] = False
manifest['revision_note'] = 'Restores the original ending-plus-character-selection conditions for the five EV901 common-route interludes. Includes the original STORYFLOW.csv as an override so installing over v0.1.10 rolls back its selection-only behavior.'
manifest['artifact'] = {'filename': ZIP.name, 'runtime_tested': False}
manifest['payload_files'].append({'path': f'atmosphere/contents/{TITLE}/romfs/{REL}', 'source': 'original game STORYFLOW.csv; restores v0.1.10 override', 'source_sha256': sha256_bytes(source_bytes), 'patch_sha256': sha256_bytes(source_bytes), 'source_bytes': len(source_bytes), 'patch_bytes': len(source_bytes)})
install = PAYLOAD / '安装说明.txt'
install.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.11\n将 ZIP 内的 atmosphere 文件夹复制到 microSD 卡根目录，运行路径：sd:/atmosphere/contents/{TITLE}/romfs/。需安装更新 Title ID {UPDATE}{_ptp_config.value('text_data_94350a8367')}{TITLE}/。\n", encoding='utf-8', newline='')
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
        member_path = PurePosixPath(name)
        if member_path.is_absolute() or '..' in member_path.parts:
            raise SystemExit(f'unsafe ZIP member path: {name}')
    member = f'atmosphere/contents/{TITLE}/romfs/{REL}'
    if archive.read(member) != source_bytes:
        raise SystemExit('sealed ZIP does not contain the original STORYFLOW.csv bytes')
    sealed_manifest = json.loads(archive.read('patch-manifest.json').decode('utf-8'))
    payload_records = {row['path']: row for row in sealed_manifest['payload_files']}
    runtime_members = {name for name in names if name.startswith('atmosphere/')}
    if runtime_members != set(payload_records):
        raise SystemExit('manifest does not cover the runtime payload')
    for path, record in payload_records.items():
        data = archive.read(path)
        if len(data) != record['patch_bytes'] or sha256_bytes(data) != record['patch_sha256']:
            raise SystemExit(f'runtime payload hash mismatch: {path}')
    if len(names) != 180:
        raise SystemExit(f'expected 180 ZIP members, got {len(names)}')
with zipfile.ZipFile(V019) as previous, zipfile.ZipFile(V010) as changed_release, zipfile.ZipFile(ZIP) as restored:
    previous_names = set(previous.namelist())
    restored_names = set(restored.namelist())
    expected_storyflow_member = f'atmosphere/contents/{TITLE}/romfs/{REL}'
    if restored_names - previous_names != {expected_storyflow_member}:
        raise SystemExit('rollback package should add only the original STORYFLOW.csv override')
    if previous_names - restored_names:
        raise SystemExit('rollback package unexpectedly removed v0.1.9 members')
    for name in previous_names:
        if name in {'patch-manifest.json', '安装说明.txt'}:
            continue
        if previous.read(name) != restored.read(name):
            raise SystemExit(f'v0.1.9 payload changed unexpectedly: {name}')
    if changed_release.read(expected_storyflow_member) == source_bytes:
        raise SystemExit('v0.1.10 did not contain the selection-only STORYFLOW.csv expected for rollback')
    if restored.read(expected_storyflow_member) != source_bytes:
        raise SystemExit('rollback package does not supersede v0.1.10 with original STORYFLOW.csv')
receipt = {'version': '0.1.11', 'zip': str(ZIP), 'zip_sha256': sha256(ZIP), 'zip_bytes': ZIP.stat().st_size, 'members': 180, 'runtime_tested': False, 'changed_runtime_files': [REL], 'restored_storyflow_conditions': conditions, 'storyflow_sha256_matches_original': sha256_bytes(source_bytes) == EXPECTED_SOURCE_SHA256}
(BUILD / 'revision_receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
(BUILD / 'progress.md').write_text(_ptp_config.value('text_data_98530f05bc'), encoding='utf-8')
print(json.dumps(receipt, ensure_ascii=False, indent=2))
