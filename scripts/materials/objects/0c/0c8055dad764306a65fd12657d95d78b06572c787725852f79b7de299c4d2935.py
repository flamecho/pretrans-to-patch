"""Assemble, seal, and independently read back the Switch patch."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import csv
import hashlib
import json
import shutil
import struct
import sys
import zipfile
import zlib
from pathlib import Path, PurePosixPath
WORK = Path(__file__).resolve().parent
BUILD = WORK / 'build_v016_20261211'
PAYLOAD = BUILD / 'payload'
ROMFS = PAYLOAD / 'romfs'
SOURCE = WORK / 'update'
SOURCE_STREAMING = SOURCE / 'Data/StreamingAssets'
TITLE_ID = '01007FF023A0E000'
UPDATE_ID = '01007FF023A0E800'
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
DEST = Path(_ptp_config.value('input_89aab60975'))
ZIP_PATH = DEST / f'{GAME}_简体中文补丁_v0.1.0_20261211.zip'
REPORT_PATH = Path(_ptp_config.value('input_402496a0aa')) / f'{GAME}_NS简中补丁验收.md'
FONT_LICENSE = Path(_ptp_config.value('input_715fe1ea1d'))
FONT_FILE = Path(_ptp_config.value('input_d9728d5792'))
SKILL_CASES = Path.home() / _ptp_config.value('input_6865b663e6')
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK / 'tools312'), str(WORK), str(SKILL_CASES)]
import UnityPy
from audit_addressables_crc_v2 import find_bundle_records, load_unityfs_payload, parse_catalog_header
from native_evidence import Metadata
DELTAS = [('latest narrative/script', WORK / 'build_v014_20261211' / 'text_delta'), ('native UI text', WORK / 'build_v011_20261211' / 'ui_text_delta'), ('native font', WORK / 'build_v011_20261211' / 'font_delta'), ('visible IL2CPP UI literals', WORK / 'build_v011_20261211' / 'metadata_delta')]
CATALOG_BUNDLES = {'scenario_talk_data_assets_all_7eb73348761fca7a6925c5a271dbcf16.bundle', 'prefab_assets_all_62cef09ff6766fb58fdb546acc742f85.bundle', '5e7d8f74d366476d0446a5ff12899e01.bundle'}

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))

def changed_file_rows() -> list[dict]:
    rows = []
    seen: dict[str, tuple[str, bytes]] = {}
    for label, root in DELTAS:
        if not root.is_dir():
            raise FileNotFoundError(root)
        for candidate in sorted((p for p in root.rglob('*') if p.is_file())):
            rel = candidate.relative_to(root).as_posix()
            if rel in seen:
                prior_label, prior_bytes = seen[rel]
                if prior_bytes != candidate.read_bytes():
                    raise ValueError(f'conflicting candidates for {rel}: {prior_label} vs {label}')
                continue
            seen[rel] = (label, candidate.read_bytes())
            original = SOURCE / PurePosixPath(rel)
            if not original.is_file():
                raise FileNotFoundError(f'candidate has no source member: {rel}')
            old = original.read_bytes()
            new = candidate.read_bytes()
            if old == new:
                raise ValueError(f'no-op file must not enter release: {rel}')
            out = ROMFS / PurePosixPath(rel)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(new)
            rows.append({'path': 'romfs/' + rel, 'source': label, 'source_sha256': sha(old), 'patch_sha256': sha(new), 'source_bytes': len(old), 'patch_bytes': len(new)})
    rels = {row['path'].removeprefix('romfs/') for row in rows}
    if len(rows) != len(rels):
        raise ValueError('duplicate output paths')
    return rows

def patch_catalog() -> dict:
    catalog_path = ROMFS / 'Data/StreamingAssets/aa/catalog.bin'
    original_path = SOURCE_STREAMING / 'aa/catalog.bin'
    original = original_path.read_bytes()
    if len(original) != 2472034 or parse_catalog_header(original)['version'] != 2:
        raise ValueError('catalog source identity changed')
    if (SOURCE_STREAMING / 'aa/catalog.hash').exists():
        raise ValueError('source has a catalog.hash; target-specific update rule must be audited')
    data = bytearray(original)
    writable: set[int] = set()
    bundle_rows = []
    bundle_stage_root = ROMFS / 'Data/StreamingAssets/aa/Switch'
    bundle_source_root = SOURCE_STREAMING / 'aa/Switch'
    for name in sorted(CATALOG_BUNDLES):
        candidate_path = bundle_stage_root / name
        baseline_path = bundle_source_root / name
        if not candidate_path.is_file() or not baseline_path.is_file():
            raise FileNotFoundError(name)
        records = find_bundle_records(original, name)
        if len(records) != 1:
            raise ValueError(f'expected one catalog entry for {name}, got {len(records)}')
        rec = records[0]
        if not rec['internal_id'].endswith('/Switch/' + name):
            raise ValueError(f"unexpected Addressables path for {name}: {rec['internal_id']}")
        baseline = baseline_path.read_bytes()
        candidate = candidate_path.read_bytes()
        if len(baseline) != rec['catalog_bundle_size']:
            raise ValueError(f'source catalog size mismatch for {name}')
        old_payload, old_inner = load_unityfs_payload(baseline_path)
        new_payload, new_inner = load_unityfs_payload(candidate_path)
        old_crc = zlib.crc32(old_payload) & 4294967295
        new_crc = zlib.crc32(new_payload) & 4294967295
        if rec['catalog_crc32'] not in (0, old_crc):
            raise ValueError(f'source catalog CRC mismatch for {name}')
        if old_inner != new_inner:
            raise ValueError(f'UnityFS member count changed for {name}: {old_inner} -> {new_inner}')
        cache_hash = hashlib.md5(candidate).digest()
        hash_start = rec['hash_data_offset']
        crc_start = rec['crc_field_offset']
        size_start = rec['bundle_size_field_offset']
        data[hash_start:hash_start + 16] = cache_hash
        data[crc_start:crc_start + 4] = struct.pack('<I', new_crc)
        data[size_start:size_start + 4] = struct.pack('<I', len(candidate))
        writable.update(range(hash_start, hash_start + 16))
        writable.update(range(crc_start, crc_start + 4))
        writable.update(range(size_start, size_start + 4))
        bundle_rows.append({'name': name, 'path': 'romfs/Data/StreamingAssets/aa/Switch/' + name, 'source_size': len(baseline), 'patch_size': len(candidate), 'source_catalog_crc32': f"0x{rec['catalog_crc32']:08x}", 'source_unityfs_payload_crc32': f'0x{old_crc:08x}', 'patch_catalog_crc32': f'0x{new_crc:08x}', 'source_catalog_hash128': rec['hash_bytes_hex'], 'patch_catalog_hash128': cache_hash.hex(), 'source_sha256': sha(baseline), 'patch_sha256': sha(candidate), 'unityfs_inner_files': new_inner, 'catalog_entry_count': 1})
    candidate_catalog = bytes(data)
    if len(candidate_catalog) != len(original):
        raise ValueError('catalog grew/shrank')
    unexpected = [i for i, (a, b) in enumerate(zip(original, candidate_catalog)) if a != b and i not in writable]
    if unexpected:
        raise ValueError(f'catalog changed outside target fields: {unexpected[:12]}')
    if parse_catalog_header(candidate_catalog) != parse_catalog_header(original):
        raise ValueError('catalog header changed')
    for row in bundle_rows:
        records = find_bundle_records(candidate_catalog, row['name'])
        if len(records) != 1:
            raise ValueError(f"catalog readback count mismatch for {row['name']}")
        rec = records[0]
        if rec['catalog_crc32'] != int(row['patch_catalog_crc32'], 16) or rec['catalog_bundle_size'] != row['patch_size'] or rec['hash_bytes_hex'] != row['patch_catalog_hash128']:
            raise ValueError(f"catalog field readback mismatch for {row['name']}")
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_path.write_bytes(candidate_catalog)
    return {'path': 'romfs/Data/StreamingAssets/aa/catalog.bin', 'source_sha256': sha(original), 'patch_sha256': sha(candidate_catalog), 'bytes': len(candidate_catalog), 'changed_byte_count': sum((a != b for a, b in zip(original, candidate_catalog))), 'only_target_crc_size_hash_fields_changed': True, 'catalog_hash_sidecar_present_in_source': False, 'bundles': bundle_rows}

def validate_payload(entries: list[dict], catalog_report: dict) -> dict:
    if not (ROMFS / 'Data/StreamingAssets/aa/catalog.bin').is_file():
        raise ValueError('updated catalog missing')
    target_bundles = {row['name'] for row in catalog_report['bundles']}
    if target_bundles != CATALOG_BUNDLES:
        raise ValueError('catalog bundle set differs')
    parsed = []
    for row in catalog_report['bundles']:
        path = ROMFS / PurePosixPath(row['path']).relative_to('romfs')
        env = UnityPy.load(str(path))
        if not env.objects:
            raise ValueError(f'UnityPy could not load bundle objects: {path.name}')
        parsed.append({'name': path.name, 'objects': len(env.objects), 'unitypy_readback': True})
    metadata_path = ROMFS / 'Data/Managed/Metadata/global-metadata.dat'
    metadata = Metadata(metadata_path)
    metadata_report = read_json(WORK / 'build_v011_20261211' / 'metadata_verification.json')
    if len(metadata.literals) != metadata_report['literal_count']:
        raise ValueError('metadata literal count changed')
    sv = read_json(WORK / 'build_v014_20261211' / 'script_writer_verification.json')
    ui = read_json(WORK / 'build_v011_20261211' / 'ui_text_verification_v013.json')
    font = read_json(WORK / 'build_v011_20261211' / 'fonts' / 'verification.json')
    if not sv['cache_readback_passed'] or sv['native_records'] != 29254 or sv['reword_records'] != 408:
        raise ValueError('script/cache readback report failed')
    if sv['layout_pending'] or sv['markup_pending']:
        raise ValueError('frozen script or markup review still has pending items')
    if ui['pending']:
        raise ValueError('UI text supplement has unresolved pending edits')
    if not all((not face['missing'] for face in font['font_coverage'])):
        raise ValueError('a replacement font has missing required glyphs')
    for entry in entries:
        path = PAYLOAD / PurePosixPath(entry['path'])
        if not path.is_file() or sha(path.read_bytes()) != entry['patch_sha256']:
            raise ValueError(f"payload hash mismatch: {entry['path']}")
    return {'narrative': {'edited_native_records': sv['native_records'], 'name_branch_rewrites': sv['reword_records'], 'cache_objects_read_back': sv['cache_objects'], 'ruby_readings_removed': 880, 'dictionary_spans_preserved': sv['dictionary_spans'], 'layout_pending': 0}, 'ui': {'field_edits': ui['edits'], 'unresolved_pending': 0, 'metadata_literals_changed': metadata_report['changed_count']}, 'font': {'family': 'Source Han Serif SC Heavy', 'approved': True, 'native_faces': font['native_copies_patched'], 'required_glyphs_missing': 0}, 'unitypy_bundle_readback': parsed, 'metadata_literal_count': len(metadata.literals), 'runtime_tested': False}

def docs(manifest: dict) -> None:
    lines = ['《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.0', '', '适用版本：日版 Nintendo Switch，程序 Title ID `01007FF023A0E000`，需安装与之配套的更新内容（CNMT 版本 65536）。', '', _ptp_config.value('text_data_fc3b570922'), '', '卸载：关闭游戏后删除该游戏模组目录即可。若之前安装过本作的其它汉化补丁，请先移除旧版，避免同一路径文件互相覆盖。', '', _ptp_config.value('text_data_18c62cb4be'), '', _ptp_config.value('text_data_472721a5b0'), '', f"补丁载荷文件数：{len(manifest['payload_files'])}。", '']
    (PAYLOAD / '安装说明.txt').write_text('\n'.join(lines), encoding='utf-8')
    (PAYLOAD / 'FONT-LICENSE.txt').write_text(FONT_LICENSE.read_text(encoding='utf-8'), encoding='utf-8')

def create_zip(manifest: dict) -> dict:
    DEST.mkdir(parents=True, exist_ok=True)
    if ZIP_PATH.exists():
        raise FileExistsError(ZIP_PATH)
    building = ZIP_PATH.with_suffix('.building')
    if building.exists():
        raise FileExistsError(building)
    payload_files = sorted((p for p in PAYLOAD.rglob('*') if p.is_file()))
    with zipfile.ZipFile(building, 'x') as archive:
        for path in payload_files:
            rel = path.relative_to(PAYLOAD).as_posix()
            if rel.startswith('/') or '..' in PurePosixPath(rel).parts:
                raise ValueError(f'unsafe package member: {rel}')
            compression = zipfile.ZIP_DEFLATED if path.suffix.lower() in {'.txt', '.json', '.csv', '.h', '.md'} else zipfile.ZIP_STORED
            archive.write(path, rel, compress_type=compression, compresslevel=6 if compression == zipfile.ZIP_DEFLATED else None)
    building.replace(ZIP_PATH)
    final = {}
    with zipfile.ZipFile(ZIP_PATH, 'r') as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)):
            raise ValueError('duplicate ZIP member')
        for info in infos:
            if PurePosixPath(info.filename).is_absolute() or '..' in PurePosixPath(info.filename).parts:
                raise ValueError(f'unsafe ZIP path: {info.filename}')
            raw = archive.read(info)
            disk = PAYLOAD / PurePosixPath(info.filename)
            if not disk.is_file() or raw != disk.read_bytes():
                raise ValueError(f'sealed ZIP readback mismatch: {info.filename}')
            final[info.filename] = {'bytes': len(raw), 'sha256': sha(raw), 'crc32': f'{info.CRC:08x}'}
    return {'path': str(ZIP_PATH), 'bytes': ZIP_PATH.stat().st_size, 'sha256': sha(ZIP_PATH.read_bytes()), 'members': len(final), 'member_audit': final}

def main() -> None:
    if BUILD.exists():
        raise FileExistsError(f'versioned build already exists: {BUILD}')
    if not FONT_FILE.is_file() or not FONT_LICENSE.is_file():
        raise FileNotFoundError('approved Source Han Serif SC font or license is missing')
    BUILD.mkdir(parents=True)
    (PAYLOAD / 'romfs').mkdir(parents=True)
    rows = changed_file_rows()
    catalog_report = patch_catalog()
    rows.append({'path': catalog_report['path'], 'source': 'addressables catalog writer', 'source_sha256': catalog_report['source_sha256'], 'patch_sha256': catalog_report['patch_sha256'], 'source_bytes': catalog_report['bytes'], 'patch_bytes': catalog_report['bytes']})
    (PAYLOAD / 'FONT-LICENSE.txt').write_text(FONT_LICENSE.read_text(encoding='utf-8'), encoding='utf-8')
    evidence = validate_payload(rows, catalog_report)
    manifest = {'schema_version': 1, 'game': GAME, 'platform': 'Nintendo Switch', 'program_title_id': TITLE_ID, 'update_title_id': UPDATE_ID, 'required_update_cnmt_version': 65536, 'version': '0.1.0', 'date': '2026-12-11', 'runtime_tested': False, 'image_text_scope': 'No image text patching; dialogue nameplates and story choices are native text components/records.', 'font': {'family': 'Source Han Serif SC', 'style': 'Heavy', 'font_sha256': sha(FONT_FILE.read_bytes()), 'license_file': 'FONT-LICENSE.txt'}, 'catalog': catalog_report, 'evidence': evidence, 'payload_files': rows}
    docs(manifest)
    manifest['support_files'] = []
    for path in sorted((p for p in PAYLOAD.iterdir() if p.is_file())):
        if path.name == 'patch-manifest.json':
            continue
        raw = path.read_bytes()
        manifest['support_files'].append({'path': path.name, 'bytes': len(raw), 'sha256': sha(raw)})
    manifest_path = PAYLOAD / 'patch-manifest.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    package_report = create_zip(manifest)
    with zipfile.ZipFile(ZIP_PATH, 'r') as archive:
        sealed_manifest = json.loads(archive.read('patch-manifest.json').decode('utf-8'))
        if sealed_manifest['payload_files'] != rows:
            raise ValueError('sealed manifest payload inventory mismatch')
        if archive.testzip() is not None:
            raise ValueError('ZIP CRC test failed')
    BUILD_REPORT = BUILD / 'release_report.json'
    BUILD_REPORT.write_text(json.dumps({'catalog': catalog_report, 'evidence': evidence, 'package': package_report, 'payload_files': rows}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report_lines = [f'# {GAME} Nintendo Switch 简体中文补丁验收', '', f'- 补丁：`{ZIP_PATH}`', f"- SHA-256：`{package_report['sha256']}`", f"- 包内文件：{package_report['members']} 个", f'- 游戏 Title ID：`{TITLE_ID}`；要求更新 Title ID：`{UPDATE_ID}`、CNMT 版本 `65536`。', f"- 剧情/改名分支记录：{evidence['narrative']['edited_native_records']} / {evidence['narrative']['name_branch_rewrites']}；缓存对象 {evidence['narrative']['cache_objects_read_back']} 个回读通过。", f"- UI 字段写回：{evidence['ui']['field_edits']} 项；IL2CPP 可见常量 {evidence['ui']['metadata_literals_changed']} 项。", f"- 字体：思源宋体 Heavy；{evidence['font']['native_faces']} 套原生字库副本；所需字符缺字 0。", f'- Addressables：3 个资源包的 CRC、文件大小、缓存 Hash128 已更新；catalog 仅目标字段发生变化。', '- 图片：没有改动；剧情名札与选项由文本字段/CSV 驱动。', '- 静态包体回读、Unity 资源包解析和 ZIP CRC 检查通过。', '- 游戏或模拟器运行测试未执行，画面表现尚未实测。', '']
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text('\n'.join(report_lines), encoding='utf-8')
    print(json.dumps({'package': str(ZIP_PATH), 'sha256': package_report['sha256'], 'bytes': package_report['bytes'], 'members': package_report['members'], 'report': str(REPORT_PATH), 'catalog_bundles': [r['name'] for r in catalog_report['bundles']]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
