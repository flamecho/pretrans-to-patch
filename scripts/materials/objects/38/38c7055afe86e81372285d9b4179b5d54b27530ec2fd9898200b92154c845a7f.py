from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import unicodedata
import zipfile
ROOT = Path(__file__).resolve().parents[1]
DEPS = ROOT / _ptp_config.value('input_4f08568d36') / 'pydeps'
sys.path.insert(0, str(DEPS))
sys.path.insert(0, str(ROOT / 'tools'))
import UnityPy
from fontTools.ttLib import TTFont
from PIL import Image
from unity_addressables_catalog import bundle_crc
from UnityPy.export.Texture2DConverter import image_to_texture2d
from sins_kaleido_patch import sdf_atlas, update_materials
BUNDLE_NAME = 'f9d31e422018fd73a8aeb2371a5e6b07.bundle'
FONT_SOURCE = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
FONT_FAMILY = 'LXGW WenKai'
FONT_ASSET_NAMES = {'NotoSansJP-Regular SDF': 'LXGW WenKai-Regular SDF', 'NotoSansJP-Bold SDF': 'LXGW WenKai-Bold SDF'}
TRANSLATION_ROOT = Path(_ptp_config.value('input_d0c3321ec9'))
BASE_BUILD_ROOT = ROOT / _ptp_config.value('input_522da845cd')

def is_renderable_codepoint(code: int) -> bool:
    if code in (8203, 65279) or 65024 <= code <= 65039 or 917760 <= code <= 917999:
        return False
    return unicodedata.category(chr(code)) not in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp')

def load_required_codepoints(translation_archive: Path, summary_path: Path) -> tuple[set[int], int]:
    with zipfile.ZipFile(translation_archive) as archive:
        database_name = next((name for name in archive.namelist() if name.lower().endswith('.sqlite')), None)
        if database_name is None:
            raise ValueError(f'No SQLite translation database in {translation_archive}')
        database = sqlite3.connect(':memory:')
        database.deserialize(archive.read(database_name))
    required = set()
    translated_rows = 0
    for raw_translation, in database.execute('SELECT machineTrans FROM artificialtrans'):
        translations = json.loads(raw_translation, strict=False)
        target = translations.get('rengong')
        if isinstance(target, str):
            required.update(map(ord, target))
            translated_rows += 1
    database.close()
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    for target in summary.get('manual_visible_text_translations', {}).values():
        if isinstance(target, str):
            required.update(map(ord, target))
    return ({code for code in required if is_renderable_codepoint(code)}, translated_rows)

def load_font_codes(font_path: Path) -> tuple[set[int], str]:
    font = TTFont(font_path)
    family = font['name'].getDebugName(16) or font['name'].getDebugName(1)
    codes = set().union(*(table.cmap.keys() for table in font['cmap'].tables))
    if family != FONT_FAMILY:
        raise ValueError(f'Unexpected font family in {font_path}: {family!r}')
    return (codes, family)

def validate_generated_glyphs(atlas: Image.Image, glyphs_by_code: dict[int, dict], required_codes: set[int]) -> None:
    blank = []
    for code in sorted(required_codes):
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
        image = atlas.crop((rect['m_X'], top, rect['m_X'] + rect['m_Width'], top + rect['m_Height']))
        if image.getextrema()[1] <= 127:
            blank.append(code)
    if blank:
        sample = ', '.join((f'U+{code:04X}' for code in blank[:24]))
        raise ValueError(f'LXGW generated blank required glyphs: {sample}')

def patch_font(env, obj, tree, font_path: Path, supported_codes: set[int], required_codes: set[int], old_name: str, new_name: str) -> dict:
    face = tree['m_FaceInfo']
    original_point_size = face['m_PointSize']
    original_style = face['m_StyleName']
    point_size = int(round(original_point_size))
    padding = int(tree['m_AtlasPadding'])
    bold = 'Bold' in original_style or 'Bold' in old_name
    old_characters = tree['m_CharacterTable']
    old_glyphs = tree['m_GlyphTable']
    char_to_glyph = {item['m_Unicode']: item['m_GlyphIndex'] for item in old_characters}
    if len(char_to_glyph) != len(old_characters):
        raise ValueError(f'Duplicate Unicode entries in {old_name}')
    glyph_by_index = {item['m_Index']: item for item in old_glyphs}
    codes_by_glyph = {}
    for code, glyph_index in sorted(char_to_glyph.items()):
        if is_renderable_codepoint(code) and code in supported_codes and (glyph_index in glyph_by_index):
            codes_by_glyph.setdefault(glyph_index, code)
    missing_original_glyphs = sorted(set(glyph_by_index) - set(codes_by_glyph))
    if missing_original_glyphs:
        raise ValueError(f'LXGW cannot replace all referenced original glyphs in {old_name}: {missing_original_glyphs[:24]}')
    missing_required = sorted(required_codes - supported_codes)
    if missing_required:
        sample = ', '.join((f'U+{code:04X}' for code in missing_required[:24]))
        raise ValueError(f'LXGW lacks required translated characters: {sample}')
    new_codes = sorted(required_codes - set(char_to_glyph))
    all_codes = set(codes_by_glyph.values()) | set(new_codes)
    atlas, generated_glyphs, generated_characters = sdf_atlas(all_codes, font_path, point_size, padding, bold, set())
    generated_by_code = {character['m_Unicode']: glyph for character, glyph in zip(generated_characters, generated_glyphs)}
    rendered_by_code = {code: generated_by_code[canonical_code] for code, glyph_index in char_to_glyph.items() if (canonical_code := codes_by_glyph.get(glyph_index)) is not None}
    rendered_by_code.update({code: generated_by_code[code] for code in new_codes})
    validate_generated_glyphs(atlas, rendered_by_code, required_codes)
    target_texture = tree['m_AtlasTextures'][int(tree['m_AtlasTextureIndex'])]
    if target_texture['m_FileID'] != 0:
        raise ValueError(f'{old_name} uses an unexpected external atlas')
    texture = next((item for item in env.objects if item.path_id == target_texture['m_PathID'] and item.type.name == 'Texture2D'), None)
    if texture is None:
        raise ValueError(f'Atlas texture missing for {old_name}')
    texture_tree = texture.read_typetree()
    old_image = texture.read().image.convert('RGBA')
    old_width, old_height = old_image.size
    if old_width != 4096 or old_height != 4096 or atlas.width != old_width:
        raise ValueError(f'Unexpected atlas dimensions for {old_name}: {old_image.size}, {atlas.size}')
    rgba = Image.new('RGBA', atlas.size, (255, 255, 255, 255))
    rgba.putalpha(atlas)
    encoded, format_id = image_to_texture2d(rgba, 1, texture.platform, texture_tree.get('m_PlatformBlob'))
    texture_tree.update({'m_Width': atlas.width, 'm_Height': atlas.height, 'm_CompleteImageSize': len(encoded), 'm_TextureFormat': int(format_id), 'm_MipCount': 1, 'image data': encoded, 'm_StreamData': {'offset': 0, 'size': 0, 'path': ''}})
    texture.save_typetree(texture_tree)
    packed_glyphs = []
    for old_glyph in old_glyphs:
        glyph_index = old_glyph['m_Index']
        code = codes_by_glyph[glyph_index]
        generated = deepcopy(generated_by_code[code])
        generated['m_Index'] = glyph_index
        generated['m_AtlasIndex'] = 0
        packed_glyphs.append(generated)
    next_glyph_index = max(glyph_by_index, default=0) + 1
    character_table = deepcopy(old_characters)
    for offset, code in enumerate(new_codes):
        generated = deepcopy(generated_by_code[code])
        generated['m_Index'] = next_glyph_index + offset
        generated['m_AtlasIndex'] = 0
        packed_glyphs.append(generated)
        character_table.append({'m_ElementType': 1, 'm_Unicode': code, 'm_GlyphIndex': next_glyph_index + offset, 'm_Scale': 1.0})
    face['m_FamilyName'] = FONT_FAMILY
    tree['m_Name'] = new_name
    tree['m_CharacterTable'] = character_table
    tree['m_GlyphTable'] = packed_glyphs
    tree['m_AtlasWidth'] = atlas.width
    tree['m_AtlasHeight'] = atlas.height
    tree['m_AtlasPopulationMode'] = 0
    obj.save_typetree(tree)
    material_count = update_materials(env, texture.path_id, atlas.width, atlas.height, 2 * padding)
    return {'original_name': old_name, 'target_name': new_name, 'family': face['m_FamilyName'], 'path_id': obj.path_id, 'point_size': original_point_size, 'style': original_style, 'original_atlas': [old_width, old_height], 'target_atlas': [atlas.width, atlas.height], 'original_character_count': len(old_characters), 'added_translated_characters': len(new_codes), 'target_character_count': len(character_table), 'glyph_count': len(packed_glyphs), 'material_count': material_count, 'texture_path_id': texture.path_id}

def validate_bundle(data: bytes, expected: dict[str, dict], original: dict[str, dict], required_codes: set[int]) -> None:
    env = UnityPy.load(data)
    found = {}
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        tree = obj.read_typetree()
        name = tree.get('m_Name')
        if name not in expected or 'm_CharacterTable' not in tree:
            continue
        face = tree['m_FaceInfo']
        old = original[name]
        if face['m_FamilyName'] != FONT_FAMILY:
            raise ValueError(f'Font family failed readback: {name}')
        if face['m_PointSize'] != old['point_size'] or face['m_StyleName'] != old['style']:
            raise ValueError(f'Font size/style changed: {name}')
        if len(tree['m_CharacterTable']) != old['target_character_count']:
            raise ValueError(f'Character table length mismatch: {name}')
        if len(tree['m_GlyphTable']) != old['glyph_count']:
            raise ValueError(f'Glyph table length mismatch: {name}')
        glyphs = {glyph['m_Index']: glyph for glyph in tree['m_GlyphTable']}
        char_map = {item['m_Unicode']: item['m_GlyphIndex'] for item in tree['m_CharacterTable']}
        missing = required_codes - set(char_map)
        if missing:
            sample = ', '.join((f'U+{code:04X}' for code in sorted(missing)[:24]))
            raise ValueError(f'Translated characters missing in {name}: {sample}')
        for code in required_codes:
            glyph_index = char_map[code]
            glyph = glyphs.get(glyph_index)
            if glyph is None or glyph['m_AtlasIndex'] != 0:
                raise ValueError(f'Translated glyph index failed readback: {name} U+{code:04X}')
            rect = glyph['m_GlyphRect']
            if rect['m_X'] < 0 or rect['m_Y'] < 0 or rect['m_X'] + rect['m_Width'] > tree['m_AtlasWidth'] or (rect['m_Y'] + rect['m_Height'] > tree['m_AtlasHeight']):
                raise ValueError(f'Translated glyph rectangle outside atlas: {name} U+{code:04X}')
        found[name] = {'path_id': obj.path_id, 'family': face['m_FamilyName'], 'point_size': face['m_PointSize'], 'style': face['m_StyleName'], 'atlas': [tree['m_AtlasWidth'], tree['m_AtlasHeight']], 'characters': len(tree['m_CharacterTable']), 'glyphs': len(tree['m_GlyphTable'])}
    if set(found) != set(expected):
        raise ValueError(f'Font assets failed readback: {sorted(found)}')
    game_objects = {obj.path_id: obj for obj in env.objects if obj.type.name == 'GameObject'}
    consumer_fonts = {}
    for obj in game_objects.values():
        tree = obj.read_typetree()
        game_object_name = tree.get('m_Name')
        if game_object_name not in ('DialogueText', 'AuthorNameText'):
            continue
        for component in tree.get('m_Component', []):
            ref = component.get('component', {})
            target = obj.assets_file.objects.get(ref.get('m_PathID'))
            if target is None or target.type.name != 'MonoBehaviour':
                continue
            component_tree = target.read_typetree()
            font_ref = component_tree.get('m_fontAsset')
            if font_ref and font_ref.get('m_FileID') == 0:
                font_obj = obj.assets_file.objects.get(font_ref['m_PathID'])
                if font_obj is not None:
                    consumer_fonts[game_object_name] = font_obj.peek_name()
    if consumer_fonts.get('DialogueText') != FONT_ASSET_NAMES['NotoSansJP-Regular SDF']:
        raise ValueError(f'DialogueText font reference mismatch: {consumer_fonts}')
    if consumer_fonts.get('AuthorNameText') != FONT_ASSET_NAMES['NotoSansJP-Bold SDF']:
        raise ValueError(f'AuthorNameText font reference mismatch: {consumer_fonts}')

def patch(input_bundle: Path, translation_archive: Path, summary_path: Path, font_path: Path, output_dir: Path) -> dict:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f'Refusing to reuse non-empty output stage: {output_dir}')
    output_dir.mkdir(parents=True, exist_ok=True)
    font_data = font_path.read_bytes()
    staged_font = output_dir / font_path.name
    staged_font.write_bytes(font_data)
    supported_codes, family = load_font_codes(font_path)
    required_codes, translated_rows = load_required_codepoints(translation_archive, summary_path)
    missing_source_codes = sorted(required_codes - supported_codes)
    if missing_source_codes:
        sample = ', '.join((f'U+{code:04X}' for code in missing_source_codes[:24]))
        raise ValueError(f'{family} lacks visible translation codepoints: {sample}')
    source_env = UnityPy.load(str(input_bundle))
    original_fonts = {}
    changes = []
    for obj in source_env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        old_name = tree.get('m_Name')
        new_name = FONT_ASSET_NAMES.get(old_name)
        if new_name is None or 'm_CharacterTable' not in tree:
            continue
        original_fonts[new_name] = {'point_size': tree['m_FaceInfo']['m_PointSize'], 'style': tree['m_FaceInfo']['m_StyleName'], 'glyph_count': len(tree['m_GlyphTable']) + len(required_codes - {item['m_Unicode'] for item in tree['m_CharacterTable']}), 'target_character_count': len(tree['m_CharacterTable']) + len(required_codes - {item['m_Unicode'] for item in tree['m_CharacterTable']})}
        changes.append(patch_font(source_env, obj, tree, font_path, supported_codes, required_codes, old_name, new_name))
    if {item['target_name'] for item in changes} != set(FONT_ASSET_NAMES.values()):
        raise ValueError(f'Expected dialogue and nameplate fonts, found {changes}')
    packed = next(iter(source_env.files.values())).save(packer='original')
    validate_bundle(packed, {item['target_name']: item for item in changes}, original_fonts, required_codes)
    output_bundle = output_dir / BUNDLE_NAME
    output_bundle.write_bytes(packed)
    report = {'source_bundle': str(input_bundle), 'source_bundle_sha256': hashlib.sha256(input_bundle.read_bytes()).hexdigest(), 'output_bundle': str(output_bundle), 'output_bundle_sha256': hashlib.sha256(packed).hexdigest(), 'font_source': str(font_path), 'font_family': family, 'font_source_sha256': hashlib.sha256(font_data).hexdigest(), 'translation_archive': str(translation_archive), 'translation_database_rows': translated_rows, 'required_visible_codepoints': len(required_codes), 'runtime_consumers': {'DialogueText': FONT_ASSET_NAMES['NotoSansJP-Regular SDF'], 'AuthorNameText': FONT_ASSET_NAMES['NotoSansJP-Bold SDF']}, 'fonts': changes, 'runtime_tested': False}
    (output_dir / 'font_fix_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--input-bundle', type=Path, default=ROOT / _ptp_config.value('input_4f08568d36') / 'opened_bundles' / BUNDLE_NAME)
    parser.add_argument('--translation-archive', type=Path)
    parser.add_argument('--summary', type=Path)
    parser.add_argument('--font', type=Path, default=FONT_SOURCE)
    parser.add_argument('--output-dir', type=Path, default=ROOT / _ptp_config.value('input_0a5aa73189'))
    args = parser.parse_args()
    translation_archives = [args.translation_archive] if args.translation_archive else list(TRANSLATION_ROOT.glob('*sins of KALEIDO*.zip'))
    if len(translation_archives) != 1:
        raise FileNotFoundError(f'Expected one Sins of KALEIDO translation archive, found {translation_archives}')
    summaries = [args.summary] if args.summary else list(BASE_BUILD_ROOT.glob('*.json'))
    if len(summaries) != 1:
        raise FileNotFoundError(f'Expected one existing build summary, found {summaries}')
    report = patch(args.input_bundle, translation_archives[0], summaries[0], args.font, args.output_dir)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
