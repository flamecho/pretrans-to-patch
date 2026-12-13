from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import UnityPy
from PIL import Image, ImageFont
from repair_kamigami_tmp_font import DATA_MEMBER, SCENE_MEMBER, member_ending
from correct_kamigami_tmp_font_polarity import validate_glyph_polarity
ROOT = Path(__file__).resolve().parents[1]
TITLE_ID = '01006530151F0000'
PATCH_VERSION = '0.2.9'
SOURCE_SIZE_MULTIPLIER = 1.0
FONT_SIZE_MULTIPLIER = 1.0
SDF_SUPERSAMPLE = 4
DEFAULT_PACKAGE = Path(_ptp_config.value('input_d9e4f66b16'))
DEFAULT_FONT_BASE = ROOT / _ptp_config.value('input_357214e4d1') / 'kamigami_v020_rebuilt.zip'
DEFAULT_LEDGER = ROOT / _ptp_config.value('input_c7aeab837c') / 'translation_ledger.jsonl'
DEFAULT_FONT = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
DEFAULT_OUTPUT = Path(_ptp_config.value('input_c6ef0f399e'))
DEFAULT_WORK = ROOT / _ptp_config.value('input_1c6798ffb5')
FONT_ASSET_KEY = ('resources.assets', 932)
ATLAS_TEXTURE_KEY = ('resources.assets', 12)

def find_font_template(scene_bundle: bytes):
    environment = UnityPy.load(scene_bundle)
    for obj in environment.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' in tree and tree.get('m_Name', '').endswith(' SDF'):
            return obj.serialized_type.nodes
    raise ValueError('scene bundle has no TMP SDF type tree')

def read_bundle_member(archive: zipfile.ZipFile, suffix: str) -> bytes:
    matches = [name for name in archive.namelist() if name.endswith(suffix)]
    if len(matches) != 1:
        raise ValueError(f'expected one patch member ending in {suffix!r}, found {len(matches)}')
    return archive.read(matches[0])

def find_object(environment, type_name: str, key: tuple[str, int]):
    asset_name, path_id = key
    return next((obj for obj in environment.objects if obj.type.name == type_name and obj.assets_file.name == asset_name and (obj.path_id == path_id)))

def read_translated_visible_chars(ledger_path: Path, font_path: Path, point_size: int) -> tuple[set[str], set[str]]:
    translated_chars = set()
    with ledger_path.open(encoding='utf-8') as ledger_file:
        for line in ledger_file:
            translated_chars.update(json.loads(line)['target'])
    translated_chars = {character for character in translated_chars if ord(character) >= 32 and ord(character) != 173}
    face = ImageFont.truetype(str(font_path), point_size)
    visible = {character for character in translated_chars if all(face.getmask2(character, mode='L', anchor='ls')[0].size)}
    return (visible, translated_chars - visible)

def restore_original_tmp_atlas(current_bundle: bytes, baseline_bundle: bytes, template_nodes) -> bytes:
    current = UnityPy.load(current_bundle)
    baseline = UnityPy.load(baseline_bundle)
    current_font = find_object(current, 'MonoBehaviour', FONT_ASSET_KEY)
    baseline_font = find_object(baseline, 'MonoBehaviour', FONT_ASSET_KEY)
    current_tree = current_font.read_typetree(nodes=template_nodes, check_read=False)
    baseline_tree = baseline_font.read_typetree(nodes=template_nodes, check_read=False)
    for field in ('m_FaceInfo', 'm_AtlasWidth', 'm_AtlasHeight', 'm_CharacterTable', 'm_GlyphTable', 'm_UsedGlyphRects', 'm_FreeGlyphRects'):
        current_tree[field] = baseline_tree[field]
    current_font.save_typetree(current_tree, nodes=template_nodes)
    current_texture = find_object(current, 'Texture2D', ATLAS_TEXTURE_KEY).read()
    baseline_texture = find_object(baseline, 'Texture2D', ATLAS_TEXTURE_KEY).read()
    current_texture.set_image(baseline_texture.image, target_format=current_texture.m_TextureFormat, mipmap_count=1)
    find_object(current, 'Texture2D', ATLAS_TEXTURE_KEY).save_typetree(current_texture)
    material_key = (FONT_ASSET_KEY[0], baseline_tree['material']['m_PathID'])
    current_material_obj = find_object(current, 'Material', material_key)
    baseline_material_obj = find_object(baseline, 'Material', material_key)
    current_material = current_material_obj.read_typetree()
    baseline_material = baseline_material_obj.read_typetree()
    current_floats = current_material['m_SavedProperties']['m_Floats']
    baseline_texture_height = next((value for name, value in baseline_material['m_SavedProperties']['m_Floats'] if name == '_TextureHeight'))
    for index, (name, value) in enumerate(current_floats):
        if name == '_TextureHeight':
            current_floats[index] = (name, baseline_texture_height)
            break
    else:
        raise ValueError('TMP SDF material has no _TextureHeight property')
    current_material_obj.save_typetree(current_material)
    return next(iter(current.files.values())).save(packer='original')

def main() -> None:
    parser = argparse.ArgumentParser(description='Replace all translated Han mappings in the dialogue SDF atlas.')
    parser.add_argument('--package', type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument('--font-base', type=Path, default=DEFAULT_FONT_BASE)
    parser.add_argument('--ledger', type=Path, default=DEFAULT_LEDGER)
    parser.add_argument('--font', type=Path, default=DEFAULT_FONT)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--work', type=Path, default=DEFAULT_WORK)
    args = parser.parse_args()
    if any((not path.is_file() for path in (args.package, args.font_base, args.ledger, args.font))):
        raise FileNotFoundError('the current patch, original-font base patch, ledger, and WenKai font are required')
    if args.package.resolve() == args.output.resolve():
        raise ValueError('output must not overwrite the current patch')
    with zipfile.ZipFile(args.package) as source_archive:
        corrupt = source_archive.testzip()
        if corrupt:
            raise ValueError(f'current patch ZIP CRC failure: {corrupt}')
        source_members = source_archive.namelist()
        report_member = member_ending(source_members, '.json')
        readme_member = member_ending(source_members, '安装说明.txt')
        sums_member = member_ending(source_members, 'SHA256SUMS.txt')
        report = json.loads(source_archive.read(report_member))
        current_bundle = source_archive.read(DATA_MEMBER)
        scene_bundle = source_archive.read(SCENE_MEMBER)
        readme = source_archive.read(readme_member).decode('utf-8')
    if report.get('version') != '0.2.8':
        raise ValueError(f"expected current patch v0.2.8, found {report.get('version')!r}")
    if hashlib.sha256(current_bundle).hexdigest() != report['payloads']['Data/data.unity3d']['sha256']:
        raise ValueError('current data.unity3d does not match its validation report')
    template_nodes = find_font_template(scene_bundle)
    current_environment = UnityPy.load(current_bundle)
    current_font_obj = find_object(current_environment, 'MonoBehaviour', FONT_ASSET_KEY)
    current_font_tree = current_font_obj.read_typetree(nodes=template_nodes, check_read=False)
    current_character_rows = {row['m_Unicode']: row for row in current_font_tree['m_CharacterTable']}
    current_glyph_rows = {row['m_Index']: row for row in current_font_tree['m_GlyphTable']}
    with zipfile.ZipFile(args.font_base) as base_archive:
        corrupt = base_archive.testzip()
        if corrupt:
            raise ValueError(f'font baseline ZIP CRC failure: {corrupt}')
        baseline_bundle = read_bundle_member(base_archive, 'Data/data.unity3d')
    reset_bundle = restore_original_tmp_atlas(current_bundle, baseline_bundle, template_nodes)
    from build_kamigami_patch import patch_tmp_font_atlas, texture_fingerprints
    reset_environment = UnityPy.load(reset_bundle)
    reset_font = find_object(reset_environment, 'MonoBehaviour', FONT_ASSET_KEY)
    reset_tree = reset_font.read_typetree(nodes=template_nodes, check_read=False)
    target_chars, no_ink_chars = read_translated_visible_chars(args.ledger, args.font, int(round(reset_tree['m_FaceInfo']['m_PointSize'])))
    target_han_chars = {character for character in target_chars if 13312 <= ord(character) <= 40959 or 63744 <= ord(character) <= 64255}
    glyph_metrics_overrides = {}
    for character in target_chars:
        character_row = current_character_rows.get(ord(character))
        if character_row is None:
            raise ValueError(f'current patch has no glyph metrics for U+{ord(character):04X}')
        current_metrics = current_glyph_rows[character_row['m_GlyphIndex']]['m_Metrics']
        glyph_metrics_overrides[character] = {field: float(value / SOURCE_SIZE_MULTIPLIER) for field, value in current_metrics.items()}
    before_textures = texture_fingerprints(current_bundle)
    font_counts = Counter()
    patched_bundle, expected_font = patch_tmp_font_atlas(reset_bundle, args.font, target_chars, template_nodes, font_counts, FONT_ASSET_KEY, FONT_SIZE_MULTIPLIER, SDF_SUPERSAMPLE, glyph_metrics_overrides)
    if len(expected_font['characters']) != len(target_chars):
        raise AssertionError('not all translated Han characters received WenKai SDF glyphs')
    after_textures = texture_fingerprints(patched_bundle)
    changed_textures = {key for key, digest in before_textures.items() if after_textures.get(key) != digest}
    expected_texture_key = (expected_font['asset_file'], expected_font['texture_path_id'])
    if not changed_textures.issubset({expected_texture_key}):
        raise AssertionError(f'non-font textures changed during SDF replacement: {changed_textures!r}')
    check_environment = UnityPy.load(patched_bundle)
    check_font = find_object(check_environment, 'MonoBehaviour', FONT_ASSET_KEY)
    checked_tree = check_font.read_typetree(nodes=template_nodes, check_read=False)
    checked_characters = {row['m_Unicode']: row for row in checked_tree['m_CharacterTable']}
    glyph_table = {row['m_Index']: row for row in checked_tree['m_GlyphTable']}
    cells = []
    for character in sorted(target_chars):
        character_row = checked_characters.get(ord(character))
        if character_row is None or character_row['m_GlyphIndex'] != expected_font['characters'][character]:
            raise AssertionError(f'translated Han mapping did not switch to WenKai: U+{ord(character):04X}')
        glyph = glyph_table[character_row['m_GlyphIndex']]
        for field, expected_value in glyph_metrics_overrides[character].items():
            actual_value = glyph['m_Metrics'][field]
            if abs(actual_value - expected_value) > 0.001:
                raise AssertionError(f'font size scale mismatch for U+{ord(character):04X} {field}: {actual_value} != {expected_value}')
        rect = glyph['m_GlyphRect']
        padding = int(checked_tree['m_AtlasPadding'])
        cells.append((character, int(rect['m_X']) - padding, int(rect['m_Y']) - padding, int(rect['m_Width']) + padding * 2, int(rect['m_Height']) + padding * 2))
    atlas_texture = find_object(check_environment, 'Texture2D', expected_texture_key).read()
    alpha = atlas_texture.image.convert('RGBA').getchannel('A')
    validate_glyph_polarity(alpha, cells, args.font, font_counts['tmp_font_raster_point_size'], int(checked_tree['m_AtlasPadding']))
    payload_hash = hashlib.sha256(patched_bundle).hexdigest()
    report['version'] = PATCH_VERSION
    report['scope'] += '; 全部可见译文字形映射至霞鹜文楷 TMP SDF，未译原生日文字形保持'
    report['source']['tmp_font_original_atlas_base'] = args.font_base.name
    report['source']['tmp_font_original_atlas_base_sha256'] = hashlib.sha256(args.font_base.read_bytes()).hexdigest()
    report['source']['tmp_font_rebuild_base_package'] = args.package.name
    report['source']['tmp_font_metrics_normalized_from_multiplier'] = SOURCE_SIZE_MULTIPLIER
    report['counts'].update(font_counts)
    report['counts']['translated_visible_glyphs'] = len(target_chars)
    report['counts']['translated_han_glyphs'] = len(target_han_chars)
    report['counts']['translated_chars_without_ink'] = len(no_ink_chars)
    report['counts']['translated_font_size_multiplier'] = FONT_SIZE_MULTIPLIER
    report['counts']['sdf_supersample_factor'] = SDF_SUPERSAMPLE
    report['counts']['translated_glyph_metric_fields_scaled'] = len(glyph_metrics_overrides) * 5
    font_info = report['font']['dialogue_tmp_font']
    for obsolete_key in ('wenkai_han_glyphs_added', 'existing_han_glyphs_replaced', 'translated_han_characters_remapped', 'missing_han_glyphs', 'all_translated_han_use_wenkai'):
        font_info.pop(obsolete_key, None)
    font_info.update({'atlas_width': expected_font['width'], 'atlas_height': expected_font['height'], 'wenkai_translated_glyphs': len(expected_font['characters']), 'existing_translated_glyphs_replaced': font_counts['tmp_font_characters_replaced'], 'translated_chars_without_ink': len(no_ink_chars), 'translated_visible_glyphs_remapped': len(expected_font['characters']), 'missing_translated_glyphs': 0, 'sdf_polarity': 'glyph interior high alpha; exterior low alpha', 'all_visible_translation_chars_use_wenkai': True, 'font_size_multiplier': FONT_SIZE_MULTIPLIER, 'supersample_factor': SDF_SUPERSAMPLE, 'raster_point_size': font_counts['tmp_font_raster_point_size'], 'face_info_point_size': checked_tree['m_FaceInfo']['m_PointSize']})
    report['image_assets'].update({'texture_objects_changed': len(changed_textures), 'non_font_texture_objects_changed': 0, 'font_atlas_texture_objects_changed': int(expected_texture_key in changed_textures), 'artwork_texture_objects_changed': 0})
    report['payloads']['Data/data.unity3d'] = {'bytes': len(patched_bundle), 'sha256': payload_hash}
    report['runtime_tested'] = False
    report_bytes = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    readme_lines = readme.splitlines()
    if readme_lines:
        readme_lines[0] = f'《神々の悪戯 Unite Edition》简体中文剧情菜单测试补丁 v{PATCH_VERSION}'
    description_index = next((index for index, line in enumerate(readme_lines) if line.startswith('本版基于 ')), None)
    if description_index is None:
        raise ValueError('current patch README has no font description')
    readme_lines[description_index] = f'本版基于 v0.2.8 将正文文字恢复至原字号，并以 4 倍超采样重绘全部 {len(target_chars)} 个可见译文字形的 SDF，改善边缘平滑度；汉字、标点与拉丁字母统一使用霞鹜文楷，未译原生字形、剧情文本及点击页界保持不变。'
    readme_bytes = ('\n'.join(readme_lines) + '\n').encode('utf-8')
    sums = ''.join((f"{payload['sha256']}  atmosphere/contents/{TITLE_ID}/romfs/{path}\n" for path, payload in report['payloads'].items())).encode('utf-8')
    args.work.mkdir(parents=True, exist_ok=True)
    (args.work / 'patch_report.json').write_bytes(report_bytes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    replacements = {DATA_MEMBER: patched_bundle, report_member: report_bytes, readme_member: readme_bytes, sums_member: sums}
    with zipfile.ZipFile(args.package) as source_archive, zipfile.ZipFile(args.output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output_archive:
        for info in source_archive.infolist():
            payload = replacements.get(info.filename)
            if payload is None:
                payload = source_archive.read(info.filename)
            output_archive.writestr(info, payload, compress_type=info.compress_type, compresslevel=6)
    with zipfile.ZipFile(args.output) as output_archive:
        if output_archive.testzip():
            raise AssertionError('final patch ZIP CRC failure')
        final_report = json.loads(output_archive.read(report_member))
        for resource_path, payload_info in final_report['payloads'].items():
            member = f'atmosphere/contents/{TITLE_ID}/romfs/{resource_path}'
            if hashlib.sha256(output_archive.read(member)).hexdigest() != payload_info['sha256']:
                raise AssertionError(f'final patch payload SHA mismatch: {resource_path}')
    print(json.dumps({'output': str(args.output), 'bytes': args.output.stat().st_size, 'sha256': hashlib.sha256(args.output.read_bytes()).hexdigest(), 'translated_visible_glyphs': len(target_chars), 'translated_han_glyphs': len(target_han_chars), 'existing_glyphs_replaced': font_counts['tmp_font_characters_replaced'], 'target_chars_without_ink': len(no_ink_chars), 'size_multiplier': FONT_SIZE_MULTIPLIER, 'supersample_factor': SDF_SUPERSAMPLE, 'atlas': [expected_font['width'], expected_font['height']], 'changed_textures': len(changed_textures), 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
