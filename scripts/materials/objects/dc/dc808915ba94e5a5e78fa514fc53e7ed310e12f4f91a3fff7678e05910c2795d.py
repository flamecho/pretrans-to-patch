from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
from pathlib import Path
import zipfile
import UnityPy
from PIL import Image, ImageFont
import numpy as np
from repair_kamigami_tmp_font import DATA_MEMBER, SCENE_MEMBER, member_ending, read_target_han
ROOT = Path(__file__).resolve().parents[1]
TITLE_ID = '01006530151F0000'
PATCH_VERSION = '0.2.4'
DEFAULT_PACKAGE = Path(_ptp_config.value('input_cc036ad96e'))
DEFAULT_OUTPUT = Path(_ptp_config.value('input_5eb3672578'))
DEFAULT_LEDGER = ROOT / _ptp_config.value('input_7e6112898a') / 'translation_ledger.jsonl'
DEFAULT_FONT = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
DEFAULT_WORK = ROOT / _ptp_config.value('input_a0f5f55526')

def font_template_nodes(bundle: bytes):
    environment = UnityPy.load(bundle)
    for obj in environment.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' in tree and tree.get('m_Name', '').endswith(' SDF'):
            return obj.serialized_type.nodes
    raise ValueError('base package scene bundle has no TMP SDF type tree')

def validate_glyph_polarity(alpha: Image.Image, cells, font_path: Path, point_size: int, padding: int) -> None:
    face = ImageFont.truetype(str(font_path), point_size)
    for character, x, y, width, height in cells:
        mask, _ = face.getmask2(character, mode='L', anchor='ls')
        mask_image = Image.frombytes('L', mask.size, bytes(mask))
        mask_array = np.asarray(mask_image, dtype=np.uint8) >= 128
        if not mask_array.any():
            raise AssertionError(f'translated TMP glyph has no bitmap: U+{ord(character):04X}')
        cell_top = alpha.height - y - height
        cell_alpha = np.asarray(alpha.crop((x, cell_top, x + width, cell_top + height)), dtype=np.uint8)
        glyph_alpha = cell_alpha[padding:padding + mask_array.shape[0], padding:padding + mask_array.shape[1]]
        if glyph_alpha.shape != mask_array.shape:
            raise AssertionError(f'TMP SDF glyph bounds do not match U+{ord(character):04X}')
        foreground = glyph_alpha[mask_array]
        background = glyph_alpha[~mask_array]
        if not len(background) or foreground.mean() <= background.mean():
            raise AssertionError(f'TMP SDF polarity is inverted for U+{ord(character):04X}')

def main() -> None:
    parser = argparse.ArgumentParser(description='Correct the inverted TMP SDF atlas polarity without rebuilding game assets.')
    parser.add_argument('--package', type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--ledger', type=Path, default=DEFAULT_LEDGER)
    parser.add_argument('--font', type=Path, default=DEFAULT_FONT)
    parser.add_argument('--work', type=Path, default=DEFAULT_WORK)
    args = parser.parse_args()
    if not args.package.is_file() or not args.ledger.is_file() or (not args.font.is_file()):
        raise FileNotFoundError('the source patch, translation ledger, and WenKai font are required')
    if args.package.resolve() == args.output.resolve():
        raise ValueError('output must not overwrite the source patch')
    with zipfile.ZipFile(args.package) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise ValueError(f'source patch ZIP CRC failure: {corrupt}')
        members = archive.namelist()
        report_member = member_ending(members, '.json')
        readme_member = member_ending(members, '安装说明.txt')
        sums_member = member_ending(members, 'SHA256SUMS.txt')
        report = json.loads(archive.read(report_member))
        data_payload = archive.read(DATA_MEMBER)
        scene_payload = archive.read(SCENE_MEMBER)
        readme = archive.read(readme_member).decode('utf-8')
    if report.get('version') != '0.2.3':
        raise ValueError(f"expected source patch v0.2.3, found {report.get('version')!r}")
    source_data_hash = hashlib.sha256(data_payload).hexdigest()
    if report['payloads']['Data/data.unity3d']['sha256'] != source_data_hash:
        raise ValueError('source data.unity3d does not match the patch validation report')
    nodes = font_template_nodes(scene_payload)
    font_info = report['font']['dialogue_tmp_font']
    ledger_target_chars = read_target_han(args.ledger)
    expected_count = int(font_info['wenkai_han_glyphs_added'])
    environment = UnityPy.load(data_payload)
    font_object = next((obj for obj in environment.objects if obj.type.name == 'MonoBehaviour' and obj.assets_file.name == font_info['font_asset'] and (obj.path_id == font_info['font_path_id'])))
    font_tree = font_object.read_typetree(nodes=nodes, check_read=False)
    character_rows = {row['m_Unicode']: row for row in font_tree['m_CharacterTable']}
    glyph_rows = {row['m_Index']: row for row in font_tree['m_GlyphTable']}
    added_glyphs = font_tree['m_GlyphTable'][-expected_count:]
    if len(added_glyphs) != expected_count:
        raise ValueError('TMP SDF glyph table does not contain the expected added glyphs')
    added_indices = {row['m_Index'] for row in added_glyphs}
    added_characters = {codepoint for codepoint, row in character_rows.items() if row['m_GlyphIndex'] in added_indices}
    if not added_characters <= {ord(character) for character in ledger_target_chars}:
        raise ValueError('appended TMP SDF glyphs are not present in the translation ledger')
    if len(added_characters) != expected_count:
        raise ValueError('TMP SDF font does not contain the expected number of appended glyphs')
    target_chars = sorted((chr(codepoint) for codepoint in added_characters))
    used_rects = font_tree['m_UsedGlyphRects'][-expected_count:]
    if len(used_rects) != expected_count:
        raise ValueError('TMP SDF used-rectangle table does not contain the expected new glyphs')
    texture_object = next((obj for obj in environment.objects if obj.type.name == 'Texture2D' and obj.assets_file.name == font_info['font_asset'] and (obj.path_id == font_info['atlas_texture_path_id'])))
    texture = texture_object.read()
    alpha = texture.image.convert('RGBA').getchannel('A')
    if alpha.size != (font_tree['m_AtlasWidth'], font_tree['m_AtlasHeight']):
        raise ValueError('TMP SDF atlas dimensions do not match the font asset')
    characters_by_glyph = {row['m_GlyphIndex']: chr(codepoint) for codepoint, row in character_rows.items() if row['m_GlyphIndex'] in added_indices}
    cell_records = []
    for character, rect in zip(target_chars, used_rects):
        x, y = (int(rect['m_X']), int(rect['m_Y']))
        width, height = (int(rect['m_Width']), int(rect['m_Height']))
        if not (width > 0 and height > 0 and (x + width <= alpha.width) and (y + height <= alpha.height)):
            raise ValueError(f'invalid TMP SDF cell for U+{ord(character):04X}')
        image_y = alpha.height - y - height
        cell = alpha.crop((x, image_y, x + width, image_y + height))
        alpha.paste(Image.eval(cell, lambda value: 255 - value), (x, image_y))
        glyph_index = character_rows[ord(character)]['m_GlyphIndex']
        if glyph_index not in characters_by_glyph or characters_by_glyph[glyph_index] != character:
            raise ValueError(f'TMP SDF glyph order mismatch for U+{ord(character):04X}')
        glyph = glyph_rows[glyph_index]
        cell_records.append((character, x, y, width, height))
    validate_glyph_polarity(alpha, cell_records, args.font, int(round(font_tree['m_FaceInfo']['m_PointSize'])), int(font_tree['m_AtlasPadding']))
    rgba = Image.merge('RGBA', (Image.new('L', alpha.size, 0), Image.new('L', alpha.size, 0), Image.new('L', alpha.size, 0), alpha))
    texture.set_image(rgba, target_format=texture.m_TextureFormat, mipmap_count=1)
    texture_object.save_typetree(texture)
    patched_bundle = next(iter(environment.files.values())).save(packer='original')
    check_environment = UnityPy.load(patched_bundle)
    check_font_obj = next((obj for obj in check_environment.objects if obj.type.name == 'MonoBehaviour' and obj.assets_file.name == font_info['font_asset'] and (obj.path_id == font_info['font_path_id'])))
    checked_font = check_font_obj.read_typetree(nodes=nodes, check_read=False)
    if checked_font['m_AtlasWidth'] != 8192 or checked_font['m_AtlasHeight'] != 8192:
        raise AssertionError('corrected TMP SDF dimensions changed')
    check_texture_obj = next((obj for obj in check_environment.objects if obj.type.name == 'Texture2D' and obj.assets_file.name == font_info['font_asset'] and (obj.path_id == font_info['atlas_texture_path_id'])))
    checked_alpha = check_texture_obj.read().image.convert('RGBA').getchannel('A')
    validate_glyph_polarity(checked_alpha, cell_records, args.font, int(round(checked_font['m_FaceInfo']['m_PointSize'])), int(checked_font['m_AtlasPadding']))
    patched_hash = hashlib.sha256(patched_bundle).hexdigest()
    report['version'] = PATCH_VERSION
    report['scope'] += '; 修正新增 TMP SDF 汉字字形内外采样极性，保留其他游戏载荷'
    report['source']['sdf_polarity_base_package'] = args.package.name
    report['source']['sdf_polarity_base_sha256'] = hashlib.sha256(args.package.read_bytes()).hexdigest()
    report['counts']['tmp_font_sdf_polarity_corrected_glyphs'] = expected_count
    font_info['sdf_polarity'] = 'glyph interior high alpha; exterior low alpha'
    report['payloads']['Data/data.unity3d'] = {'bytes': len(patched_bundle), 'sha256': patched_hash}
    report['runtime_tested'] = False
    report_bytes = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    readme = readme.replace('文本补丁 v0.2.3', f'文本补丁 v{PATCH_VERSION}')
    readme_lines = readme.splitlines()
    if readme_lines:
        readme_lines[0] = f'《神々の悪戯 Unite Edition》简体中文剧情菜单测试补丁 v{PATCH_VERSION}'
    description_index = next((index for index, line in enumerate(readme_lines) if line.startswith('本版基于 ')), None)
    if description_index is None:
        raise ValueError('source package README is missing its font-fix description')
    readme_lines[description_index] = f'本版基于 v0.2.3 修正新增 {expected_count} 个对白 TMP SDF 汉字字形的内外采样方向，避免出现白色方块和透明字；剧情译文、姓名宏、菜单与页面边界保持不变。'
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
            raise AssertionError('corrected package ZIP CRC check failed')
        final_report = json.loads(output_archive.read(report_member))
        if final_report['version'] != PATCH_VERSION or final_report['payloads']['Data/data.unity3d']['sha256'] != patched_hash:
            raise AssertionError('corrected package report does not match its payload')
        for resource_path, payload_info in final_report['payloads'].items():
            member = f'atmosphere/contents/{TITLE_ID}/romfs/{resource_path}'
            if hashlib.sha256(output_archive.read(member)).hexdigest() != payload_info['sha256']:
                raise AssertionError(f'final ZIP payload hash mismatch: {resource_path}')
    print(json.dumps({'output': str(args.output), 'bytes': args.output.stat().st_size, 'sha256': hashlib.sha256(args.output.read_bytes()).hexdigest(), 'glyphs_polarity_corrected': expected_count, 'atlas': [font_tree['m_AtlasWidth'], font_tree['m_AtlasHeight']], 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
