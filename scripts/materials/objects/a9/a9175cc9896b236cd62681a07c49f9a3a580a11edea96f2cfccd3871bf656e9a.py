from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
DEPS = ROOT / _ptp_config.value('input_a788a8ac82') / 'pydeps'
sys.path.insert(0, str(DEPS))
sys.path.insert(0, str(ROOT / 'tools'))
import UnityPy
from fontTools.ttLib import TTFont
from PIL import Image
from UnityPy.export.Texture2DConverter import image_to_texture2d
from sins_kaleido_patch import sdf_atlas, update_materials
BUNDLE_NAME = 'f9d31e422018fd73a8aeb2371a5e6b07.bundle'
FONT_ASSET_NAMES = {'NotoSansJP-Regular SDF': 'Roboto-Regular SDF', 'NotoSansJP-Bold SDF': 'Roboto-Bold SDF'}
NEW_ATLAS_HEIGHT = 8192

def extract_roboto(resources_assets: Path, destination: Path) -> tuple[bytes, set[int]]:
    env = UnityPy.load(str(resources_assets))
    fonts = []
    for obj in env.objects:
        if obj.type.name != 'Font':
            continue
        tree = obj.read_typetree()
        if tree.get('m_Name') == 'Roboto-Regular':
            data = bytes(tree.get('m_FontData') or b'')
            if data:
                fonts.append(data)
    if len(fonts) != 1:
        raise ValueError(f'Expected one original Roboto Font asset, found {len(fonts)}')
    data = fonts[0]
    destination.write_bytes(data)
    font = TTFont(destination)
    codes = set().union(*(table.cmap.keys() for table in font['cmap'].tables))
    return (data, codes)

def patch_font(env, obj, tree, font_path: Path, supported_codes: set[int], old_name: str, new_name: str) -> dict:
    face = tree['m_FaceInfo']
    point_size = int(round(face['m_PointSize']))
    padding = int(tree['m_AtlasPadding'])
    bold = 'Bold' in face.get('m_StyleName', '') or 'Bold' in old_name
    old_characters = tree['m_CharacterTable']
    old_glyphs = tree['m_GlyphTable']
    char_to_glyph = {item['m_Unicode']: item['m_GlyphIndex'] for item in old_characters}
    glyph_by_index = {item['m_Index']: item for item in old_glyphs}
    codes_by_glyph = {}
    for code in sorted(set(char_to_glyph) & supported_codes):
        glyph_index = char_to_glyph[code]
        if glyph_index in glyph_by_index:
            codes_by_glyph.setdefault(glyph_index, code)
    if not codes_by_glyph:
        raise ValueError(f'No Roboto-supported glyphs in {old_name}')
    atlas, generated_glyphs, generated_characters = sdf_atlas(set(codes_by_glyph.values()), font_path, point_size, padding, bold, set())
    generated_by_code = {character['m_Unicode']: glyph for character, glyph in zip(generated_characters, generated_glyphs)}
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
    if atlas.height > old_height:
        raise ValueError(f'Roboto atlas too tall for reserved region: {atlas.size}')
    new_alpha = Image.new('L', (old_width, NEW_ATLAS_HEIGHT), 0)
    new_alpha.paste(old_image.getchannel('A'), (0, NEW_ATLAS_HEIGHT - old_height))
    new_alpha.paste(atlas, (0, 0))
    packed_glyphs = []
    for old_glyph in old_glyphs:
        glyph_index = old_glyph['m_Index']
        code = codes_by_glyph.get(glyph_index)
        if code is None:
            packed_glyphs.append(deepcopy(old_glyph))
            continue
        generated = deepcopy(generated_by_code[code])
        generated['m_Index'] = glyph_index
        generated['m_GlyphRect']['m_Y'] += NEW_ATLAS_HEIGHT - atlas.height
        generated['m_AtlasIndex'] = 0
        packed_glyphs.append(generated)
    rgba = Image.new('RGBA', new_alpha.size, (255, 255, 255, 255))
    rgba.putalpha(new_alpha)
    encoded, format_id = image_to_texture2d(rgba, 1, texture.platform, texture_tree.get('m_PlatformBlob'))
    texture_tree.update({'m_Width': old_width, 'm_Height': NEW_ATLAS_HEIGHT, 'm_CompleteImageSize': len(encoded), 'm_TextureFormat': int(format_id), 'm_MipCount': 1, 'image data': encoded, 'm_StreamData': {'offset': 0, 'size': 0, 'path': ''}})
    texture.save_typetree(texture_tree)
    face['m_FamilyName'] = 'Roboto'
    tree['m_Name'] = new_name
    tree['m_GlyphTable'] = packed_glyphs
    tree['m_AtlasWidth'] = old_width
    tree['m_AtlasHeight'] = NEW_ATLAS_HEIGHT
    tree['m_AtlasPopulationMode'] = 0
    obj.save_typetree(tree)
    material_count = update_materials(env, texture.path_id, old_width, NEW_ATLAS_HEIGHT, 2 * padding)
    cjk_samples = {}
    for character in ('中', '日', '漢'):
        code = ord(character)
        glyph_index = char_to_glyph.get(code)
        glyph = glyph_by_index.get(glyph_index)
        if glyph:
            cjk_samples[character] = {'glyph_index': glyph_index, 'atlas_index': glyph['m_AtlasIndex'], 'rect': glyph['m_GlyphRect']}
    return {'original_name': old_name, 'target_name': new_name, 'path_id': obj.path_id, 'point_size': face['m_PointSize'], 'style': face['m_StyleName'], 'original_atlas': [old_width, old_height], 'target_atlas': [old_width, NEW_ATLAS_HEIGHT], 'roboto_glyphs': len(codes_by_glyph), 'preserved_character_count': len(old_characters), 'material_count': material_count, 'cjk_samples': cjk_samples, 'texture_path_id': texture.path_id}

def validate_bundle(data: bytes, expected: dict[str, dict], original: dict[str, dict]) -> None:
    env = UnityPy.load(data)
    found = {}
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        tree = obj.read_typetree()
        if 'm_CharacterTable' not in tree or tree.get('m_Name') not in {'Roboto-Regular SDF', 'Roboto-Bold SDF'}:
            continue
        name = tree['m_Name']
        face = tree['m_FaceInfo']
        old = original[name]
        if face['m_FamilyName'] != 'Roboto':
            raise ValueError(f'Font family failed readback: {name}')
        if face['m_PointSize'] != old['point_size'] or face['m_StyleName'] != old['style']:
            raise ValueError(f'Font size/style changed: {name}')
        if len(tree['m_CharacterTable']) != old['preserved_character_count']:
            raise ValueError(f'Character table changed: {name}')
        glyphs = {glyph['m_Index']: glyph for glyph in tree['m_GlyphTable']}
        char_map = {item['m_Unicode']: item['m_GlyphIndex'] for item in tree['m_CharacterTable']}
        for code in (ord('A'), ord('a'), ord('0')):
            if code in char_map and glyphs[char_map[code]]['m_GlyphRect']['m_Y'] < 4096:
                raise ValueError(f'Roboto glyph not relocated into its atlas region: {name} U+{code:04X}')
        for code in (ord('中'), ord('日'), ord('漢')):
            if code in char_map and glyphs[char_map[code]]['m_GlyphRect']['m_Y'] >= 4096:
                raise ValueError(f'CJK glyph was not preserved in its original atlas region: {name} U+{code:04X}')
        found[name] = {'path_id': obj.path_id, 'family': face['m_FamilyName'], 'point_size': face['m_PointSize'], 'style': face['m_StyleName'], 'atlas': [tree['m_AtlasWidth'], tree['m_AtlasHeight']]}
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
    if consumer_fonts.get('DialogueText') != 'Roboto-Regular SDF':
        raise ValueError(f'DialogueText font reference mismatch: {consumer_fonts}')
    if consumer_fonts.get('AuthorNameText') != 'Roboto-Bold SDF':
        raise ValueError(f'AuthorNameText font reference mismatch: {consumer_fonts}')

def patch(input_bundle: Path, resources_assets: Path, output_dir: Path) -> dict:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f'Refusing to reuse non-empty output stage: {output_dir}')
    output_dir.mkdir(parents=True, exist_ok=True)
    font_path = output_dir / 'Roboto-Regular.ttf'
    font_data, supported_codes = extract_roboto(resources_assets, font_path)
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
        original_fonts[new_name] = {'point_size': tree['m_FaceInfo']['m_PointSize'], 'style': tree['m_FaceInfo']['m_StyleName'], 'preserved_character_count': len(tree['m_CharacterTable'])}
        changes.append(patch_font(source_env, obj, tree, font_path, supported_codes, old_name, new_name))
    if {item['target_name'] for item in changes} != set(FONT_ASSET_NAMES.values()):
        raise ValueError(f'Expected dialogue and nameplate fonts, found {changes}')
    packed = next(iter(source_env.files.values())).save(packer='original')
    validate_bundle(packed, {item['target_name']: item for item in changes}, original_fonts)
    output_bundle = output_dir / BUNDLE_NAME
    output_bundle.write_bytes(packed)
    report = {'source_bundle': str(input_bundle), 'source_bundle_sha256': hashlib.sha256(input_bundle.read_bytes()).hexdigest(), 'output_bundle': str(output_bundle), 'output_bundle_sha256': hashlib.sha256(packed).hexdigest(), 'source_roboto_sha256': hashlib.sha256(font_data).hexdigest(), 'source_roboto_bytes': len(font_data), 'roboto_cjk_codepoints': sum((13312 <= code <= 40959 for code in supported_codes)), 'runtime_consumers': {'DialogueText': 'Roboto-Regular SDF', 'AuthorNameText': 'Roboto-Bold SDF'}, 'fonts': changes, 'static_runtime_tested': False}
    (output_dir / 'font_fix_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--input-bundle', type=Path, default=ROOT / _ptp_config.value('input_a788a8ac82') / 'opened_bundles' / BUNDLE_NAME)
    parser.add_argument('--resources-assets', type=Path, default=ROOT / _ptp_config.value('input_3ba4e3b636') / 'source_assets' / 'Data' / 'resources.assets')
    parser.add_argument('--output-dir', type=Path, default=ROOT / _ptp_config.value('input_70cd008db1'))
    args = parser.parse_args()
    report = patch(args.input_bundle, args.resources_assets, args.output_dir)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
