from __future__ import annotations
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import Counter
import copy
import hashlib
import json
import shutil
import struct
import sys
import zipfile
from pathlib import Path
import UnityPy
import spookyhash
ROOT = Path(_ptp_config.value('input_a93c92f8cc'))
REPORTS = ROOT / 'reports'
OUTPUT_DIR = Path(_ptp_config.value('input_65f9e5bad7'))
BASE_REPORT = REPORTS / 'complete_release_2026-12-04_v0.3.6.json'
BASE_ZIP = OUTPUT_DIR / 'sins_of_KALEIDO_简体中文补丁_v0.3.6_20261204_完整Eden版.zip'
VERSION = '0.3.7'
DATE = '2026-12-04'
SCALE = 1.16
STAGE = ROOT / 'stage_font_geometry_2026-12-04_v0.3.7_from_v0.3.6_116_retry3'
PAYLOAD = STAGE / 'payload'
DOCUMENTS = STAGE / 'documents'
FONT_STAGE = STAGE / 'font_geometry'
CATALOG_BASELINE = STAGE / 'catalog_baseline'
PACKAGE = OUTPUT_DIR / f'sins_of_KALEIDO_简体中文补丁_v{VERSION}_{DATE}_完整Eden版.zip'
REPORT = REPORTS / f'complete_release_{DATE}_v{VERSION}.json'
GEOMETRY_REPORT = REPORTS / f'glyph_geometry_audit_{DATE}_v{VERSION}.json'
TMP_SCRIPT_ROOT = ROOT / 'scripts'
GEOMETRY_FIELDS = ('m_Width', 'm_Height', 'm_HorizontalBearingX', 'm_HorizontalBearingY')
sys.path.insert(0, str(TMP_SCRIPT_ROOT))
from build_font_replacements import SDF_TYPE_GUID, read_tree_node, save_container
import build_addressables_catalog_v2 as addressables

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def file_sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def f32(value: float) -> float:
    return struct.unpack('<f', struct.pack('<f', value))[0]

def file_ordinals(env) -> dict[str, int]:
    names = []
    for obj in env.objects:
        name = str(getattr(obj.assets_file, 'name', ''))
        if name not in names:
            names.append(name)
    return {name: index for index, name in enumerate(names)}

def stable_objects(env) -> dict[tuple[int, int, str], object]:
    ordinals = file_ordinals(env)
    result = {}
    for obj in env.objects:
        key = (ordinals[str(getattr(obj.assets_file, 'name', ''))], int(obj.path_id), obj.type.name)
        if key in result:
            raise ValueError(f'Ambiguous Unity object key: {key}')
        result[key] = obj
    return result

def stream_hashes(env) -> dict[str, str]:
    result = {}
    for container in env.files.values():
        for key, item in getattr(container, 'files', {}).items():
            if not hasattr(item, 'objects'):
                result[str(key)] = sha(bytes(item.bytes))
    return result

def extract_base() -> dict:
    if STAGE.exists() or PACKAGE.exists() or PACKAGE.with_suffix('.building').exists():
        raise FileExistsError('v0.3.7 stage or output package already exists')
    base_report = json.loads(BASE_REPORT.read_text(encoding='utf-8'))
    if base_report.get('status') != 'PASS' or base_report.get('runtime_tested') is not False:
        raise ValueError('v0.3.6 is not the expected static-verified baseline')
    expected_zip_sha = base_report['sha256'].lower()
    if file_sha(BASE_ZIP) != expected_zip_sha:
        raise ValueError('v0.3.6 package SHA-256 differs from its release report')
    STAGE.mkdir(parents=True)
    PAYLOAD.mkdir()
    DOCUMENTS.mkdir()
    with zipfile.ZipFile(BASE_ZIP, 'r') as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError('v0.3.6 ZIP integrity check failed')
        sums = {}
        for line in archive.read('SHA256SUMS.txt').decode('utf-8-sig').splitlines():
            if line.strip():
                digest, member = line.split(None, 1)
                sums[member.strip().lstrip('*')] = digest.lower()
        runtime_count = 0
        document_count = 0
        for name in names:
            if name.endswith('/'):
                continue
            data = archive.read(name)
            if name.startswith(('romfs/', 'exefs/')):
                if sums.get(name) != sha(data):
                    raise ValueError(f'Base package payload mismatch: {name}')
                out = PAYLOAD / Path(name)
                runtime_count += 1
            else:
                if '/' in name:
                    raise ValueError(f'Unexpected nested documentation path: {name}')
                out = DOCUMENTS / name
                document_count += 1
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
    if runtime_count != 90 or len(sums) != 90:
        raise ValueError(f'Unexpected v0.3.6 runtime payload: {runtime_count} files, {len(sums)} hashes')
    if document_count != 18:
        raise ValueError(f'Unexpected v0.3.6 documentation count: {document_count}')
    return {'base_package': str(BASE_ZIP), 'base_package_sha256': expected_zip_sha, 'runtime_payload_count': runtime_count, 'documentation_count': document_count, 'base_manifest': sums}

def edit_font_geometry(base_manifest: dict) -> dict:
    static_validation = json.loads((DOCUMENTS / 'FONT-STATIC-VALIDATION.json').read_text(encoding='utf-8'))
    expected_paths = [entry['romfs_path'] for entry in static_validation['stage_file_checks']]
    if len(expected_paths) != 36 or len(set(expected_paths)) != 36:
        raise ValueError(f'Expected 36 unique font-bearing resources, got {len(expected_paths)}')
    node = read_tree_node()
    output_files = []
    unchanged_resources = []
    empty_glyph_faces = 0
    total_faces = 0
    total_glyphs = 0
    for relative in expected_paths:
        source_path = PAYLOAD / 'romfs' / relative
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
        source = source_path.read_bytes()
        env = UnityPy.load(source)
        original = stable_objects(env)
        before_raw = {key: obj.get_raw_data() for key, obj in original.items()}
        original_streams = stream_hashes(env)
        original_ordinals = file_ordinals(env)
        modifications = {}
        face_rows = []
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour' or getattr(obj.serialized_type, 'script_id', None) != SDF_TYPE_GUID:
                continue
            old = obj.read_typetree(nodes=node)
            glyph_table = old.get('m_GlyphTable', [])
            total_faces += 1
            if not glyph_table:
                empty_glyph_faces += 1
                continue
            target = copy.deepcopy(old)
            allowed = Counter()
            changed_fields = 0
            for old_glyph, glyph in zip(old['m_GlyphTable'], target['m_GlyphTable']):
                metrics = glyph['m_Metrics']
                for field in GEOMETRY_FIELDS:
                    before = float(metrics[field])
                    after = f32(before * SCALE)
                    metrics[field] = after
                    before_bytes = struct.pack('<f', before)
                    after_bytes = struct.pack('<f', after)
                    if before_bytes != after_bytes:
                        allowed[before_bytes, after_bytes] += 1
                        changed_fields += 1
                if glyph['m_Metrics']['m_HorizontalAdvance'] != old_glyph['m_Metrics']['m_HorizontalAdvance']:
                    raise ValueError('Horizontal advance changed in working tree')
            if not changed_fields:
                raise ValueError(f'No glyph geometry changed in {relative}:{obj.path_id}')
            object_key = (original_ordinals[str(getattr(obj.assets_file, 'name', ''))], int(obj.path_id), obj.type.name)
            raw = before_raw[object_key]
            normalized = obj.save_typetree(old, nodes=node)
            wanted = obj.save_typetree(target, nodes=node)
            if len(raw) != len(normalized) or len(raw) != len(wanted):
                raise ValueError(f'Font object size changed: {relative}:{obj.path_id}')
            offsets = sorted({index // 4 * 4 for index, (left, right) in enumerate(zip(normalized, wanted)) if left != right})
            if len(offsets) != sum(allowed.values()):
                raise ValueError(f'Unexpected font fields changed: {relative}:{obj.path_id}')
            candidate_raw = bytearray(raw)
            for offset in offsets:
                old_bytes = normalized[offset:offset + 4]
                new_bytes = wanted[offset:offset + 4]
                if allowed[old_bytes, new_bytes] <= 0 or raw[offset:offset + 4] != old_bytes:
                    raise ValueError(f'Font raw precondition failed: {relative}:{obj.path_id}:{offset}')
                allowed[old_bytes, new_bytes] -= 1
                candidate_raw[offset:offset + 4] = new_bytes
            if any(allowed.values()):
                raise ValueError('Not all glyph metric fields were written')
            obj.set_raw_data(bytes(candidate_raw))
            modifications[object_key] = {'target': target, 'offsets': offsets, 'advance_before': [g['m_Metrics']['m_HorizontalAdvance'] for g in old['m_GlyphTable']]}
            face_rows.append({'path_id': int(obj.path_id), 'name': old.get('m_Name'), 'glyph_count': len(glyph_table), 'modified_float_fields': len(offsets), 'point_size': float(old['m_FaceInfo']['m_PointSize']), 'face_scale': float(old['m_FaceInfo']['m_Scale']), 'advances_unchanged': True})
            total_glyphs += len(glyph_table)
        if not modifications:
            unchanged_resources.append(relative)
            print(json.dumps({'font_resource': relative, 'faces': len(face_rows), 'status': 'no glyph geometry; unchanged'}), flush=True)
            continue
        candidate = save_container(env, source_path)
        target_path = FONT_STAGE / 'romfs' / relative
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(candidate)
        check = UnityPy.load(candidate)
        actual = stable_objects(check)
        if actual.keys() != before_raw.keys() or stream_hashes(check) != original_streams:
            raise ValueError(f'Object set or streamed texture changed: {relative}')
        for key, obj in actual.items():
            edit = modifications.get(key)
            if edit is None:
                if obj.get_raw_data() != before_raw[key]:
                    raise ValueError(f'Unrelated Unity object changed: {relative}:{key}')
                continue
            readback = obj.read_typetree(nodes=node)
            if readback != edit['target']:
                raise ValueError(f'Scaled glyph geometry readback mismatch: {relative}:{key}')
            advances_after = [g['m_Metrics']['m_HorizontalAdvance'] for g in readback['m_GlyphTable']]
            if advances_after != edit['advance_before']:
                raise ValueError(f'Glyph advances changed: {relative}:{key}')
            reconstructed = bytearray(obj.get_raw_data())
            for offset in edit['offsets']:
                reconstructed[offset:offset + 4] = before_raw[key][offset:offset + 4]
            if bytes(reconstructed) != before_raw[key]:
                raise ValueError(f'Reverse reconstruction failed: {relative}:{key}')
        output_files.append({'romfs_path': relative, 'source_sha256': sha(source), 'source_size': len(source), 'candidate_sha256': sha(candidate), 'candidate_size': len(candidate), 'tmp_font_faces': len(face_rows), 'faces': face_rows, 'non_font_objects_unchanged': True, 'atlas_streams_unchanged': True, 'advance_metrics_unchanged': True, 'reverse_reconstruction': True})
        print(json.dumps({'font_resource': relative, 'faces': len(face_rows), 'status': 'verified'}), flush=True)
    if len(output_files) + len(unchanged_resources) != 36 or total_faces != 62:
        raise ValueError(f'Unexpected font edit coverage: {len(output_files)} edited resources, {len(unchanged_resources)} unchanged resources, {total_faces} font faces')
    if total_glyphs != 257460:
        raise ValueError(f'Unexpected glyph count: {total_glyphs}')
    for item in output_files:
        candidate_path = FONT_STAGE / 'romfs' / item['romfs_path']
        target_path = PAYLOAD / 'romfs' / item['romfs_path']
        shutil.copy2(candidate_path, target_path)
    result = {'date': DATE, 'title': 'v0.3.7 TMP glyph geometry enlargement audit', 'baseline_release': 'v0.3.6_20261204', 'baseline_package_sha256': base_manifest['base_package_sha256'], 'runtime_tested': False, 'glyph_geometry_multiplier': SCALE, 'horizontal_advance_multiplier': 1.0, 'face_scale_multiplier': 1.0, 'component_font_sizes_changed': False, 'character_spacing_changed': False, 'line_metrics_changed': False, 'tmp_font_faces': total_faces, 'glyph_records': total_glyphs, 'empty_glyph_faces': empty_glyph_faces, 'font_resources': output_files, 'unchanged_resources_left_unchanged': unchanged_resources, 'checks': {'font_assets_reparsed': True, 'glyph_geometry_formula_float32_readback': True, 'horizontal_advances_unchanged': True, 'line_metrics_unchanged': True, 'component_resources_unchanged': True, 'texture_streams_unchanged': True, 'reverse_reconstruction': True}, 'note': 'Only TMP glyph quad width, height and horizontal bearings were multiplied by 1.16. Text advances, face scales, component font sizes, character spacing, atlases, line controls, story text and other runtime resources remain at the v0.3.6 values.'}
    write_json(GEOMETRY_REPORT, result)
    return result

def update_catalog() -> dict:
    print('Updating and checking Addressables catalog.', flush=True)
    catalog_path = PAYLOAD / 'romfs/Data/StreamingAssets/aa/catalog.bin'
    catalog_hash_path = catalog_path.with_name('catalog.hash')
    original_catalog = catalog_path.read_bytes()
    CATALOG_BASELINE.mkdir(parents=True)
    staged_bundles = sorted((FONT_STAGE / 'romfs').rglob('*.bundle'))
    with zipfile.ZipFile(BASE_ZIP, 'r') as base_archive:
        for candidate in staged_bundles:
            relative = candidate.relative_to(FONT_STAGE).as_posix()
            original_member = relative
            try:
                original_bytes = base_archive.read(original_member)
            except KeyError as error:
                raise FileNotFoundError(f'Base package bundle missing: {original_member}') from error
            original = CATALOG_BASELINE / candidate.name
            original.write_bytes(original_bytes)
    updated_catalog, audit = addressables.build_candidate(original_catalog, CATALOG_BASELINE, [FONT_STAGE / 'romfs'])
    if audit['unlisted_bundle_count'] or not audit['only_crc_size_fields_changed']:
        raise ValueError('Addressables candidate contains unmapped resources or unexpected catalog changes')
    catalog_path.write_bytes(updated_catalog)
    catalog_hash = spookyhash.hash128(updated_catalog).to_bytes(16, 'little').hex().encode('ascii')
    catalog_hash_path.write_bytes(catalog_hash)
    if catalog_hash_path.read_bytes() != catalog_hash:
        raise ValueError('Addressables catalog hash readback failed')
    verified = []
    catalog_bytes = catalog_path.read_bytes()
    for bundle_path in sorted((PAYLOAD / 'romfs').rglob('*.bundle')):
        fingerprint = addressables.bundle_fingerprint(bundle_path)
        matches = addressables.find_bundle_records(catalog_bytes, bundle_path.name)
        if not matches:
            raise ValueError(f'Bundle missing from catalog: {bundle_path.name}')
        for record in matches:
            if record['catalog_crc32'] != fingerprint['payload_crc32'] or record['catalog_bundle_size'] != fingerprint['file_size']:
                raise ValueError(f'Catalog CRC/size mismatch: {bundle_path.name}')
        verified.append(bundle_path.name)
    if len(verified) != 71:
        raise ValueError(f'Expected 71 catalog bundles, verified {len(verified)}')
    return {'audit': audit, 'catalog_bundle_files_verified': len(verified), 'catalog_hash_verified': True}

def payload_entries() -> list[dict]:
    entries = []
    for folder in ('exefs', 'romfs'):
        for path in sorted((PAYLOAD / folder).rglob('*')):
            if path.is_file():
                relative = path.relative_to(PAYLOAD).as_posix()
                entries.append({'path': relative, 'size': path.stat().st_size, 'sha256': file_sha(path)})
    if len(entries) != 90:
        raise ValueError(f'Expected 90 runtime files after font edit, got {len(entries)}')
    return entries

def update_documents(entries: list[dict], geometry_report: dict, catalog_report: dict, base_manifest: dict) -> None:
    manifest_path = DOCUMENTS / 'patch_manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest.update({'patch_version': VERSION, 'release_date': DATE, 'artifact': {**manifest.get('artifact', {}), 'filename': PACKAGE.name, 'bytes': None, 'sha256': None, 'package_hash_recorded_in': str(REPORT), 'runtime_tested': False}, 'payloads': entries, 'runtime_payload_count': len(entries), 'base_release': 'v0.3.6_20261204', 'base_package_sha256': base_manifest['base_package_sha256'], 'built_from_release': 'v0.3.6_20261204', 'runtime_tested': False, 'catalog_bundles_verified': catalog_report['catalog_bundle_files_verified'], 'typography': {**manifest.get('typography', {}), 'glyph_geometry_multiplier': SCALE, 'horizontal_advance_multiplier': 1.0, 'original_tmp_face_scales_preserved': True, 'shared_source_glyph_advances_preserved': True, 'component_font_sizes_unchanged': True, 'character_spacing_values_unchanged': True, 'weight_assignments': manifest.get('typography', {}).get('weight_assignments', {})}, 'catalog_checks': {**manifest.get('catalog_checks', {}), 'catalog_hash_verified': True, 'catalog_records_verified': 71, 'font_geometry_catalog_records_updated': catalog_report['audit']['updated_bundle_count']}, 'checks': {**manifest.get('checks', {}), 'glyph_geometry_readback': True, 'glyph_advance_preservation': True, 'catalog_crc_size_checked_against_71_staged_bundles': True, 'runtime_tested': False}, 'known_limitations': list(dict.fromkeys([*manifest.get('known_limitations', []), 'The 1.16x glyph geometry change is statically verified; runtime rendering and the reported startup freeze remain unverified.', 'Soft-wrap breaks and component spacing are carried forward unchanged from v0.3.6.']))})
    write_json(manifest_path, manifest)
    write_json(DOCUMENTS / 'GLYPH-GEOMETRY-AUDIT.json', geometry_report)
    typography_path = DOCUMENTS / 'TYPOGRAPHY-AUDIT.json'
    typography = json.loads(typography_path.read_text(encoding='utf-8'))
    typography['title'] = 'Noto SC glyph geometry 1.16x audit'
    typography['date'] = DATE
    typography['runtime_tested'] = False
    typography['glyph_geometry_multiplier'] = SCALE
    typography['horizontal_advance_multiplier'] = 1.0
    typography['face_scale_multiplier'] = 1.0
    typography['component_font_sizes_unchanged'] = True
    typography['character_spacing_values_unchanged'] = True
    typography['glyph_geometry_revision'] = {'audit': 'GLYPH-GEOMETRY-AUDIT.json', 'tmp_font_faces': geometry_report['tmp_font_faces'], 'glyph_records': geometry_report['glyph_records'], 'font_resources': len(geometry_report['font_resources']), 'advance_metrics_unchanged': True, 'runtime_tested': False}
    write_json(typography_path, typography)
    runtime = {'runtime_tested': False, 'status': '静态字形几何校验通过；尚未启动游戏验证画面。', 'date': DATE, 'font_geometry_multiplier': SCALE, 'unverified': ['startup freeze', 'nameplate rendering', 'voice settings names', 'glyph overlap and clipping', 'soft-wrap rendering']}
    write_json(DOCUMENTS / 'RUNTIME-VALIDATION.json', runtime)
    (DOCUMENTS / 'SHA256SUMS.txt').write_text(''.join((f"{entry['sha256']}  {entry['path']}\n" for entry in entries)), encoding='utf-8')
    readme = (DOCUMENTS / 'README.txt').read_text(encoding='utf-8-sig')
    readme = readme.replace('v0.3.6', 'v0.3.7')
    readme += _ptp_config.value('text_data_4e823b985c')
    (DOCUMENTS / 'README.txt').write_text(readme, encoding='utf-8')

def verify_payload(entries: list[dict], base_manifest: dict) -> list[str]:
    expected = {entry['path']: entry['sha256'] for entry in entries}
    actual_paths = {path.relative_to(PAYLOAD).as_posix() for folder in ('exefs', 'romfs') for path in (PAYLOAD / folder).rglob('*') if path.is_file()}
    if actual_paths != set(expected):
        raise ValueError(f'Runtime path set changed: missing={set(expected) - actual_paths}, extra={actual_paths - set(expected)}')
    changed = []
    for path, digest in expected.items():
        absolute = PAYLOAD / path
        if file_sha(absolute) != digest:
            raise ValueError(f'Payload hash mismatch: {path}')
        old = base_manifest['base_manifest'].get(path)
        if old != digest:
            changed.append(path)
    allowed = {'romfs/' + item['romfs_path'] for item in json.loads(GEOMETRY_REPORT.read_text(encoding='utf-8'))['font_resources']}
    allowed.update({'romfs/Data/StreamingAssets/aa/catalog.bin', 'romfs/Data/StreamingAssets/aa/catalog.hash'})
    if set(changed) != allowed:
        raise ValueError(f'Unexpected payload changes: {set(changed) ^ allowed}')
    return sorted(changed)

def package(entries: list[dict]) -> dict:
    if PACKAGE.exists() or PACKAGE.with_suffix('.building').exists():
        raise FileExistsError(PACKAGE)
    doc_members = {path.name: path.read_bytes() for path in DOCUMENTS.iterdir() if path.is_file()}
    building = PACKAGE.with_suffix('.building')
    with zipfile.ZipFile(building, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for entry in entries:
            archive.write(PAYLOAD / entry['path'], entry['path'])
        for name, data in sorted(doc_members.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(building, 'r') as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError('Final ZIP CRC or duplicate-name check failed')
        if len([name for name in names if name.startswith(('romfs/', 'exefs/'))]) != 90:
            raise ValueError('Final ZIP runtime entry count failed')
        for entry in entries:
            if sha(archive.read(entry['path'])) != entry['sha256']:
                raise ValueError(f"Packaged payload readback mismatch: {entry['path']}")
        manifest = json.loads(archive.read('patch_manifest.json'))
        package_sums = archive.read('SHA256SUMS.txt').decode('utf-8').splitlines()
        if len(package_sums) != 90 or len(manifest['payloads']) != 90:
            raise ValueError('Final package manifests do not list 90 runtime entries')
    building.replace(PACKAGE)
    return {'package': str(PACKAGE), 'bytes': PACKAGE.stat().st_size, 'sha256': file_sha(PACKAGE), 'zip_members': len(names), 'runtime_payload_count': len(entries), 'documentation_count': len(doc_members), 'status': 'PASS', 'runtime_tested': False}

def main() -> None:
    base = extract_base()
    print(json.dumps({'base_package_verified': True, 'runtime_payload_count': base['runtime_payload_count']}), flush=True)
    geometry = edit_font_geometry(base)
    catalog = update_catalog()
    print(json.dumps({'catalog_verified': True, 'bundle_files': catalog['catalog_bundle_files_verified']}), flush=True)
    entries = payload_entries()
    changed = verify_payload(entries, base)
    update_documents(entries, geometry, catalog, base)
    (DOCUMENTS / 'SHA256SUMS.txt').write_text(''.join((f"{entry['sha256']}  {entry['path']}\n" for entry in entries)), encoding='utf-8')
    package_result = package(entries)
    print(json.dumps({'package_created': package_result['package'], 'sha256': package_result['sha256']}), flush=True)
    report = {**package_result, 'date': DATE, 'base_release': 'v0.3.6_20261204', 'base_package_sha256': base['base_package_sha256'], 'payload_root': str(PAYLOAD), 'documents_root': str(DOCUMENTS), 'changed_payloads': changed, 'glyph_geometry': geometry, 'catalog': catalog, 'checks': {'base_package_sha256_verified': True, 'all_90_base_payload_hashes_verified': True, 'font_asset_readback': True, 'glyph_advances_preserved': True, 'TMP_font_face_count': geometry['tmp_font_faces'], 'glyph_record_count': geometry['glyph_records'], 'catalog_71_bundles_verified': catalog['catalog_bundle_files_verified'], 'only_expected_font_payloads_and_catalog_changed': True, 'texts_and_soft_wraps_preserved': True, 'runtime_tested': False}}
    write_json(REPORT, report)
    print(json.dumps({'status': package_result['status'], 'package': package_result['package'], 'sha256': package_result['sha256'], 'bytes': package_result['bytes'], 'changed_payload_count': len(changed), 'font_resources': len(geometry['font_resources']), 'tmp_font_faces': geometry['tmp_font_faces'], 'glyph_records': geometry['glyph_records'], 'catalog_updated_bundles': catalog['audit']['updated_bundle_count'], 'report': str(REPORT), 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
