from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
from pathlib import PurePosixPath
import sys
import unicodedata
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / _ptp_config.value('input_17d967ce00') / 'pydeps'))
sys.path.insert(0, str(ROOT / 'tools'))
import UnityPy
from fontTools.ttLib import TTFont
from PIL import Image
from UnityPy.export.Texture2DConverter import image_to_texture2d
from patch_sins_lxgw_dialogue_font import load_required_codepoints
from sins_kaleido_patch import patch_binary_catalog, sdf_atlas, update_materials
TITLE_ID = '010090802801A000'
FONT_PATH = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
FONT_FAMILY = 'LXGW WenKai'
TRANSLATION_ROOT = Path(_ptp_config.value('input_41d64bd27f'))
SUMMARY_ROOT = ROOT / _ptp_config.value('input_318ca9a4f8')
PACKAGE_ROOT = Path(_ptp_config.value('input_cb828ee177'))
BASE_PACKAGE_GLOB = '*sins of KALEIDO*v0.8*Atmosphere.zip'
OUTPUT_PACKAGE = PACKAGE_ROOT / '[NS-JP]sins of KALEIDO_简体中文补丁_v0.9_Atmosphere.zip'
STAGE = ROOT / _ptp_config.value('input_2efe467431')
ROMFS_PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/'
RASTER_POINT_SIZE = 60
ATLAS_WIDTH = 8192
FONT_ASSET_NAMES = {'Roboto-Regular SDF', 'DFGOTP3 SDF_termInfo', 'SourceHanSerifJP-Bold SDF', 'LXGW WenKai-Regular SDF', 'LXGW WenKai-Bold SDF'}
FONT_METRIC_FIELDS = ('m_Width', 'm_Height', 'm_HorizontalBearingX', 'm_HorizontalBearingY', 'm_HorizontalAdvance')

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def is_renderable_codepoint(code: int) -> bool:
    if code in (8203, 65279) or 65024 <= code <= 65039 or 917760 <= code <= 917999:
        return False
    return unicodedata.category(chr(code)) not in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp')

def find_one(paths: list[Path], label: str) -> Path:
    if len(paths) != 1:
        raise FileNotFoundError(f'Expected one {label}, found {paths}')
    return paths[0]

def font_codes(font_path: Path) -> tuple[set[int], str]:
    font = TTFont(font_path)
    family = font['name'].getDebugName(16) or font['name'].getDebugName(1)
    codes = set().union(*(table.cmap.keys() for table in font['cmap'].tables))
    if family != FONT_FAMILY:
        raise ValueError(f'Unexpected font family in {font_path}: {family!r}')
    return (codes, family)

def validate_glyph_pixels(atlas: Image.Image, glyphs_by_code: dict[int, dict], codes: set[int], font_name: str) -> None:
    blank = []
    for code in sorted(codes):
        if unicodedata.category(chr(code))[0] not in ('L', 'N', 'P', 'S'):
            continue
        glyph = glyphs_by_code.get(code)
        if glyph is None:
            blank.append(code)
            continue
        rect = glyph['m_GlyphRect']
        if rect['m_Width'] <= 0 or rect['m_Height'] <= 0:
            blank.append(code)
            continue
        top = atlas.height - rect['m_Y'] - rect['m_Height']
        crop = atlas.crop((rect['m_X'], top, rect['m_X'] + rect['m_Width'], top + rect['m_Height']))
        if crop.getextrema()[1] <= 127:
            blank.append(code)
    if blank:
        sample = ', '.join((f'U+{code:04X}' for code in blank[:24]))
        raise ValueError(f'Blank glyphs in {font_name}: {sample}')

def patch_font_asset(env, obj, tree, supported_codes: set[int], required_codes: set[int], glyph_cache: dict) -> dict:
    name = tree['m_Name']
    face = tree['m_FaceInfo']
    old_characters = tree['m_CharacterTable']
    old_glyphs = tree['m_GlyphTable']
    char_to_glyph = {item['m_Unicode']: item['m_GlyphIndex'] for item in old_characters}
    if len(char_to_glyph) != len(old_characters):
        raise ValueError(f'Duplicate Unicode entries in {name}')
    glyph_by_index = {item['m_Index']: item for item in old_glyphs}
    codes_by_index = {}
    for code, glyph_index in char_to_glyph.items():
        codes_by_index.setdefault(glyph_index, set()).add(code)
    codes_by_glyph = {}
    for code, glyph_index in sorted(char_to_glyph.items()):
        if is_renderable_codepoint(code) and code in supported_codes and (glyph_index in glyph_by_index):
            codes_by_glyph.setdefault(glyph_index, code)
    missing_glyphs = sorted(set(glyph_by_index) - set(codes_by_glyph))
    visible_unmapped_glyphs = {glyph_index for glyph_index in missing_glyphs if any((is_renderable_codepoint(code) for code in codes_by_index.get(glyph_index, set())))}
    missing_required = sorted(required_codes - supported_codes)
    if missing_required:
        sample = ', '.join((f'U+{code:04X}' for code in missing_required[:24]))
        raise ValueError(f'{FONT_FAMILY} lacks required characters: {sample}')
    new_codes = sorted(required_codes - set(char_to_glyph))
    render_codes = set(codes_by_glyph.values()) | set(new_codes)
    padding = int(tree['m_AtlasPadding'])
    bold = 'Bold' in face.get('m_StyleName', '') or 'Bold' in name
    cache_key = (padding, bold, frozenset(render_codes))
    cached = glyph_cache.get(cache_key)
    if cached is None:
        cached = sdf_atlas(render_codes, FONT_PATH, RASTER_POINT_SIZE, padding, bold, set(), width=ATLAS_WIDTH)
        glyph_cache[cache_key] = cached
    atlas, generated_glyphs, generated_characters = cached
    if atlas.width != ATLAS_WIDTH or atlas.height > ATLAS_WIDTH:
        raise ValueError(f'Unexpected high-resolution atlas size for {name}: {atlas.size}')
    generated_by_code = {character['m_Unicode']: deepcopy(glyph) for character, glyph in zip(generated_characters, generated_glyphs)}
    if set(generated_by_code) != render_codes:
        raise ValueError(f'Generated glyph set mismatch for {name}')
    texture_ref = tree['m_AtlasTextures'][int(tree['m_AtlasTextureIndex'])]
    if texture_ref['m_FileID'] != 0:
        raise ValueError(f'{name} uses an external texture atlas')
    texture = obj.assets_file.objects.get(texture_ref['m_PathID'])
    if texture is None or texture.type.name != 'Texture2D':
        raise ValueError(f'Atlas texture missing for {name}')
    texture_tree = texture.read_typetree()
    old_format = int(texture_tree['m_TextureFormat'])
    old_atlas_image = texture.read().image.convert('RGBA').getchannel('A')
    old_glyphs_to_preserve = [glyph_by_index[index] for index in visible_unmapped_glyphs if glyph_by_index[index]['m_GlyphRect']['m_Width'] > 0 and glyph_by_index[index]['m_GlyphRect']['m_Height'] > 0]
    preserved_crops = []
    preserved_x = 0
    preserved_y = atlas.height
    preserved_row_height = 0
    for old_glyph in old_glyphs_to_preserve:
        rect = old_glyph['m_GlyphRect']
        source_top = old_atlas_image.height - rect['m_Y'] - rect['m_Height']
        source_left = rect['m_X']
        crop_left = max(0, source_left - padding)
        crop_top = max(0, source_top - padding)
        crop_right = min(old_atlas_image.width, source_left + rect['m_Width'] + padding)
        crop_bottom = min(old_atlas_image.height, source_top + rect['m_Height'] + padding)
        crop = old_atlas_image.crop((crop_left, crop_top, crop_right, crop_bottom))
        if crop.width > ATLAS_WIDTH:
            raise ValueError(f'Unsupported glyph crop is wider than the atlas in {name}')
        if preserved_x + crop.width > ATLAS_WIDTH:
            preserved_y += preserved_row_height
            preserved_x = 0
            preserved_row_height = 0
        preserved_crops.append({'glyph': deepcopy(old_glyph), 'image': crop, 'x': preserved_x, 'y': preserved_y, 'glyph_offset_x': source_left - crop_left, 'glyph_offset_y': source_top - crop_top})
        preserved_x += crop.width
        preserved_row_height = max(preserved_row_height, crop.height)
    required_height = preserved_y + preserved_row_height
    final_height = 1 << math.ceil(math.log2(max(1024, required_height)))
    if final_height > ATLAS_WIDTH:
        raise ValueError(f'Cannot preserve unsupported glyphs in {name} within {ATLAS_WIDTH}px atlas')
    final_atlas = Image.new('L', (ATLAS_WIDTH, final_height), 0)
    generated_y_offset = final_height - atlas.height
    final_atlas.paste(atlas, (0, 0))
    preserved_glyphs_by_index = {}
    for item in preserved_crops:
        final_atlas.paste(item['image'], (item['x'], item['y']))
        glyph = item['glyph']
        rect = glyph['m_GlyphRect']
        rect['m_X'] = item['x'] + item['glyph_offset_x']
        rect['m_Y'] = final_height - item['y'] - item['glyph_offset_y'] - rect['m_Height']
        preserved_glyphs_by_index[glyph['m_Index']] = glyph
    for glyph in generated_by_code.values():
        glyph['m_GlyphRect']['m_Y'] += generated_y_offset
    validate_glyph_pixels(final_atlas, generated_by_code, render_codes, name)
    rgba = Image.new('RGBA', final_atlas.size, (255, 255, 255, 255))
    rgba.putalpha(final_atlas)
    encoded, format_id = image_to_texture2d(rgba, 1, texture.platform, texture_tree.get('m_PlatformBlob'))
    if int(format_id) != old_format:
        raise ValueError(f'Texture format changed for {name}: {old_format} -> {format_id}')
    texture_tree.update({'m_Width': final_atlas.width, 'm_Height': final_atlas.height, 'm_CompleteImageSize': len(encoded), 'm_TextureFormat': int(format_id), 'm_MipCount': 1, 'image data': encoded, 'm_StreamData': {'offset': 0, 'size': 0, 'path': ''}})
    texture.save_typetree(texture_tree)
    metric_scale = float(face['m_PointSize']) / RASTER_POINT_SIZE
    packed_glyphs = []
    for old_glyph in old_glyphs:
        glyph_index = old_glyph['m_Index']
        if glyph_index in codes_by_glyph:
            generated = deepcopy(generated_by_code[codes_by_glyph[glyph_index]])
            generated['m_Index'] = glyph_index
            generated['m_AtlasIndex'] = 0
            for field in FONT_METRIC_FIELDS:
                generated['m_Metrics'][field] *= metric_scale
        else:
            generated = deepcopy(preserved_glyphs_by_index.get(glyph_index, old_glyph))
            generated['m_AtlasIndex'] = 0
            if glyph_index not in visible_unmapped_glyphs:
                generated['m_Metrics']['m_Width'] = 0.0
                generated['m_Metrics']['m_Height'] = 0.0
                generated['m_Metrics']['m_HorizontalBearingX'] = 0.0
                generated['m_Metrics']['m_HorizontalBearingY'] = 0.0
                generated['m_GlyphRect'] = {'m_X': 0, 'm_Y': 0, 'm_Width': 0, 'm_Height': 0}
        packed_glyphs.append(generated)
    next_glyph_index = max(glyph_by_index, default=0) + 1
    character_table = deepcopy(old_characters)
    for offset, code in enumerate(new_codes):
        glyph = deepcopy(generated_by_code[code])
        glyph['m_Index'] = next_glyph_index + offset
        glyph['m_AtlasIndex'] = 0
        for field in FONT_METRIC_FIELDS:
            glyph['m_Metrics'][field] *= metric_scale
        packed_glyphs.append(glyph)
        character_table.append({'m_ElementType': 1, 'm_Unicode': code, 'm_GlyphIndex': next_glyph_index + offset, 'm_Scale': 1.0})
    face['m_FamilyName'] = FONT_FAMILY
    tree['m_CharacterTable'] = character_table
    tree['m_GlyphTable'] = packed_glyphs
    tree['m_AtlasWidth'] = final_atlas.width
    tree['m_AtlasHeight'] = final_atlas.height
    tree['m_AtlasPopulationMode'] = 0
    tree['m_IsMultiAtlasTexturesEnabled'] = 0
    if 'm_FontFeatureTable' in tree:
        tree['m_FontFeatureTable']['m_GlyphPairAdjustmentRecords'] = []
    obj.save_typetree(tree)
    material_count = update_materials(env, texture.path_id, final_atlas.width, final_atlas.height, 2 * padding)
    return {'asset': name, 'family': face['m_FamilyName'], 'style': face['m_StyleName'], 'point_size': face['m_PointSize'], 'raster_point_size': RASTER_POINT_SIZE, 'path_id': obj.path_id, 'texture_path_id': texture.path_id, 'atlas': [final_atlas.width, final_atlas.height], 'texture_format': int(format_id), 'character_count': len(character_table), 'glyph_count': len(packed_glyphs), 'added_required_characters': len(new_codes), 'preserved_unsupported_glyphs': len(missing_glyphs), 'material_count': material_count}

def patch_native_font(obj, font_data: bytes) -> dict | None:
    tree = obj.read_typetree()
    if tree.get('m_Name') != 'Roboto-Regular' or not tree.get('m_FontData'):
        return None
    old_size = len(tree['m_FontData'])
    tree['m_FontData'] = font_data
    tree['m_FontNames'] = [FONT_FAMILY]
    obj.save_typetree(tree)
    return {'path_id': obj.path_id, 'asset_name': tree['m_Name'], 'font_names': tree['m_FontNames'], 'old_font_bytes': old_size, 'new_font_bytes': len(font_data), 'font_sha256': sha256(font_data)}

def patch_unity_file(data: bytes, label: str, font_data: bytes, supported_codes: set[int], required_codes: set[int], glyph_cache: dict) -> tuple[bytes, list[dict], list[dict], list[dict]]:
    env = UnityPy.load(data)
    native_fonts = []
    static_fonts = []
    skipped_external_fonts = []
    found_font_names = set()
    for obj in env.objects:
        if obj.type.name == 'Font':
            try:
                result = patch_native_font(obj, font_data)
            except Exception:
                raise
            if result is not None:
                native_fonts.append(result)
            continue
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' not in tree:
            continue
        name = tree.get('m_Name')
        if name not in FONT_ASSET_NAMES:
            continue
        texture_ref = tree['m_AtlasTextures'][int(tree['m_AtlasTextureIndex'])]
        if texture_ref['m_FileID'] != 0:
            if name != 'SourceHanSerifJP-Bold SDF':
                raise ValueError(f'{name} uses an external texture atlas')
            skipped_external_fonts.append({'bundle': label, 'asset': name, 'path_id': obj.path_id, 'external_file_id': texture_ref['m_FileID'], 'external_path_id': texture_ref['m_PathID']})
            continue
        result = patch_font_asset(env, obj, tree, supported_codes, required_codes, glyph_cache)
        result['bundle'] = label
        static_fonts.append(result)
        found_font_names.add(name)
    if not native_fonts and (not static_fonts):
        return (data, native_fonts, static_fonts, skipped_external_fonts)
    packed = next(iter(env.files.values())).save(packer='original')
    checked = UnityPy.load(packed)
    checked_native = {obj.path_id: obj for obj in checked.objects if obj.type.name == 'Font'}
    for result in native_fonts:
        obj = checked_native.get(result['path_id'])
        if obj is None:
            raise ValueError(f'Native font missing after readback in {label}')
        tree = obj.read_typetree()
        if bytes(tree.get('m_FontData') or b'') != font_data or list(tree.get('m_FontNames') or []) != [FONT_FAMILY]:
            raise ValueError(f'Native font source/family failed readback in {label}')
    checked_static = {}
    for obj in checked.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if tree.get('m_Name') in FONT_ASSET_NAMES and 'm_CharacterTable' in tree:
            checked_static[obj.path_id] = (obj, tree)
    if len(checked_static) < len(static_fonts):
        raise ValueError(f'Static font missing after readback in {label}')
    for result in static_fonts:
        obj, tree = checked_static[result['path_id']]
        if tree['m_FaceInfo']['m_FamilyName'] != FONT_FAMILY:
            raise ValueError(f'Static font family failed readback in {label}')
        char_map = {item['m_Unicode']: item['m_GlyphIndex'] for item in tree['m_CharacterTable']}
        glyph_map = {item['m_Index']: item for item in tree['m_GlyphTable']}
        missing = required_codes - set(char_map)
        if missing:
            sample = ', '.join((f'U+{code:04X}' for code in sorted(missing)[:24]))
            raise ValueError(f'Required characters missing in {label}: {sample}')
        for code in required_codes:
            glyph = glyph_map.get(char_map[code])
            if glyph is None or glyph['m_AtlasIndex'] != 0:
                raise ValueError(f'Invalid glyph mapping in {label}: U+{code:04X}')
            rect = glyph['m_GlyphRect']
            if rect['m_X'] < 0 or rect['m_Y'] < 0 or rect['m_X'] + rect['m_Width'] > tree['m_AtlasWidth'] or (rect['m_Y'] + rect['m_Height'] > tree['m_AtlasHeight']):
                raise ValueError(f'Glyph outside atlas in {label}: U+{code:04X}')
        texture_ref = tree['m_AtlasTextures'][int(tree['m_AtlasTextureIndex'])]
        texture = obj.assets_file.objects.get(texture_ref['m_PathID'])
        if texture is None or texture.type.name != 'Texture2D':
            raise ValueError(f'Atlas texture missing after readback in {label}')
        texture_tree = texture.read_typetree()
        if texture_tree['m_Width'] != tree['m_AtlasWidth'] or texture_tree['m_Height'] != tree['m_AtlasHeight']:
            raise ValueError(f'Atlas texture dimensions failed readback in {label}')
        decoded_atlas = texture.read().image.convert('RGBA').getchannel('A')
        readback_glyphs = {code: glyph_map.get(glyph_index) for code, glyph_index in char_map.items()}
        validate_glyph_pixels(decoded_atlas, readback_glyphs, required_codes, f"{label}/{tree['m_Name']} readback")
    return (packed, native_fonts, static_fonts, skipped_external_fonts)

def build() -> dict:
    if STAGE.exists():
        raise FileExistsError(f'Refusing to reuse existing stage: {STAGE}')
    if OUTPUT_PACKAGE.exists():
        raise FileExistsError(f'Refusing to overwrite existing package: {OUTPUT_PACKAGE}')
    base_package = find_one(list(PACKAGE_ROOT.glob(BASE_PACKAGE_GLOB)), 'v0.8 package')
    translation_archive = find_one(list(TRANSLATION_ROOT.glob('*sins of KALEIDO*.zip')), 'translation archive')
    summary_path = find_one(list(SUMMARY_ROOT.glob('*.json')), 'existing build summary')
    required_codes, translated_rows = load_required_codepoints(translation_archive, summary_path)
    supported_codes, family = font_codes(FONT_PATH)
    missing = sorted(required_codes - supported_codes)
    if missing:
        sample = ', '.join((f'U+{code:04X}' for code in missing[:24]))
        raise ValueError(f'{family} lacks required translated glyphs: {sample}')
    font_data = FONT_PATH.read_bytes()
    stage_bundles = STAGE / 'rebuilt_bundles'
    stage_bundles.mkdir(parents=True)
    replacements = {}
    original_bundles = {}
    native_font_results = []
    static_font_results = []
    skipped_external_font_results = []
    glyph_cache = {}
    summary_name = None
    instructions_name = None
    package_members = []
    with zipfile.ZipFile(base_package, 'r') as source:
        package_members = [item.filename for item in source.infolist()]
        if len(package_members) != len(set(package_members)):
            raise ValueError('The v0.8 package contains duplicate member paths')
        for name in package_members:
            member_path = PurePosixPath(name)
            if member_path.is_absolute() or '..' in member_path.parts or (not member_path.parts) or (':' in member_path.parts[0]):
                raise ValueError(f'Unsafe package member path: {name}')
        summary_candidates = []
        instruction_candidates = []
        for name in package_members:
            if not name.lower().endswith('.json'):
                continue
            try:
                value = json.loads(source.read(name).decode('utf-8-sig'))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if value.get('title_id') == TITLE_ID and 'payload_sha256' in value:
                summary_candidates.append(name)
        instruction_candidates = [name for name in package_members if '/' not in name and name.lower().endswith('.txt') and (not name.endswith('/'))]
        summary_name = find_one([Path(name) for name in summary_candidates], 'package build summary').as_posix()
        instructions_name = find_one([Path(name) for name in instruction_candidates], 'package instruction document').as_posix()
        summary = json.loads(source.read(summary_name).decode('utf-8-sig'))
        if summary.get('title_id') != TITLE_ID or summary.get('patch_version') != 'v0.8':
            raise ValueError('The selected base package is not the expected v0.8 build')
        expected_payloads = dict(summary['payload_sha256'])
        for relative in expected_payloads:
            member = ROMFS_PREFIX + relative
            if member not in package_members:
                raise ValueError(f'v0.8 payload missing from package: {relative}')
        candidate_relative = [relative for relative in expected_payloads if relative == 'Data/resources.assets' or (relative.startswith('Data/StreamingAssets/aa/Switch/') and relative.endswith('.bundle'))]
        rebuilt_payloads = {}
        for relative in candidate_relative:
            member = ROMFS_PREFIX + relative
            current_data = source.read(member)
            if sha256(current_data) != expected_payloads[relative]:
                raise ValueError(f'v0.8 payload hash mismatch: {relative}')
            if relative.endswith('.bundle'):
                bundle_name = Path(relative).name
                packed, native_fonts, static_fonts, skipped_external_fonts = patch_unity_file(current_data, bundle_name, font_data, supported_codes, required_codes, glyph_cache)
                skipped_external_font_results.extend(skipped_external_fonts)
                if not native_fonts and (not static_fonts):
                    continue
                original_bundles[bundle_name] = current_data
                native_font_results.extend(({'bundle': bundle_name, **result} for result in native_fonts))
                static_font_results.extend(static_fonts)
            else:
                packed, native_fonts, static_fonts, skipped_external_fonts = patch_unity_file(current_data, Path(relative).name, font_data, supported_codes, required_codes, glyph_cache)
                skipped_external_font_results.extend(skipped_external_fonts)
                if not native_fonts:
                    raise ValueError('The shared resources.assets font was not rebuilt')
                native_font_results.extend(({'bundle': Path(relative).name, **result} for result in native_fonts))
                static_font_results.extend(static_fonts)
            replacements[member] = packed
            rebuilt_payloads[relative] = packed
            if relative.endswith('.bundle'):
                (stage_bundles / Path(relative).name).write_bytes(packed)
        if not any((result['bundle'] == 'resources.assets' for result in native_font_results)):
            raise ValueError('The shared Roboto Font asset was not rebuilt')
        if not any((result['asset'] == 'LXGW WenKai-Regular SDF' for result in static_font_results)):
            raise ValueError('The runtime dialogue regular font was not rebuilt')
        if not any((result['asset'] == 'LXGW WenKai-Bold SDF' for result in static_font_results)):
            raise ValueError('The runtime nameplate bold font was not rebuilt')
        catalog_member = next((name for name in package_members if name.endswith('/Data/StreamingAssets/aa/catalog.bin')), None)
        if catalog_member is None:
            raise ValueError('The v0.8 package has no Addressables catalog')
        old_catalog = source.read(catalog_member)
        bundle_updates = {relative: data for relative, data in rebuilt_payloads.items() if relative.endswith('.bundle')}
        catalog, catalog_proof = patch_binary_catalog(old_catalog, bundle_updates, original_bundles)
        replacements[catalog_member] = catalog
        summary['patch_version'] = 'v0.9'
        summary['runtime_tested'] = False
        summary['font_quality_rebuild'] = {'font_source': str(FONT_PATH), 'font_source_sha256': sha256(font_data), 'font_family': family, 'native_font_family_references': [FONT_FAMILY], 'raster_point_size': RASTER_POINT_SIZE, 'atlas_width_limit': ATLAS_WIDTH, 'required_translated_codepoints': len(required_codes), 'translation_database_rows': translated_rows, 'native_font_objects': len(native_font_results), 'static_font_assets': len(static_font_results), 'static_fonts': static_font_results, 'skipped_external_atlas_fonts': skipped_external_font_results, 'native_fonts': native_font_results, 'catalog_updates': catalog_proof, 'runtime_tested': False}
        summary.setdefault('addressables', {})['font_quality_catalog'] = catalog_proof
        payload_hashes = {}
        payload_sizes = {}
        for relative in expected_payloads:
            member = ROMFS_PREFIX + relative
            if member in replacements:
                data = replacements[member]
            elif member == catalog_member:
                data = catalog
            else:
                data = source.read(member)
            payload_hashes[relative] = sha256(data)
            payload_sizes[relative] = len(data)
        summary['payload_sha256'] = payload_hashes
        summary['payload_sizes'] = payload_sizes
        summary_bytes = (json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        replacements[summary_name] = summary_bytes
        instructions = source.read(instructions_name).decode('utf-8-sig')
        instructions = instructions.replace('v0.8', 'v0.9')
        instructions += f'\n\nv0.9 字体修订：保留 v0.8 汉化数据；对白、名札、Log 和系统字体资源改用 LXGW WenKai 字形；更新 Unity 动态 Font 的嵌入 TTF 与字体族引用；TMP SDF 以 {RASTER_POINT_SIZE} px 重新栅格化并扩大 Atlas，维持原字号与样式。Addressables CRC/size 已更新。静态校验通过，尚未进行游戏内视觉复测。\n'
        replacements[instructions_name] = instructions.encode('utf-8')
        with zipfile.ZipFile(OUTPUT_PACKAGE, 'w', allowZip64=True) as output:
            for item in source.infolist():
                data = replacements.pop(item.filename, None)
                if data is None:
                    data = source.read(item.filename)
                output.writestr(item, data)
            if replacements:
                raise ValueError(f'Package replacements were not written: {sorted(replacements)}')
    with zipfile.ZipFile(OUTPUT_PACKAGE, 'r') as check:
        if check.testzip() is not None:
            raise ValueError('Output package ZIP CRC verification failed')
        names = [item.filename for item in check.infolist()]
        if len(names) != len(set(names)):
            raise ValueError('Output package contains duplicate member paths')
        final_summary = json.loads(check.read(summary_name).decode('utf-8-sig'))
        if final_summary.get('patch_version') != 'v0.9':
            raise ValueError('Output package version failed readback')
        for relative, expected_hash in final_summary['payload_sha256'].items():
            member = ROMFS_PREFIX + relative
            if member not in names or sha256(check.read(member)) != expected_hash:
                raise ValueError(f'Output package payload hash mismatch: {relative}')
    report = {'output_package': str(OUTPUT_PACKAGE), 'package_bytes': OUTPUT_PACKAGE.stat().st_size, 'package_sha256': sha256(OUTPUT_PACKAGE.read_bytes()), 'font_source': str(FONT_PATH), 'font_family': family, 'required_translated_codepoints': len(required_codes), 'native_font_objects': len(native_font_results), 'static_font_assets': len(static_font_results), 'skipped_external_atlas_fonts': len(skipped_external_font_results), 'rebuilt_bundles': len(rebuilt_payloads), 'catalog_updates': len(catalog_proof), 'payloads_checked': len(final_summary['payload_sha256']), 'runtime_tested': False}
    (STAGE / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report
if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
