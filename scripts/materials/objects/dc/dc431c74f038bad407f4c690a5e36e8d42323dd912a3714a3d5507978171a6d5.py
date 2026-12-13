from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from copy import deepcopy
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import unicodedata
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / _ptp_config.value('input_6ee079f81f') / 'pydeps'))
sys.path.insert(0, str(ROOT / 'tools'))
import UnityPy
import build_sins_font_quality_v0_9 as font_builder
from patch_sins_lxgw_dialogue_font import load_required_codepoints
from sins_kaleido_patch import patch_binary_catalog
TITLE_ID = '010090802801A000'
FONT_PATH = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
FONT_FAMILY = 'LXGW' + ' WenKai'
PACKAGE_ROOT = Path(_ptp_config.value('input_2203e3ff6a'))
BASE_PACKAGE = PACKAGE_ROOT / '[NS-JP]sins of KALEIDO_简体中文补丁_v1.3_Atmosphere.zip'
OUTPUT_PACKAGE = PACKAGE_ROOT / '[NS-JP]sins of KALEIDO_简体中文补丁_v1.4_Atmosphere.zip'
STAGE = ROOT / _ptp_config.value('input_6aacb908ea')
TEMP_PACKAGE = STAGE / 'package_v1_4.tmp.zip'
TRANSLATION_ROOT = Path(_ptp_config.value('input_929bda5d4f'))
SUMMARY_ROOT = ROOT / _ptp_config.value('input_d48294f832')
SCRIPT_ROWS_PATH = ROOT / _ptp_config.value('input_40e49f6297') / 'extraction_rows.json'
UNITY_STRINGS_PATH = ROOT / _ptp_config.value('input_c48a441f0f') / 'unity_strings.json'
UNITY_CONSUMERS_PATH = ROOT / _ptp_config.value('input_c48a441f0f') / 'unity_consumers.json'
ROMFS_PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/'
BUNDLE_ROOT = 'Data/StreamingAssets/aa/Switch/'
DIALOGUE_BUNDLES = {'1bd4cc161e4fe79a54b3edc29f51d33b.bundle', '1dc4dc37bb5380f6dd8c3c2fd0f404bf.bundle', '439d3a7881318cf6bd77bb8fac69fdca.bundle', 'de518b64bd13744e7fd4984fbcff42af.bundle'}
UI_BUNDLES = {'1bfbf41b97f931b83462a36b22c584af.bundle', '6b0a5c7b06edbc9883e352c0b6cef589.bundle', 'f9d31e422018fd73a8aeb2371a5e6b07.bundle'}
TARGET_BUNDLES = DIALOGUE_BUNDLES | UI_BUNDLES
PROVIDER_BUNDLE = '6b0a5c7b06edbc9883e352c0b6cef589.bundle'
EXTERNAL_COPY_BUNDLE = 'f9d31e422018fd73a8aeb2371a5e6b07.bundle'
EXTERNAL_FONT_NAME = 'SourceHanSerifJP-Bold SDF'
RASTER_SIZE_DIALOGUE = 80
RASTER_SIZE_UI = 42
SUPERSAMPLE = 4
ATLAS_WIDTH = 8192
ORIGINAL_SDF_ATLAS = font_builder.sdf_atlas
FONT_SYNC_FIELDS = ('m_FaceInfo', 'm_CharacterTable', 'm_GlyphTable', 'm_AtlasWidth', 'm_AtlasHeight', 'm_AtlasPadding', 'm_AtlasTextureIndex', 'm_AtlasPopulationMode', 'm_IsMultiAtlasTexturesEnabled', 'm_FontFeatureTable')
UNSUPPORTED_GLYPH_ALIASES = {173: 45, 8215: 95, 8227: 8226, 8228: 46, 8248: 94, 8256: 45, 8257: 94, 8259: 45, 8261: 91, 8262: 93, 8266: 38, 8267: 182, 8268: 9664, 8269: 9654, 8270: 42, 8271: 59, 8272: 32, 8275: 126, 8276: 95, 8277: 42, 8278: 8230, 8279: 8243, 8280: 8758, 8281: 8756, 8283: 8757, 8284: 43, 8286: 58}

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def safe_member_path(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or (not path.parts) or (':' in path.parts[0]):
        raise ValueError(f'Unsafe package member path: {name}')
    return path

def find_one(paths: list[Path], label: str) -> Path:
    if len(paths) != 1:
        raise FileNotFoundError(f'Expected one {label}, found {paths}')
    return paths[0]

def collect_strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from collect_strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from collect_strings(value)

def collect_visible_game_codepoints(translated_codes: set[int]) -> tuple[set[int], dict]:
    script_rows = json.loads(SCRIPT_ROWS_PATH.read_text(encoding='utf-8'))
    unity_strings = json.loads(UNITY_STRINGS_PATH.read_text(encoding='utf-8'))
    unity_consumers = json.loads(UNITY_CONSUMERS_PATH.read_text(encoding='utf-8'))
    script_codes = {ord(character) for row in script_rows for field in ('text', 'rendered', 'name') for character in row.get(field) or '' if font_builder.is_renderable_codepoint(ord(character))}
    unity_string_codes = {ord(character) for text in collect_strings(unity_strings) for character in text if font_builder.is_renderable_codepoint(ord(character))}
    unity_consumer_codes = {ord(character) for text in collect_strings(unity_consumers) for character in text if font_builder.is_renderable_codepoint(ord(character))}
    visible_codes = translated_codes | script_codes | unity_string_codes | unity_consumer_codes
    return (visible_codes, {'translated_codepoints': len(translated_codes), 'extracted_script_codepoints': len(script_codes), 'unity_string_codepoints': len(unity_string_codes), 'unity_text_consumer_codepoints': len(unity_consumer_codes), 'union_renderable_codepoints': len(visible_codes)})

def find_summary(archive: zipfile.ZipFile, members: list[str]) -> tuple[str, dict]:
    candidates = []
    for name in members:
        if not name.lower().endswith('.json'):
            continue
        try:
            value = json.loads(archive.read(name).decode('utf-8-sig'))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if value.get('title_id') == TITLE_ID and 'payload_sha256' in value:
            candidates.append((name, value))
    if len(candidates) != 1:
        raise ValueError(f'Expected one patch summary, found {len(candidates)}')
    return candidates[0]

def alias_for(code: int, supported_codes: set[int]) -> int:
    if code in supported_codes:
        return code
    category = unicodedata.category(chr(code))
    if category.startswith('C') or category in ('Zl', 'Zp'):
        return 32
    normalized = unicodedata.normalize('NFKC', chr(code))
    if len(normalized) == 1 and ord(normalized) in supported_codes:
        return ord(normalized)
    candidate = UNSUPPORTED_GLYPH_ALIASES.get(code)
    if candidate in supported_codes:
        return candidate
    if 65533 in supported_codes:
        return 65533
    return 32

def redirect_unsupported_characters(tree: dict, supported_codes: set[int]) -> list[dict]:
    characters = tree['m_CharacterTable']
    by_code = {item['m_Unicode']: item for item in characters}
    if len(by_code) != len(characters):
        raise ValueError(f"Duplicate Unicode entries in {tree.get('m_Name')}")
    aliases = []
    for item in characters:
        code = item['m_Unicode']
        if code in supported_codes:
            continue
        alias = alias_for(code, supported_codes)
        alias_entry = by_code.get(alias)
        if alias_entry is None:
            alias = 32
            alias_entry = by_code.get(alias)
        if alias_entry is None:
            raise ValueError(f"Font {tree.get('m_Name')} has no safe LXGW space glyph for U+{code:04X}")
        item['m_GlyphIndex'] = alias_entry['m_GlyphIndex']
        aliases.append({'codepoint': code, 'alias': alias})
    return aliases

def rebuild_font_bundle(data: bytes, bundle_name: str, supported_codes: set[int], required_codes: set[int], glyph_cache: dict) -> tuple[bytes, list[dict]]:
    env = UnityPy.load(data)
    results = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' not in tree or 'm_FaceInfo' not in tree:
            continue
        if tree.get('m_Name') == EXTERNAL_FONT_NAME and any((item.get('m_FileID', 0) != 0 for item in tree.get('m_AtlasTextures', []))):
            continue
        fallback_raster_size = RASTER_SIZE_DIALOGUE if bundle_name in DIALOGUE_BUNDLES else RASTER_SIZE_UI
        raster_size = int(round(float(tree['m_FaceInfo'].get('m_PointSize', fallback_raster_size))))
        if raster_size <= 0:
            raise ValueError(f"Invalid raster point size in {bundle_name}/{tree.get('m_Name')}")
        aliases = redirect_unsupported_characters(tree, supported_codes)
        font_builder.RASTER_POINT_SIZE = raster_size
        force_dialogue_bold = False

        def high_resolution_sdf(codes, font_path, point_size, pad, bold, existing_codes, width=4096):
            return ORIGINAL_SDF_ATLAS(codes, font_path, point_size, pad, bool(bold or force_dialogue_bold), existing_codes, width=width, supersample=SUPERSAMPLE, stroke_width=0.25, area_downsample=True)
        font_builder.sdf_atlas = high_resolution_sdf
        result = font_builder.patch_font_asset(env, obj, tree, supported_codes, required_codes, glyph_cache)
        result.update({'bundle': bundle_name, 'raster_point_size': raster_size, 'supersample': SUPERSAMPLE, 'font_family': FONT_FAMILY, 'font_weight_boosted': force_dialogue_bold, 'synthetic_stroke_width': 0.25, 'unsupported_codepoint_aliases': aliases})
        results.append(result)
    if not results:
        raise ValueError(f'No static SDF fonts rebuilt in {bundle_name}')
    packed = next(iter(env.files.values())).save(packer='original')
    checked = UnityPy.load(packed)
    checked_names = []
    for obj in checked.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' not in tree or 'm_FaceInfo' not in tree:
            continue
        if tree['m_FaceInfo'].get('m_FamilyName') != FONT_FAMILY or not tree.get('m_GlyphTable'):
            raise ValueError(f"Font failed bundle readback: {bundle_name}/{tree.get('m_Name')}")
        checked_names.append(tree.get('m_Name'))
    if len(checked_names) < len(results):
        raise ValueError(f'Not all rebuilt fonts read back in {bundle_name}')
    return (packed, results)

def sync_external_font_copy(duplicate_data: bytes, provider_data: bytes) -> tuple[bytes, dict]:
    duplicate_env = UnityPy.load(duplicate_data)
    provider_env = UnityPy.load(provider_data)
    duplicate_matches = []
    provider_matches = []
    for env, matches in ((duplicate_env, duplicate_matches), (provider_env, provider_matches)):
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            try:
                tree = obj.read_typetree()
            except Exception:
                continue
            if tree.get('m_Name') == EXTERNAL_FONT_NAME and 'm_CharacterTable' in tree and ('m_FaceInfo' in tree):
                matches.append((obj, tree))
    if len(duplicate_matches) != 1 or len(provider_matches) != 1:
        raise ValueError('Expected one external SDF copy and one local provider')
    duplicate_obj, duplicate_tree = duplicate_matches[0]
    provider_obj, provider_tree = provider_matches[0]
    if duplicate_obj.path_id != provider_obj.path_id:
        raise ValueError('External font copy and provider path IDs do not match')
    external_atlas = deepcopy(duplicate_tree['m_AtlasTextures'])
    external_ref = external_atlas[int(duplicate_tree.get('m_AtlasTextureIndex', 0))]
    provider_ref = provider_tree['m_AtlasTextures'][int(provider_tree.get('m_AtlasTextureIndex', 0))]
    if external_ref.get('m_PathID') != provider_ref.get('m_PathID'):
        raise ValueError('External atlas and rebuilt provider references do not match')
    for field in FONT_SYNC_FIELDS:
        if field in provider_tree:
            duplicate_tree[field] = deepcopy(provider_tree[field])
    duplicate_tree['m_AtlasTextures'] = external_atlas
    duplicate_obj.save_typetree(duplicate_tree)
    packed = next(iter(duplicate_env.files.values())).save(packer='original')
    checked = UnityPy.load(packed)
    readback = []
    for obj in checked.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if obj.path_id == duplicate_obj.path_id and tree.get('m_Name') == EXTERNAL_FONT_NAME:
            readback.append(tree)
    if len(readback) != 1 or readback[0]['m_FaceInfo'].get('m_FamilyName') != FONT_FAMILY or readback[0]['m_CharacterTable'] != provider_tree['m_CharacterTable'] or (readback[0]['m_GlyphTable'] != provider_tree['m_GlyphTable']) or (readback[0]['m_AtlasTextures'] != external_atlas):
        raise ValueError('External SDF copy failed provider synchronization')
    return (packed, {'bundle': EXTERNAL_COPY_BUNDLE, 'provider_bundle': PROVIDER_BUNDLE, 'path_id': duplicate_obj.path_id, 'family': FONT_FAMILY, 'point_size': readback[0]['m_FaceInfo'].get('m_PointSize'), 'style': readback[0]['m_FaceInfo'].get('m_StyleName'), 'characters': len(readback[0]['m_CharacterTable']), 'atlas_size': [readback[0].get('m_AtlasWidth'), readback[0].get('m_AtlasHeight')]})

def update_static_font_report(summary: dict, rebuilt_fonts: list[dict], external_sync: dict) -> None:
    previous = summary.get('font_quality_rebuild', {}).get('static_fonts', [])
    replacement_by_key = {(item['bundle'], item['asset']): item for item in rebuilt_fonts}
    updated = []
    for item in previous:
        key = (item.get('bundle'), item.get('asset'))
        replacement = replacement_by_key.pop(key, None)
        if replacement is None:
            updated.append(item)
            continue
        item = dict(item)
        item.update({'raster_point_size': replacement['raster_point_size'], 'supersample': replacement['supersample'], 'atlas': replacement['atlas'], 'texture_format': replacement['texture_format'], 'character_count': replacement['character_count'], 'glyph_count': replacement['glyph_count'], 'added_required_characters': replacement['added_required_characters'], 'preserved_unsupported_glyphs': replacement['preserved_unsupported_glyphs'], 'font_weight_boosted': replacement['font_weight_boosted'], 'synthetic_stroke_width': replacement['synthetic_stroke_width'], 'unsupported_codepoint_aliases': replacement['unsupported_codepoint_aliases']})
        updated.append(item)
    if replacement_by_key:
        raise ValueError(f'Rebuilt SDF assets missing from prior report: {sorted(replacement_by_key)}')
    summary['font_quality_rebuild']['static_fonts'] = updated
    summary['font_quality_rebuild']['raster_point_size_policy'] = 'Use each original TMP FontAsset m_PointSize.'
    summary['font_quality_rebuild']['font_family'] = FONT_FAMILY
    summary['font_quality_v1_4'] = {'source_font': str(FONT_PATH), 'source_font_sha256': sha256(FONT_PATH.read_bytes()), 'raster_point_size_policy': 'Use each original TMP FontAsset m_PointSize.', 'supersample': SUPERSAMPLE, 'synthetic_stroke_width': 0.25, 'area_downsample': 'BOX', 'all_static_sdf_glyphs_rebuilt_from_lxgw': True, 'unsupported_codepoint_policy': 'Mapped unsupported visible punctuation to a supported LXGW analogue; control and formatting characters map to the LXGW space glyph.', 'coverage_policy': 'Rebuilt every target SDF atlas with the union of translated text, extracted script text, Unity string inventory, and Unity text consumers.', 'external_sdf_copy_synchronized': external_sync, 'rebuilt_font_assets': rebuilt_fonts, 'runtime_tested': False}

def build() -> dict:
    if not FONT_PATH.is_file():
        raise FileNotFoundError(FONT_PATH)
    if not BASE_PACKAGE.is_file():
        raise FileNotFoundError(BASE_PACKAGE)
    if OUTPUT_PACKAGE.exists():
        raise FileExistsError(f'Refusing to overwrite package: {OUTPUT_PACKAGE}')
    if STAGE.exists():
        raise FileExistsError(f'Refusing to reuse existing stage: {STAGE}')
    STAGE.mkdir(parents=True)
    translation_archive = find_one(list(TRANSLATION_ROOT.glob('*sins of KALEIDO*.zip')), 'translation archive')
    pretrans_summary = find_one(list(SUMMARY_ROOT.glob('*.json')), 'translation summary')
    required_codes, translated_rows = load_required_codepoints(translation_archive, pretrans_summary)
    translated_codes = set(required_codes)
    required_codes, coverage_corpus = collect_visible_game_codepoints(translated_codes)
    supported_codes, family = font_builder.font_codes(FONT_PATH)
    if family != FONT_FAMILY:
        raise ValueError(f'Unexpected source font family: {family}')
    missing = sorted(required_codes - supported_codes)
    if missing:
        sample = ', '.join((f'U+{code:04X}' for code in missing[:24]))
        raise ValueError(f'LXGW lacks visible game glyphs: {sample}')
    font_builder.FONT_PATH = FONT_PATH
    font_builder.FONT_FAMILY = FONT_FAMILY
    font_builder.ATLAS_WIDTH = ATLAS_WIDTH
    replacements: dict[str, bytes] = {}
    original_bundles: dict[str, bytes] = {}
    rebuilt_fonts = []
    glyph_cache = {}
    rebuilt_dir = STAGE / 'rebuilt_bundles'
    rebuilt_dir.mkdir()
    with zipfile.ZipFile(BASE_PACKAGE, 'r') as source:
        members = [item.filename for item in source.infolist()]
        if len(members) != len(set(members)):
            raise ValueError('The v1.3 package contains duplicate paths')
        for name in members:
            safe_member_path(name)
        summary_name, summary = find_summary(source, members)
        if summary.get('patch_version') != 'v1.3':
            raise ValueError('The base package is not v1.3')
        expected = dict(summary['payload_sha256'])
        bundle_members = {Path(name).name: name for name in members if name.startswith(ROMFS_PREFIX + BUNDLE_ROOT) and name.lower().endswith('.bundle')}
        for relative, expected_hash in expected.items():
            member = ROMFS_PREFIX + relative
            if member not in members:
                raise ValueError(f'Base package is missing payload: {relative}')
            data = source.read(member)
            if sha256(data) != expected_hash:
                raise ValueError(f'Base payload hash mismatch: {relative}')
        if not TARGET_BUNDLES.issubset(bundle_members):
            raise ValueError('The v1.3 package is missing font-bearing bundles')
        for bundle_name in sorted(TARGET_BUNDLES):
            member = bundle_members[bundle_name]
            original = source.read(member)
            original_bundles[bundle_name] = original
            bundle_cache_size = RASTER_SIZE_DIALOGUE if bundle_name in DIALOGUE_BUNDLES else RASTER_SIZE_UI
            if bundle_name not in DIALOGUE_BUNDLES:
                glyph_cache.clear()
            packed, bundle_fonts = rebuild_font_bundle(original, bundle_name, supported_codes, required_codes, glyph_cache)
            if bundle_cache_size == RASTER_SIZE_DIALOGUE:
                expected_names = {'Roboto-Regular SDF'}
            elif bundle_name == PROVIDER_BUNDLE:
                expected_names = {EXTERNAL_FONT_NAME}
            elif bundle_name == EXTERNAL_COPY_BUNDLE:
                if len(bundle_fonts) != 2 or sum((item['asset'].endswith('-Regular SDF') for item in bundle_fonts)) != 1 or sum((item['asset'].endswith('-Bold SDF') for item in bundle_fonts)) != 1:
                    raise ValueError(f"Unexpected SDF inventory in {bundle_name}: {[item['asset'] for item in bundle_fonts]}")
                expected_names = {item['asset'] for item in bundle_fonts}
            else:
                expected_names = {'DFGOTP3 SDF_termInfo'}
            if {item['asset'] for item in bundle_fonts} != expected_names:
                raise ValueError(f"Unexpected SDF inventory in {bundle_name}: {[item['asset'] for item in bundle_fonts]}")
            replacements[member] = packed
            rebuilt_fonts.extend(bundle_fonts)
            (rebuilt_dir / bundle_name).write_bytes(packed)
            glyph_cache.clear()
        provider_member = bundle_members[PROVIDER_BUNDLE]
        external_member = bundle_members[EXTERNAL_COPY_BUNDLE]
        synced_external, external_sync = sync_external_font_copy(replacements[external_member], replacements[provider_member])
        replacements[external_member] = synced_external
        (rebuilt_dir / EXTERNAL_COPY_BUNDLE).write_bytes(synced_external)
        catalog_member = next((name for name in members if name.endswith('/Data/StreamingAssets/aa/catalog.bin')), None)
        if catalog_member is None:
            raise ValueError('The v1.3 package has no Addressables catalog')
        catalog, catalog_proof = patch_binary_catalog(source.read(catalog_member), {bundle_name: replacements[bundle_members[bundle_name]] for bundle_name in TARGET_BUNDLES}, original_bundles)
        replacements[catalog_member] = catalog
        update_static_font_report(summary, rebuilt_fonts, external_sync)
        summary['patch_version'] = 'v1.4'
        summary['runtime_tested'] = False
        summary['font_quality_v1_4'].update(coverage_corpus)
        summary['font_quality_v1_4']['translation_database_rows'] = translated_rows
        summary['font_quality_v1_4']['catalog_updates'] = catalog_proof
        summary['font_quality_v1_4']['rebuilt_bundles'] = sorted(TARGET_BUNDLES)
        payload_hashes = dict(expected)
        payload_sizes = dict(summary.get('payload_sizes', {}))
        for full_member, data in replacements.items():
            if not full_member.startswith(ROMFS_PREFIX):
                continue
            relative = full_member[len(ROMFS_PREFIX):]
            payload_hashes[relative] = sha256(data)
            payload_sizes[relative] = len(data)
        summary['payload_sha256'] = payload_hashes
        summary['payload_sizes'] = payload_sizes
        replacements[summary_name] = (json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        instruction_names = [name for name in members if '/' not in name and name.lower().endswith('.txt')]
        instruction_name = find_one([Path(name) for name in instruction_names], 'package instructions').as_posix()
        instructions = source.read(instruction_name).decode('utf-8-sig')
        instructions = instructions.replace('v1.3\n', 'v1.4\n', 1)
        instructions += _ptp_config.value('text_data_f5cec07200')
        replacements[instruction_name] = instructions.encode('utf-8')
        with zipfile.ZipFile(TEMP_PACKAGE, 'w', allowZip64=True, compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
            for item in source.infolist():
                data = replacements.pop(item.filename, None)
                if data is None:
                    data = source.read(item.filename)
                output.writestr(item, data)
            if replacements:
                raise ValueError(f'Unwritten package members: {sorted(replacements)}')
    with zipfile.ZipFile(TEMP_PACKAGE, 'r') as check:
        if check.testzip() is not None:
            raise ValueError('Output package ZIP CRC verification failed')
        final_members = [item.filename for item in check.infolist()]
        if len(final_members) != len(set(final_members)):
            raise ValueError('Output package contains duplicate paths')
        for name in final_members:
            safe_member_path(name)
        final_summary_name, final_summary = find_summary(check, final_members)
        if final_summary.get('patch_version') != 'v1.4':
            raise ValueError('Output summary version readback failed')
        for relative, expected_hash in final_summary['payload_sha256'].items():
            member = ROMFS_PREFIX + relative
            if member not in final_members or sha256(check.read(member)) != expected_hash:
                raise ValueError(f'Output payload hash mismatch: {relative}')
        for bundle_name in TARGET_BUNDLES:
            env = UnityPy.load(check.read(bundle_members[bundle_name]))
            for obj in env.objects:
                if obj.type.name != 'MonoBehaviour':
                    continue
                try:
                    tree = obj.read_typetree()
                except Exception:
                    continue
                if 'm_CharacterTable' not in tree or 'm_FaceInfo' not in tree:
                    continue
                if tree['m_FaceInfo'].get('m_FamilyName') != FONT_FAMILY:
                    raise ValueError(f"Non-LXGW SDF font remained: {bundle_name}/{tree.get('m_Name')}")
    TEMP_PACKAGE.replace(OUTPUT_PACKAGE)
    report = {'output_package': str(OUTPUT_PACKAGE), 'package_sha256': sha256(OUTPUT_PACKAGE.read_bytes()), 'package_bytes': OUTPUT_PACKAGE.stat().st_size, 'font_family': FONT_FAMILY, 'raster_point_size_policy': 'Use each original TMP FontAsset m_PointSize.', 'raster_point_sizes': sorted({item['raster_point_size'] for item in rebuilt_fonts}), 'supersample': SUPERSAMPLE, 'synthetic_stroke_width': 0.25, 'area_downsample': 'BOX', 'unsupported_character_aliases': sum((len(item['unsupported_codepoint_aliases']) for item in rebuilt_fonts)), 'required_translated_codepoints': len(translated_codes), 'required_visible_game_codepoints': len(required_codes), 'coverage_corpus': coverage_corpus, 'translated_database_rows': translated_rows, 'rebuilt_static_fonts': len(rebuilt_fonts), 'rebuilt_bundles': len(TARGET_BUNDLES), 'catalog_updates': len(catalog_proof), 'payloads_checked': len(final_summary['payload_sha256']), 'runtime_tested': False}
    (STAGE / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report
if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
