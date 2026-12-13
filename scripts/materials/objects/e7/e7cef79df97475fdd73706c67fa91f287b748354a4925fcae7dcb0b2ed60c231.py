from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import spookyhash
ROOT = Path(__file__).resolve().parents[1]
TITLE_ID = '010090802801A000'
BUILD_ID = 'aef1fb44a4223fba3cc364199ce3aa67'
PATCH_VERSION = '0.3.0'
SOURCE_ROOT = ROOT / 'source_unpack'
SOURCE_ASSETS = SOURCE_ROOT / 'source_assets'
FONT_STAGE = ROOT / 'stage_fonts_2026-12-01_v9_compact'
STORY_STAGE = ROOT / 'stage_story_bundles_2026-12-01_v4_fuzzy'
UI_STAGE = ROOT / 'stage_visible_ui_2026-12-01_v5'
NATIVE_BASE_STAGE = ROOT / 'stage_static_native_context_2026-12-01_v3'
NATIVE_STAGE = ROOT / 'stage_static_native_storylog_2026-12-01_v4'
IPS_STAGE = ROOT / 'stage_switch_ips32_2026-12-01_v4'
REPORTS = ROOT / 'reports'
OUTPUT_DIR = Path(_ptp_config.value('input_f65fd15d28'))
OUTPUT_ZIP = OUTPUT_DIR / 'sins_of_KALEIDO_简体中文补丁_v0.3.0_20261201.zip'
PARTIAL_ZIP = OUTPUT_DIR / 'sins_of_KALEIDO_简体中文补丁_v0.3.0_20261201.building'
CATALOG_AUDIT = REPORTS / 'catalog_release_2026-12-01_v8_final.json'
ACCEPTANCE = REPORTS / '补丁验收_2026-12-01_v8_final.md'
RELEASE_DIFF = OUTPUT_DIR / 'v0.3.0_release_manifest.json'
CHECKSUM_MEMBER = 'SHA256SUMS.txt'
FONT_AUDIT_MEMBER = 'FONT-AUDIT.json'
TRANSLATION_AUDIT_MEMBER = 'TRANSLATION-AUDIT.json'
RUNTIME_PREFIX = f'atmosphere/contents/{TITLE_ID}/'
ROMFS_PREFIX = RUNTIME_PREFIX + 'romfs/'

def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))

def unity_hash(data: bytes) -> bytes:
    return spookyhash.hash128(data).to_bytes(16, 'little')

def add_stage(root: Path, romfs_root: Path, archive_files: dict, reason: str) -> None:
    if not romfs_root.is_dir():
        raise FileNotFoundError(romfs_root)
    for path in sorted(romfs_root.rglob('*')):
        if path.is_file():
            member = f'{ROMFS_PREFIX}{path.relative_to(romfs_root).as_posix()}'
            add_path(archive_files, member, path, reason)

def add_path(archive_files: dict, member: str, path: Path, reason: str) -> None:
    if member in archive_files:
        raise ValueError(f'Duplicate payload path: {member}')
    archive_files[member] = {'path': path, 'data': None, 'reason': reason}

def add_data(archive_files: dict, member: str, data: bytes, reason: str) -> None:
    if member in archive_files:
        raise ValueError(f'Duplicate payload path: {member}')
    archive_files[member] = {'path': None, 'data': data, 'reason': reason}

def payload_bytes(item: dict) -> bytes:
    return item['data'] if item['data'] is not None else item['path'].read_bytes()

def validate_stage_files(font_manifest: dict, story_manifest: dict, ui_manifest: dict) -> None:
    if font_manifest.get('complete') is not True or font_manifest.get('runtime_tested') is not False:
        raise ValueError('Font stage is incomplete or claims an unperformed runtime test')
    if font_manifest.get('readback', {}).get('errors'):
        raise ValueError('Font independent readback contains errors')
    if not font_manifest['readback'].get('all_staged_fonts_reparsed') or not font_manifest['readback'].get('all_expected_object_sets_preserved'):
        raise ValueError('Font stage readback did not pass')
    if font_manifest.get('scan', {}).get('tmp_font_instances') != 62 or font_manifest.get('font_object_count') != 21:
        raise ValueError('Font stage inventory differs from the audited 62 TMP / 21 Unity Font objects')
    for item in font_manifest['files']:
        path = FONT_STAGE / 'romfs' / item['romfs_path']
        if not path.is_file() or sha_file(path) != item['staged_sha256']:
            raise ValueError(f'Font stage file hash mismatch: {path}')
    if story_manifest.get('runtime_tested') is not False or story_manifest.get('packaged') is not False:
        raise ValueError('Story stage has an unexpected runtime/package status')
    if story_manifest.get('staged_file_count') != 39 or story_manifest.get('planned_story_fields') != 34123:
        raise ValueError('Story stage inventory differs from the verified candidate')
    for item in story_manifest['files']:
        path = STORY_STAGE / 'romfs' / PurePosixPath(item['path'])
        if not path.is_file() or sha_file(path) != item['staged_sha256']:
            raise ValueError(f'Story stage file hash mismatch: {path}')
    if ui_manifest.get('runtime_tested') is not False or len(ui_manifest.get('files', [])) != 11:
        raise ValueError('Visible UI stage inventory differs from the 11-scene candidate')
    sys.path.insert(0, str(ROOT / 'scripts'))
    import build_visible_ui_translation_stage as ui_builder
    for item in ui_manifest['files']:
        path = Path(item['destination'])
        if not path.is_file():
            raise FileNotFoundError(path)
        ui_builder.verify_file(path, item)

def verify_fonts_cover_text(font_manifest: dict, native_report: dict, ui_manifest: dict) -> dict:
    import UnityPy
    import build_font_replacements as font_builder
    texts = [item['target'] for item in native_report['visible_ui_literals']]
    for file_record in ui_manifest['files']:
        texts.extend((item['target'] for item in file_record.get('translations', [])))
    markup = re.compile('<[^>]*>|#s\\d+|\\{[^{}]*\\}')
    required = {ord(char) for value in texts for char in markup.sub('', value) if char not in '\r\n\t'}
    face_glyphs: dict[str, set[int]] = {}
    for path in (FONT_STAGE / 'romfs').rglob('*'):
        if not path.is_file():
            continue
        try:
            environment = UnityPy.load(path.read_bytes())
        except Exception:
            continue
        for obj in environment.objects:
            if obj.type.name != 'MonoBehaviour' or getattr(obj.serialized_type, 'script_id', None) != font_builder.SDF_TYPE_GUID:
                continue
            try:
                tree = obj.read_typetree()
            except Exception:
                continue
            if 'm_CharacterTable' not in tree or 'm_GlyphTable' not in tree:
                continue
            glyphs = {int(item['m_Unicode']) for item in tree['m_CharacterTable']}
            if glyphs:
                face_glyphs[str(tree.get('m_Name', ''))] = glyphs
    if len(face_glyphs) < 9:
        raise ValueError(f'Expected at least 9 populated TMP faces, found {len(face_glyphs)}')
    missing = {name: sorted(required - codepoints) for name, codepoints in face_glyphs.items() if required - codepoints}
    if missing:
        detail = {name: [f'U+{value:04X}' for value in values[:20]] for name, values in missing.items()}
        raise ValueError(f'New native/scene UI text is not covered by all staged TMP faces: {detail}')
    return {'checked_visible_text_entries': len(texts), 'required_renderable_codepoints': len(required), 'populated_tmp_faces_checked': len(face_glyphs), 'missing_codepoints': 0}

def validate_native_and_ips(native_report: dict, storylog_report: dict, ips_manifest: dict) -> tuple[bytes, bytes, Path]:
    sys.path.insert(0, str(ROOT / 'scripts'))
    import build_static_native_548 as native_builder
    import build_switch_ips32_v4 as ips_builder
    static_readback = native_builder.verify_candidate(NATIVE_BASE_STAGE)
    if native_report.get('runtime_tested') is not False or static_readback['target_selector_count'] != 583:
        raise ValueError('Native context candidate did not pass its 583-selector readback')
    main_path = NATIVE_BASE_STAGE / 'main'
    metadata_path = NATIVE_STAGE / 'global-metadata.dat'
    main = main_path.read_bytes()
    metadata = metadata_path.read_bytes()
    if sha_bytes(main) != storylog_report.get('candidate_main_sha256'):
        raise ValueError('Final native metadata report does not identify the packaged main executable')
    if sha_bytes(metadata) != storylog_report.get('candidate_metadata_sha256'):
        raise ValueError('Final native metadata hash differs from its verified report')
    helper = native_builder.HELPER
    strings = helper['literals'](metadata)
    if strings[93397] != '『……{GivenName}？你在写什么？』':
        raise ValueError('Screenshot sentence or custom-name macro did not survive final readback')
    if storylog_report.get('native_array_slots_verified') != 112105 or storylog_report.get('planned_story_records_verified') != 34123:
        raise ValueError('Native story/log readback inventory is incomplete')
    patch_relative = PurePosixPath(ips_manifest['patch_file']['path'])
    patch_path = IPS_STAGE.joinpath(*patch_relative.parts)
    patch = patch_path.read_bytes()
    if sha_bytes(patch) != ips_manifest['patch_file']['sha256']:
        raise ValueError('Final IPS32 hash differs from its build manifest')
    if Path(patch_relative.name).stem.lower() != BUILD_ID:
        raise ValueError('Final IPS32 filename does not match the game Build ID')
    source = ips_builder.load_nso(Path(ips_manifest['source_main']['path']), ips_manifest['source_main']['sha256'])
    candidate = ips_builder.load_nso(main_path, ips_manifest['candidate_main']['sha256'])
    records = ips_builder.parse_ips32(patch)
    if len(records) != ips_manifest['patch_file']['record_count']:
        raise ValueError('Final IPS32 record count differs from its manifest')
    if ips_builder.apply_like_atmosphere(source['image'], records) != candidate['image']:
        raise ValueError('Final IPS32 does not recreate the exact native candidate')
    return (main, metadata, patch_path)

def build_catalog() -> tuple[bytes, bytes, dict]:
    sys.path.insert(0, str(ROOT / 'scripts'))
    import build_addressables_catalog_v2 as catalog_builder
    source_path = SOURCE_ASSETS / 'Data' / 'StreamingAssets' / 'aa' / 'catalog.bin'
    hash_path = source_path.with_name('catalog.hash')
    original = source_path.read_bytes()
    source_hash = hash_path.read_bytes()
    if unity_hash(original).hex().encode('ascii') != source_hash:
        raise ValueError('Original catalog.hash is invalid')
    audit = read_json(REPORTS / 'catalog_release_2026-12-01_v7.json')
    candidate_path = REPORTS / 'catalog_candidate_2026-12-01_v7.bin'
    candidate = candidate_path.read_bytes()
    if sha_bytes(candidate) != audit.get('candidate_sha256') or sha_bytes(candidate) != '5c2d837c1fd26d79cafe3fe4e9b2c03a8d41107e314bdf240839f0d25155aa60':
        raise ValueError('Catalog v7 candidate hash does not match its independent build audit')
    if len(audit.get('mapped_bundles', [])) != 71 or audit.get('mapped_bundle_count') != 71 or audit.get('unlisted_bundle_count') != 0:
        raise ValueError('Catalog v7 mapping is incomplete')
    expected_roots = [FONT_STAGE / 'romfs', STORY_STAGE / 'romfs']
    actual_bundles = {}
    for root in expected_roots:
        for path in root.rglob('*.bundle'):
            relative = path.relative_to(root).as_posix()
            if relative in actual_bundles:
                raise ValueError(f'Duplicate staged Addressables path: {relative}')
            actual_bundles[relative] = path
    mapped = {item['romfs_relative_path']: item for item in audit['mapped_bundles']}
    if set(actual_bundles) != set(mapped) or len(actual_bundles) != 71:
        raise ValueError('Actual staged Addressables bundle set differs from Catalog v7')
    writable: set[int] = set()
    final_bundle_checks = []
    for relative, path in actual_bundles.items():
        item = mapped[relative]
        actual = catalog_builder.bundle_fingerprint(path)
        staged = item['staged']
        for key in ('sha256', 'file_size', 'payload_crc32'):
            if actual[key] != staged[key]:
                raise ValueError(f'Catalog v7 bundle readback mismatch for {path.name}: {key}')
        for record in item['catalog_records']:
            crc_offset = int(record['crc_field_offset'])
            size_offset = int(record['bundle_size_field_offset'])
            if crc_offset + 4 != size_offset:
                raise ValueError(f'Catalog record field offsets are invalid for {path.name}')
            actual_crc = int.from_bytes(candidate[crc_offset:crc_offset + 4], 'little')
            actual_size = int.from_bytes(candidate[size_offset:size_offset + 4], 'little')
            if actual_crc != actual['payload_crc32'] or actual_size != actual['file_size']:
                raise ValueError(f'Packaged catalog CRC/size differs from actual bundle: {path.name}')
            writable.update(range(crc_offset, crc_offset + 4))
            writable.update(range(size_offset, size_offset + 4))
        final_bundle_checks.append({'path': relative, 'sha256': actual['sha256'], 'size': actual['file_size'], 'crc32': actual['payload_crc32']})
    catalog_builder.verify_catalog_bytes(original, candidate, writable)
    final_audit = dict(audit)
    final_audit.update({'status': 'PASS', 'mode': 'final release; v7 candidate independently re-read against all staged bundles', 'catalog_candidate_re_read_verified': True, 'candidate_sha256': sha_bytes(candidate), 'candidate_catalog_hash128': unity_hash(candidate).hex(), 'only_crc_size_fields_changed': True, 'actual_bundle_readback_count': len(final_bundle_checks), 'final_bundle_readback': final_bundle_checks, 'runtime_tested': False})
    return (candidate, unity_hash(candidate).hex().encode('ascii'), final_audit)

def main() -> dict:
    if OUTPUT_ZIP.exists() or PARTIAL_ZIP.exists():
        raise FileExistsError(f'Refusing to overwrite an existing package: {OUTPUT_ZIP}')
    for path in (CATALOG_AUDIT, ACCEPTANCE, RELEASE_DIFF):
        if path.exists():
            raise FileExistsError(path)
    font_manifest = read_json(FONT_STAGE / 'font_stage_manifest.json')
    story_manifest = read_json(STORY_STAGE / 'stage_manifest.json')
    ui_manifest = read_json(UI_STAGE / 'ui_stage_manifest.json')
    native_report = read_json(NATIVE_BASE_STAGE / 'redirect_report.json')
    storylog_report = read_json(NATIVE_STAGE / 'native_story_log_translation_2026-12-01_v4.json')
    ips_manifest = read_json(IPS_STAGE / 'ips32_manifest.json')
    validate_stage_files(font_manifest, story_manifest, ui_manifest)
    glyph_audit = verify_fonts_cover_text(font_manifest, storylog_report, ui_manifest)
    main_bytes, metadata_bytes, patch_path = validate_native_and_ips(native_report, storylog_report, ips_manifest)
    catalog_bytes, catalog_hash, catalog_audit = build_catalog()
    archive_files: dict[str, dict] = {}
    add_stage(FONT_STAGE, FONT_STAGE / 'romfs', archive_files, '全游戏TMP与Unity动态字体替换')
    add_stage(STORY_STAGE, STORY_STAGE / 'romfs', archive_files, '剧情脚本、选项、名称牌和回想相关剧情包')
    add_stage(UI_STAGE, UI_STAGE / 'romfs', archive_files, '姓名输入、设置、回想和场景 UI 文本')
    add_data(archive_files, ROMFS_PREFIX + 'Data/StreamingAssets/aa/catalog.bin', catalog_bytes, '按实际替换Bundle重建的Addressables Catalog')
    add_data(archive_files, ROMFS_PREFIX + 'Data/StreamingAssets/aa/catalog.hash', catalog_hash, 'Unity Addressables Catalog Hash128')
    add_data(archive_files, ROMFS_PREFIX + 'Data/Managed/Metadata/global-metadata.dat', metadata_bytes, '原生故事、Log、姓名和屏显文字表')
    ips_relative = PurePosixPath(ips_manifest['patch_file']['path'])
    ips_member = ips_relative.as_posix()
    add_path(archive_files, ips_member, patch_path, '与本版最终主程序匹配的Build-ID锁定IPS32')
    old_zip = OUTPUT_DIR / 'sins_of_KALEIDO_简体中文补丁_v0.2.0_20261201.zip'
    if not old_zip.is_file():
        raise FileNotFoundError(old_zip)
    with zipfile.ZipFile(old_zip) as prior:
        old_manifest = json.loads(prior.read('patch_manifest.json').decode('utf-8'))
    old_payloads = {item['path']: item for item in old_manifest['payloads']}
    new_payloads = {}
    for member, record in archive_files.items():
        data = payload_bytes(record)
        new_payloads[member] = {'sha256': sha_bytes(data), 'size': len(data), 'reason': record['reason']}
    allowed_change_paths = {ROMFS_PREFIX + 'Data/Managed/Metadata/global-metadata.dat', ROMFS_PREFIX + 'Data/StreamingAssets/aa/catalog.bin', ROMFS_PREFIX + 'Data/StreamingAssets/aa/catalog.hash', ips_member, f'atmosphere/contents/{TITLE_ID}/exefs/{BUILD_ID}.ips'}
    allowed_change_paths.update((ROMFS_PREFIX + item['romfs_path'] for item in font_manifest['files']))
    allowed_change_paths.update((ROMFS_PREFIX + item['path'] for item in story_manifest['files']))
    allowed_change_paths.update((ROMFS_PREFIX + Path(item['destination']).relative_to(UI_STAGE / 'romfs').as_posix().removeprefix('romfs/') for item in ui_manifest['files']))
    changed = []
    removed = []
    added = []
    for member, prior in old_payloads.items():
        current = new_payloads.get(member)
        if current is None:
            if member == f'atmosphere/contents/{TITLE_ID}/exefs/{BUILD_ID}.ips':
                removed.append({'path': member, 'sha256': prior['sha256'], 'size': prior['size'], 'reason': "IPS32 relocated to Atmosphère's global exefs_patches directory"})
            else:
                removed.append(member)
            continue
        if current['sha256'] != prior['sha256']:
            if member not in allowed_change_paths and (not member.startswith(ROMFS_PREFIX + 'Data/StreamingAssets/aa/Switch/')):
                raise ValueError(f'Unexpected payload changed from v0.2.0: {member}')
            changed.append({'path': member, 'v0.2.0_sha256': prior['sha256'], 'v0.3.0_sha256': current['sha256']})
    for member, item in new_payloads.items():
        if member not in old_payloads:
            if member not in allowed_change_paths and (not member.startswith(ROMFS_PREFIX + 'Data/StreamingAssets/aa/Switch/')):
                raise ValueError(f'Unexpected payload added in v0.3.0: {member}')
            added.append({'path': member, **item})
    unexpected_removed = [item for item in removed if not isinstance(item, dict) or item.get('path') != f'atmosphere/contents/{TITLE_ID}/exefs/{BUILD_ID}.ips']
    if unexpected_removed:
        raise ValueError(f'Unexpected removed payloads: {unexpected_removed}')
    if ROMFS_PREFIX + 'Data/Managed/Metadata/global-metadata.dat' not in {x['path'] for x in changed}:
        raise ValueError('Final metadata differs from the expected release candidate')
    if ips_member not in {x['path'] for x in added} or f'atmosphere/contents/{TITLE_ID}/exefs/{BUILD_ID}.ips' not in [x['path'] for x in old_manifest['payloads']]:
        raise ValueError('IPS32 install-path migration was not reflected in the package diff')
    payload_manifest = []
    checksum_lines = []
    for member, item in sorted(new_payloads.items()):
        payload_manifest.append({'path': member, **item})
        checksum_lines.append(f"{item['sha256']}  {member}")
    checksum_bytes = ('\n'.join(checksum_lines) + '\n').encode('utf-8')
    font_audit = {'title': 'sins of KALEIDO Switch compact font replacement audit', 'generated_date': '2026-12-01', 'runtime_tested': False, 'glyph_advance_multiplier': 0.9, 'display_face_scale_multiplier': 1.1, 'coverage_recheck': glyph_audit, 'target_font_files': [{'source_filename': Path(item['source_path']).name, 'family': item['family'], 'style': item['style'], 'source_sha256': item['source_sha256'], 'source_bytes': item['source_bytes'], 'subset_sha256': item['sha256'], 'subset_bytes': item['bytes'], 'subset_codepoint_count': item['subset_codepoint_count']} for item in font_manifest['target_font_files'].values()], 'scan': font_manifest['scan'], 'target_translation_corpus': font_manifest['target_translation_corpus'], 'selection_policy': font_manifest['selection_policy'], 'face_reports': font_manifest['face_reports'], 'readback': font_manifest['readback'], 'streaming_atlas_updates': {'payload_count': sum((int(item.get('streamed_atlas_payloads_updated', 0)) for item in font_manifest['files'])), 'appended_bytes': sum((int(item.get('streamed_atlas_bytes_appended', 0)) for item in font_manifest['files']))}}
    old_translation = None
    with zipfile.ZipFile(old_zip) as prior:
        old_translation = json.loads(prior.read(TRANSLATION_AUDIT_MEMBER).decode('utf-8'))
    old_translation['generated_date'] = '2026-12-01'
    old_translation['visible_ui_resource_stage'] = ui_manifest
    old_translation['native_story_log_translation_stage'] = storylog_report
    old_translation['soft_wrap'] = 'Selected translation line breaks are preserved; no Japanese-length-ratio line insertion. Native page and click boundaries are unchanged.'
    old_translation['native_ui_final_candidate'] = {'translated_literal_ids': storylog_report['visible_ui_literal_ids'], 'reviewed_shared_story_ids': storylog_report['resolved_shared_story_ids'], 'contextual_script_keys': storylog_report['contextual_script_keys'], 'contextual_native_slots': storylog_report['contextual_native_slots'], 'literal_readback': True, 'runtime_tested': False}
    database_info = old_translation.get('database', {})
    translation_bytes = (json.dumps(old_translation, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    font_audit_bytes = (json.dumps(font_audit, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    target_font_files = font_manifest['target_font_files']
    font_license = Path(target_font_files['Regular']['source_path']).parent / 'OFL.txt'
    if not font_license.is_file():
        raise FileNotFoundError(font_license)
    with font_license.open('rb') as stream:
        ofl_bytes = stream.read()
    font_attribution = 'Embedded font subsets: LXGW WenKai Regular and Medium.\nThe source SIL Open Font License is provided in THIRD_PARTY_OFL.txt.\nSubset hashes and source font information are recorded in FONT-AUDIT.json and patch_manifest.json.\n'.encode('utf-8')
    readme = f"《sins of KALEIDO 塔巡りし因果の魔女》简体中文补丁\n版本：{PATCH_VERSION}\n\n适用版本\n- Nintendo Switch 日版 Title ID：{TITLE_ID}\n- 原版基础包 CNMT ContentVersion：0（不含官方更新）\n- 主程序 Build ID：{BUILD_ID}{_ptp_config.value('text_data_00ac7ddb29')}{TITLE_ID}/romfs/。\n3. 本版 IPS32 位于 atmosphere/exefs_patches/sins-of-kaleido-zh-cn/{BUILD_ID}{_ptp_config.value('text_data_23bbaa982b')}{TITLE_ID}/romfs/ 下的 romfs 内容放入该模组的 romfs/ 文件夹。\n3. 在同一模组文件夹建立 exefs/，把压缩包 atmosphere/exefs_patches/sins-of-kaleido-zh-cn/{BUILD_ID}.ips 复制为 exefs/{BUILD_ID}{_ptp_config.value('text_data_0e90ba6752')}".encode('utf-8')
    extraction_report = read_json(REPORTS / 'font_bearing_bundle_extraction_2026-11-30_v2.json')
    source_nsp = Path(extraction_report['source_nsp'])
    if not source_nsp.is_file():
        raise FileNotFoundError(source_nsp)
    source_nsp_sha256 = sha_file(source_nsp)
    manifest = {'schema_version': 1, 'game_title': 'sins of KALEIDO 塔巡りし因果の魔女', 'source_platform': 'Nintendo Switch JP', 'target_platform': 'Nintendo Switch', 'deployment_format': 'Atmosphère LayeredFS RomFS + Build-ID IPS32', 'title_id': TITLE_ID, 'patch_version': PATCH_VERSION, 'source': {'nsp_path': str(source_nsp), 'nsp_sha256': source_nsp_sha256, 'cnmt_content_version': 0, 'included_official_update': False, 'build_id': BUILD_ID}, 'translation_database': {**database_info, 'snapshot': '2026-11-26', 'lookup_field': "artificialtrans.machineTrans['rengong']", 'external_translation_api_used': False}, 'translation_policy': {'image_text': 'excluded; image assets unchanged', 'soft_wrap': 'selected translation line breaks preserved; no Japanese-length-ratio insertion', 'macros_and_controls': 'preserved and statically read back'}, 'coverage': {'story_fields': story_manifest['planned_story_fields'], 'story_field_kinds': story_manifest['counts_by_kind'], 'native_text_selectors': native_report['target_selector_count'], 'native_story_log_literal_ids': storylog_report['translated_literal_ids'], 'native_story_log_array_slots': storylog_report['native_array_slots_verified'], 'reviewed_shared_story_ids': storylog_report['resolved_shared_story_ids'], 'contextual_script_keys': storylog_report['contextual_script_keys'], 'contextual_native_slots': storylog_report['contextual_native_slots'], 'visible_native_ui_literal_ids': storylog_report['visible_ui_literal_ids'], 'visible_scene_files': len(ui_manifest['files']), 'visible_scene_text_slots': sum((int(item['slot_count']) for item in ui_manifest['files'])), 'font_inventory': {'tmp_font_instances': font_manifest['scan']['tmp_font_instances'], 'unity_font_objects': font_manifest['font_object_count'], 'replaced_codepoints': font_manifest['target_translation_corpus']['required_font_codepoints']}}, 'payloads': payload_manifest, 'checks': {'source_identity_rechecked': True, 'catalog_crc_size_checked_against_71_staged_bundles': True, 'font_stage_independent_readback': True, 'new_native_and_scene_ui_glyph_coverage': glyph_audit, 'story_stage_hashes_rechecked': True, 'visible_ui_files_structurally_re_read': True, 'native_text_and_macro_readback': True, 'ips32_recreates_final_candidate_main': True, 'package_crc_and_sha256_manifest': True, 'runtime_tested': False}, 'known_exclusions': ['Image-contained text and image assets are unchanged.', 'Runtime behavior was not tested on a Switch, emulator, or game process.', 'The release targets only the verified base NSP at CNMT ContentVersion 0; no official update is included.'], 'open_issues': ['Runtime installation and rendering remain untested.'], 'artifact': {'filename': OUTPUT_ZIP.name, 'bytes': None, 'sha256': None, 'package_hash_recorded_in': str(ACCEPTANCE), 'runtime_tested': False}}
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    documents = {'README.txt': readme, 'patch_manifest.json': manifest_bytes, CHECKSUM_MEMBER: checksum_bytes, TRANSLATION_AUDIT_MEMBER: translation_bytes, FONT_AUDIT_MEMBER: font_audit_bytes, 'THIRD_PARTY_OFL.txt': ofl_bytes, 'FONT-ATTRIBUTION.txt': font_attribution}
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(PARTIAL_ZIP, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=4, allowZip64=True) as archive:
        for member, record in sorted(archive_files.items()):
            if record['path'] is not None:
                archive.write(record['path'], member)
            else:
                archive.writestr(member, record['data'])
        for member, data in documents.items():
            archive.writestr(member, data)
    verifier = Path(_ptp_config.value('input_88438c6505'))
    verify_run = subprocess.run([sys.executable, str(verifier), str(PARTIAL_ZIP)], capture_output=True, text=True, check=False)
    if verify_run.returncode != 0:
        raise RuntimeError(f'ZIP verifier failed:\n{verify_run.stdout}\n{verify_run.stderr}')
    with zipfile.ZipFile(PARTIAL_ZIP) as archive:
        names = [item.filename for item in archive.infolist()]
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError('ZIP has duplicate entries or a CRC failure')
        if set((name for name in names if name.startswith('atmosphere/'))) != set(archive_files):
            raise ValueError('ZIP Atmosphère contents differ from the planned runtime payload tree')
        packaged_manifest = json.loads(archive.read('patch_manifest.json').decode('utf-8'))
        if packaged_manifest['checks']['runtime_tested'] is not False:
            raise ValueError('Package incorrectly claims runtime testing')
        if archive.read(ROMFS_PREFIX + 'Data/StreamingAssets/aa/catalog.bin') != catalog_bytes:
            raise ValueError('Packaged catalog.bin failed readback')
        if archive.read(ROMFS_PREFIX + 'Data/Managed/Metadata/global-metadata.dat') != metadata_bytes:
            raise ValueError('Packaged native metadata failed readback')
        if archive.read(ips_member) != patch_path.read_bytes():
            raise ValueError('Packaged IPS32 failed readback')
        for member in archive_files:
            if sha_bytes(archive.read(member)) != new_payloads[member]['sha256']:
                raise ValueError(f'Packaged payload SHA-256 mismatch: {member}')
    package_size = PARTIAL_ZIP.stat().st_size
    package_hash = sha_file(PARTIAL_ZIP)
    shutil.move(str(PARTIAL_ZIP), str(OUTPUT_ZIP))
    catalog_audit['release_zip'] = str(OUTPUT_ZIP)
    catalog_audit['release_zip_sha256'] = package_hash
    CATALOG_AUDIT.write_text(json.dumps(catalog_audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    diff = {'prior_release': str(old_zip), 'prior_sha256': sha_file(old_zip), 'release': str(OUTPUT_ZIP), 'release_sha256': package_hash, 'release_bytes': package_size, 'added_payloads': added, 'removed_payloads': removed, 'changed_payloads': changed, 'runtime_tested': False}
    RELEASE_DIFF.write_text(json.dumps(diff, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    acceptance = f"# sins of KALEIDO Switch v0.3.0 验收\n\n- 成品：`{OUTPUT_ZIP}`\n- 大小：{package_size:,} bytes\n- SHA-256：`{package_hash}`\n- ZIP 验证：通过，{len(archive_files)}{_ptp_config.value('text_data_ea68f661b1')}{len(ui_manifest['files'])} 个文件、{sum((int(item['slot_count']) for item in ui_manifest['files']))} 个文字槽结构回读通过\n- 字体：9 个 TMP 面覆盖新增原生及场景 UI 可见字符\n- IPS32：{ips_manifest['patch_file']['record_count']} 条记录重放后与最终主程序完全相同\n- 运行验证：未在 Switch、模拟器或游戏进程中启动；`runtime_tested: false`\n"
    ACCEPTANCE.write_text(acceptance, encoding='utf-8')
    return {'output_zip': str(OUTPUT_ZIP), 'bytes': package_size, 'sha256': package_hash, 'runtime_files': len(archive_files), 'addressable_bundles': 71, 'catalog_report': str(CATALOG_AUDIT), 'acceptance_report': str(ACCEPTANCE), 'zip_verifier': json.loads(verify_run.stdout)}
if __name__ == '__main__':
    print(json.dumps(main(), ensure_ascii=False, indent=2))
