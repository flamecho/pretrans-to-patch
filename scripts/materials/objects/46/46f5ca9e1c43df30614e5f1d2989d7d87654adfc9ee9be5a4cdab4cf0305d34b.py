from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any
WORK = Path(_ptp_config.value('input_f1caecdc1c'))
AUDIT = WORK / 'audit'
DATA = WORK / 'source-libHac-extract' / '0100E81024F40000' / 'romfs' / 'Data'
REPORT_DIR = Path(_ptp_config.value('input_599132d4a6'))
OUTPUT_DIR = Path(_ptp_config.value('input_630ae73ce6'))
BASELINE_ZIP = OUTPUT_DIR / '[NS-JP]Le Mirage Mystique_v1.0.7_简体中文补丁_霞鹜文楷_20261204.zip'
OUTPUT_ZIP = OUTPUT_DIR / '[NS-JP]Le Mirage Mystique_v1.0.8_简体中文补丁_霞鹜文楷_20261204.zip'
BUILD_DIR = WORK / '_build_font_binding_v108_20261204_r3'
READBACK_DIR = WORK / '_readback_font_binding_v108_20261204_r3'
PREVIEW_PATH = REPORT_DIR / '设置界面字体_原版与霞鹜新致宋Screen加粗0.5px_十字对比_20261204.png'
REPORT_PATH = REPORT_DIR / '字体绑定修复_v1.0.8_静态验收_20261204.json'
PROGRESS_PATH = REPORT_DIR / '进度.md'
TITLE_ID = '0100E81024F40000'
ROMFS_PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/Data/'
CHECKSUMS_MEMBER = 'SHA256SUMS.txt'
FONT_ASSET_NAME = 'FOT-TsukuBMinPr6-D SDF'
ORIGINAL_HELP_FONT = 'FOT-TelopMinProN-D SDF'
FONT_SCRIPT_ID = bytes.fromhex('9d78549f3bcd9676722727d2a69755b2')
OLD_HELP_FONT_PTR = {'m_FileID': 4, 'm_PathID': 76}
NEW_HELP_FONT_PTR = {'m_FileID': 5, 'm_PathID': 4461}
SAMPLE = '调ADV画面按键设定'
sys.path.insert(0, str(WORK / 'tools' / 'python-deps'))
import UnityPy
from PIL import Image, ImageDraw, ImageFilter, ImageFont

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def file_sha256(path: Path) -> str:
    return sha256(path.read_bytes())

def component_tree_nodes() -> Any:
    root = DATA / 'StreamingAssets'
    for path in root.rglob('*'):
        if not path.is_file() or path.name.endswith(('.manifest', '.resS')):
            continue
        try:
            env = UnityPy.load(str(path))
        except Exception:
            continue
        for obj in env.objects:
            if obj.type.name == 'MonoBehaviour' and obj.serialized_type.script_id == FONT_SCRIPT_ID and (obj.serialized_type.node is not None):
                return obj.serialized_type.node
    raise ValueError('Could not find the scene TMP component serialization tree')

def gameobject_names(env: Any) -> dict[int, str]:
    result: dict[int, str] = {}
    for obj in env.objects:
        if obj.type.name != 'GameObject':
            continue
        try:
            result[obj.path_id] = obj.read_typetree().get('m_Name', '')
        except Exception:
            continue
    return result

def hash_objects(env: Any) -> dict[int, str]:
    return {obj.path_id: sha256(obj.get_raw_data()) for obj in env.objects}

def patch_level(level_name: str, node: Any, out_root: Path) -> dict[str, Any]:
    source = DATA / level_name
    if not source.is_file():
        raise FileNotFoundError(source)
    env = UnityPy.load(str(source))
    externals = [getattr(item, 'path', None) for item in env.file.externals]
    if len(externals) < 5 or externals[3] != 'sharedassets7.assets' or externals[4] != 'resources.assets':
        raise ValueError(f'Unexpected {level_name} external asset order: {externals}')
    names = gameobject_names(env)
    object_hashes_before = hash_objects(env)
    candidates = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour' or obj.serialized_type.script_id != FONT_SCRIPT_ID:
            continue
        tree = obj.read_typetree(nodes=node)
        game_object = tree.get('m_GameObject', {}).get('m_PathID', 0)
        if names.get(game_object) == 'Setsume (TMP)' and tree.get('m_fontAsset') == OLD_HELP_FONT_PTR:
            candidates.append((obj, tree))
    if len(candidates) != 1:
        raise ValueError(f'Expected one original Setsume font binding in {level_name}, got {len(candidates)}')
    obj, before_tree = candidates[0]
    before = {'fontAsset': dict(before_tree['m_fontAsset']), 'fontSize': before_tree.get('m_fontSize'), 'fontWeight': before_tree.get('m_fontWeight'), 'fontStyle': before_tree.get('m_fontStyle'), 'autoSizing': before_tree.get('m_enableAutoSizing'), 'overflowMode': before_tree.get('m_overflowMode'), 'wordWrapping': before_tree.get('m_enableWordWrapping'), 'lineSpacing': before_tree.get('m_lineSpacing'), 'placeholderText': before_tree.get('m_text')}
    if abs(float(before['fontSize']) - 27.08) > 0.01 or before['fontWeight'] != 400 or before['fontStyle'] != 0:
        raise ValueError(f'Unexpected settings label typography in {level_name}: {before}')
    updated_tree = dict(before_tree)
    updated_tree['m_fontAsset'] = dict(NEW_HELP_FONT_PTR)
    obj.save_typetree(updated_tree, nodes=node)
    target_dir = out_root / level_name
    target_dir.mkdir(parents=True, exist_ok=False)
    env.save(pack='original', out_path=str(target_dir))
    emitted = [path for path in target_dir.iterdir() if path.is_file()]
    outputs = [path for path in emitted if path.name == level_name]
    if len(outputs) != 1 or len(emitted) != 1:
        raise ValueError(f'Unexpected files emitted for {level_name}: {[p.name for p in emitted]}')
    payload = outputs[0].read_bytes()
    reread = UnityPy.load(payload)
    readback = next((item for item in reread.objects if item.path_id == obj.path_id))
    readback_tree = readback.read_typetree(nodes=node)
    if readback_tree.get('m_fontAsset') != NEW_HELP_FONT_PTR:
        raise ValueError(f'{level_name} did not retain the new font reference')
    after = {'fontAsset': dict(readback_tree['m_fontAsset']), 'fontSize': readback_tree.get('m_fontSize'), 'fontWeight': readback_tree.get('m_fontWeight'), 'fontStyle': readback_tree.get('m_fontStyle'), 'autoSizing': readback_tree.get('m_enableAutoSizing'), 'overflowMode': readback_tree.get('m_overflowMode'), 'wordWrapping': readback_tree.get('m_enableWordWrapping'), 'lineSpacing': readback_tree.get('m_lineSpacing'), 'placeholderText': readback_tree.get('m_text')}
    for key in before:
        if key != 'fontAsset' and before[key] != after[key]:
            raise ValueError(f'{level_name} changed unrelated typography field {key}')
    object_hashes_after = hash_objects(reread)
    changed_objects = sorted((path_id for path_id, digest in object_hashes_before.items() if object_hashes_after.get(path_id) != digest))
    if set(object_hashes_before) != set(object_hashes_after) or changed_objects != [obj.path_id]:
        raise ValueError(f'{level_name} changed unexpected serialized objects: {changed_objects}')
    return {'source_sha256': file_sha256(source), 'output_sha256': sha256(payload), 'output_size': len(payload), 'target_component_path_id': obj.path_id, 'target_gameobject': 'Setsume (TMP)', 'only_target_object_changed': True, 'before': before, 'after': after, 'externals': externals, 'output_bytes': payload}

def get_font_context(env: Any, asset_path_id: int, node: Any) -> tuple[dict[str, Any], Image.Image, dict[str, Any]]:
    asset = next((obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and obj.path_id == asset_path_id))
    tree = asset.read_typetree(nodes=node)
    atlas_ref = tree['m_AtlasTextures'][0]['m_PathID']
    texture = next((obj for obj in env.objects if obj.path_id == atlas_ref))
    atlas = texture.read().image.getchannel('A')
    material = next((obj for obj in env.objects if obj.path_id == tree['m_Material']['m_PathID']))
    material_tree = material.read_typetree()
    return (tree, atlas, material_tree)

def glyph_crop(font_tree: dict[str, Any], atlas: Image.Image, ch: str) -> Image.Image | None:
    character = next((entry for entry in font_tree['m_CharacterTable'] if int(entry['m_Unicode']) == ord(ch)), None)
    if character is None:
        return None
    glyph_index = int(character['m_GlyphIndex'])
    glyph = next((entry for entry in font_tree['m_GlyphTable'] if int(entry['m_Index']) == glyph_index), None)
    if glyph is None:
        raise ValueError(f'Character {ch!r} maps to missing glyph index {glyph_index}')
    rect = glyph['m_GlyphRect']
    x, y, width, height = (int(rect[key]) for key in ('m_X', 'm_Y', 'm_Width', 'm_Height'))
    return atlas.crop((x, atlas.height - y - height, x + width, atlas.height - y))

def render_glyph(crop: Image.Image, material_tree: dict[str, Any], cell_size: int=68) -> Image.Image:
    coverage = crop.point(lambda value: max(0, min(255, round((value - 120) * 255 / 20))))
    scale = min(cell_size / max(coverage.width, 1), cell_size / max(coverage.height, 1))
    width = max(1, round(coverage.width * scale))
    height = max(1, round(coverage.height * scale))
    coverage = coverage.resize((width, height), Image.Resampling.LANCZOS)
    canvas = Image.new('L', (cell_size, cell_size), 0)
    x = (cell_size - width) // 2
    y = (cell_size - height) // 2
    canvas.paste(coverage, (x, y))
    material_values = dict(material_tree.get('m_SavedProperties', {}).get('m_Floats', []))
    layer = Image.new('RGBA', (cell_size, cell_size), (31, 40, 55, 0))
    if 'UNDERLAY_ON' in material_tree.get('m_ValidKeywords', []):
        dilate = max(0.0, float(material_values.get('_UnderlayDilate', 0.0)))
        kernel = max(1, round(dilate * 2) * 2 + 1)
        if kernel % 2 == 0:
            kernel += 1
        shadow = canvas.filter(ImageFilter.MaxFilter(kernel))
        shadow = shadow.point(lambda value: round(value * 0.26))
        underlay = Image.new('RGBA', (cell_size, cell_size), (70, 78, 91, 0))
        underlay.putalpha(shadow)
        dx = round(float(material_values.get('_UnderlayOffsetX', 0.0)))
        dy = round(abs(float(material_values.get('_UnderlayOffsetY', 0.0))))
        shifted = Image.new('RGBA', (cell_size, cell_size), (0, 0, 0, 0))
        shifted.alpha_composite(underlay, (dx, dy))
        layer.alpha_composite(shifted)
    foreground = Image.new('RGBA', (cell_size, cell_size), (25, 34, 49, 0))
    foreground.putalpha(canvas)
    layer.alpha_composite(foreground)
    return layer

def make_font_preview(original_asset_env: Any, selected_resources_env: Any, font_node: Any) -> dict[str, Any]:
    from PIL import ImageFont
    shared_font = UnityPy.load(str(DATA / 'StreamingAssets' / 'font' / 'font_jp'))
    if font_node is None:
        raise ValueError('Missing TMP font asset type tree')
    old_tree, old_atlas, old_material = get_font_context(original_asset_env, 76, font_node)
    new_tree, new_atlas, new_material = get_font_context(selected_resources_env, 4461, font_node)
    old_missing = [ch for ch in SAMPLE if glyph_crop(old_tree, old_atlas, ch) is None]
    new_missing = [ch for ch in SAMPLE if glyph_crop(new_tree, new_atlas, ch) is None]
    if len(SAMPLE) != 10 or new_missing:
        raise ValueError(f'Preview font coverage assertion failed: {new_missing}')
    caption_font_path = Path(_ptp_config.value('input_4a5bab5f44'))
    if not caption_font_path.is_file():
        caption_font_path = Path(_ptp_config.value('input_d633a3edcf'))
    title_font = ImageFont.truetype(str(caption_font_path), 27)
    sub_font = ImageFont.truetype(str(caption_font_path), 16)
    code_font = ImageFont.truetype(str(caption_font_path), 13)
    margin = 32
    cell_w = 96
    row_top = [144, 292]
    card_h = 132
    width = margin * 2 + cell_w * len(SAMPLE)
    height = 470
    image = Image.new('RGB', (width, height), (248, 247, 244))
    draw = ImageDraw.Draw(image)
    draw.text((margin, 20), '设置界面实际字体对照 · 10 个字', font=title_font, fill=(31, 41, 55))
    draw.text((margin, 57), '左：FOT-TelopMinProN-D SDF（原设置说明字库，178 字）；右：已选霞鹜新致宋 Screen +0.5 px（补丁实际 SDF 字库）', font=sub_font, fill=(55, 65, 81))
    draw.text((margin, 82), '原设置字库无法提供简体字“调、按、键、设”；空格中的红框表示原字库没有对应字形。', font=sub_font, fill=(153, 65, 35))
    row_titles = ['原设置字体', '霞鹜新致宋 Screen +0.5 px']
    row_context = [(old_tree, old_atlas, old_material), (new_tree, new_atlas, new_material)]
    for row_index, (font_tree, atlas, material_tree) in enumerate(row_context):
        y = row_top[row_index]
        draw.text((margin, y - 28), row_titles[row_index], font=sub_font, fill=(31, 41, 55))
        for i, ch in enumerate(SAMPLE):
            x = margin + i * cell_w
            draw.rounded_rectangle((x, y, x + cell_w - 6, y + card_h), radius=9, fill=(255, 255, 255), outline=(223, 225, 229), width=1)
            crop = glyph_crop(font_tree, atlas, ch)
            if crop is None:
                draw.rectangle((x + 21, y + 13, x + 68, y + 79), outline=(200, 72, 72), width=2)
                draw.line((x + 23, y + 15, x + 66, y + 77), fill=(200, 72, 72), width=2)
                draw.line((x + 66, y + 15, x + 23, y + 77), fill=(200, 72, 72), width=2)
                draw.text((x + 42, y + 94), '缺字', font=code_font, fill=(183, 61, 61), anchor='mm')
            else:
                rendered = render_glyph(crop, material_tree, cell_size=72)
                image.paste(rendered, (x + (cell_w - 6 - 72) // 2, y + 8), rendered)
                draw.text((x + (cell_w - 6) // 2, y + 98), ch, font=sub_font, fill=(71, 85, 105), anchor='mm')
            draw.text((x + (cell_w - 6) // 2, y + 119), f'U+{ord(ch):04X}', font=code_font, fill=(113, 124, 140), anchor='mm')
    image.save(PREVIEW_PATH)
    return {'path': str(PREVIEW_PATH), 'size': list(image.size), 'sample': SAMPLE, 'original_font': ORIGINAL_HELP_FONT, 'original_glyph_count': len(old_tree['m_CharacterTable']), 'original_missing_characters': old_missing, 'replacement_font': FONT_ASSET_NAME, 'replacement_glyph_count': len(new_tree['m_CharacterTable']), 'replacement_missing_characters': new_missing, 'render_source': 'Original settings SDF atlas in sharedassets7.assets and the actual selected SDF atlas in v1.0.7 resources.assets'}

def main() -> None:
    if OUTPUT_ZIP.exists():
        raise FileExistsError(f'Refusing to overwrite an existing release: {OUTPUT_ZIP}')
    if BUILD_DIR.exists() or READBACK_DIR.exists():
        raise FileExistsError('The v1.0.8 build/readback folders already exist; inspect them before rerunning')
    if not BASELINE_ZIP.is_file():
        raise FileNotFoundError(BASELINE_ZIP)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir()
    READBACK_DIR.mkdir()
    with zipfile.ZipFile(BASELINE_ZIP, 'r') as archive:
        bad_member = archive.testzip()
        if bad_member is not None:
            raise ValueError(f'The v1.0.7 baseline ZIP fails CRC at {bad_member}')
        baseline_members = {item.filename: archive.read(item.filename) for item in archive.infolist()}
        baseline_infos = {item.filename: item for item in archive.infolist()}
    if len(baseline_members) != len(baseline_infos):
        raise ValueError('The baseline ZIP contains duplicate member names')
    nodes = component_tree_nodes()
    level_results = {name: patch_level(name, nodes, BUILD_DIR) for name in ('level7', 'level8')}
    level_payloads = {name: result.pop('output_bytes') for name, result in level_results.items()}
    font_bundle_payload = baseline_members[ROMFS_PREFIX + 'StreamingAssets/font/font_jp']
    resources_payload = baseline_members[ROMFS_PREFIX + 'resources.assets']
    font_env = UnityPy.load(font_bundle_payload)
    resource_env = UnityPy.load(resources_payload)
    font_asset = next((obj for obj in resource_env.objects if obj.type.name == 'MonoBehaviour' and obj.path_id == 4461))
    font_bundle_obj = next((obj for obj in font_env.objects if obj.type.name == 'MonoBehaviour' and obj.peek_name() == FONT_ASSET_NAME))
    original_help_env = UnityPy.load(str(DATA / 'sharedassets7.assets'))
    original_help_asset = next((obj for obj in original_help_env.objects if obj.type.name == 'MonoBehaviour' and obj.path_id == 76))
    font_node = font_bundle_obj.serialized_type.node
    if font_node is None:
        raise ValueError('font_jp does not contain the selected TMP font tree')
    replacement_tree = font_asset.read_typetree(nodes=font_node)
    original_help_tree = original_help_asset.read_typetree(nodes=font_node)
    replacement_chars = {int(entry['m_Unicode']) for entry in replacement_tree.get('m_CharacterTable', [])}
    missing_ui_glyphs = sorted(set((ord(ch) for ch in SAMPLE)) - replacement_chars)
    if missing_ui_glyphs:
        raise ValueError(f'The selected replacement font is missing UI glyphs: {missing_ui_glyphs}')
    old_chars = {int(entry['m_Unicode']) for entry in original_help_tree.get('m_CharacterTable', [])}
    original_missing_ui_glyphs = [ch for ch in SAMPLE if ord(ch) not in old_chars]
    if len(replacement_tree.get('m_CharacterTable', [])) != 10572:
        raise ValueError('The selected replacement SDF glyph count differs from the accepted font build')
    if original_help_asset.peek_name() != ORIGINAL_HELP_FONT:
        raise ValueError(f'Unexpected original settings font: {original_help_asset.peek_name()}')
    selected_font_table = next((obj for obj in resource_env.objects if obj.type.name == 'TextAsset' and obj.peek_name() == 'FontInfoData'))
    table_value = selected_font_table.read_typetree()['m_Script']
    table_text = table_value.decode('utf-8-sig') if isinstance(table_value, (bytes, bytearray)) else str(table_value)
    if FONT_ASSET_NAME not in table_text:
        raise ValueError('FontInfoData does not map CN to the selected replacement SDF')
    preview = make_font_preview(original_help_env, resource_env, font_node)
    members = dict(baseline_members)
    for name, payload in level_payloads.items():
        member = ROMFS_PREFIX + name
        if member in members:
            raise ValueError(f'The v1.0.7 archive already contains {member}; review instead of replacing')
        members[member] = payload
    runtime_names = sorted((name for name in members if name.startswith(ROMFS_PREFIX) and (not name.endswith('/'))))
    checksum_text = ''.join((f'{sha256(members[name])}  {name}\n' for name in runtime_names))
    members[CHECKSUMS_MEMBER] = checksum_text.encode('utf-8')
    if CHECKSUMS_MEMBER not in baseline_members:
        raise ValueError('Baseline package has no runtime SHA-256 manifest')
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUTPUT_ZIP, 'w') as out_zip:
        for old_info in baseline_infos.values():
            out_zip.writestr(old_info, members[old_info.filename])
        for name in runtime_names:
            if name in baseline_infos:
                continue
            out_zip.writestr(name, members[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(OUTPUT_ZIP, 'r') as final_zip:
        duplicate_names = len(final_zip.namelist()) - len(set(final_zip.namelist()))
        if duplicate_names:
            raise ValueError(f'Release ZIP contains {duplicate_names} duplicate members')
        bad_member = final_zip.testzip()
        if bad_member is not None:
            raise ValueError(f'Release ZIP fails CRC at {bad_member}')
        final_members = {item.filename: final_zip.read(item.filename) for item in final_zip.infolist()}
        final_infos = {item.filename: item for item in final_zip.infolist()}
    if set(final_members) != set(baseline_members) | {ROMFS_PREFIX + 'level7', ROMFS_PREFIX + 'level8'}:
        raise ValueError('Release member set is not v1.0.7 plus exactly two scene overrides')
    for name, payload in baseline_members.items():
        if name == CHECKSUMS_MEMBER:
            continue
        if final_members[name] != payload:
            raise ValueError(f'An unrelated baseline package member changed: {name}')
    listed_hashes = {}
    for line in final_members[CHECKSUMS_MEMBER].decode('utf-8').splitlines():
        digest, name = line.split('  ', 1)
        listed_hashes[name] = digest
    if set(listed_hashes) != set(runtime_names):
        raise ValueError('SHA256SUMS does not exactly cover the runtime payload set')
    if any((listed_hashes[name] != sha256(final_members[name]) for name in runtime_names)):
        raise ValueError('SHA256SUMS hash mismatch')
    packaged_resources = UnityPy.load(final_members[ROMFS_PREFIX + 'resources.assets'])
    packaged_font = next((obj for obj in packaged_resources.objects if obj.type.name == 'MonoBehaviour' and obj.path_id == 4461))
    packaged_font_tree = packaged_font.read_typetree(nodes=font_node)
    if len(packaged_font_tree.get('m_CharacterTable', [])) != 10572:
        raise ValueError('Packaged resources.assets lost the selected custom font glyph table')
    package_readbacks = {}
    for name, payload in level_payloads.items():
        member = ROMFS_PREFIX + name
        scene = UnityPy.load(final_members[member])
        target_path_id = level_results[name]['target_component_path_id']
        component = next((obj for obj in scene.objects if obj.path_id == target_path_id))
        tree = component.read_typetree(nodes=nodes)
        if tree.get('m_fontAsset') != NEW_HELP_FONT_PTR:
            raise ValueError(f'Packaged {name} does not bind Setsume to the selected resource font')
        package_readbacks[name] = {'sha256': sha256(final_members[member]), 'target_component_path_id': target_path_id, 'font_asset_ref': dict(tree['m_fontAsset']), 'font_size': tree.get('m_fontSize'), 'font_weight': tree.get('m_fontWeight'), 'font_style': tree.get('m_fontStyle')}
    report = {'result': 'ok', 'version': 'v1.0.8', 'artifact': str(OUTPUT_ZIP), 'artifact_size_bytes': OUTPUT_ZIP.stat().st_size, 'artifact_sha256': file_sha256(OUTPUT_ZIP), 'baseline': {'artifact': str(BASELINE_ZIP), 'sha256': file_sha256(BASELINE_ZIP)}, 'cause': {'settings_component': 'Setsume (TMP)', 'levels': ['level7', 'level8'], 'previous_font': ORIGINAL_HELP_FONT, 'previous_font_glyph_count': len(original_help_tree.get('m_CharacterTable', [])), 'sample_missing_from_previous_font': original_missing_ui_glyphs, 'replacement_font_asset': FONT_ASSET_NAME, 'replacement_face': replacement_tree.get('m_FaceInfo', {}).get('m_FamilyName'), 'replacement_glyph_count': len(replacement_tree.get('m_CharacterTable', [])), 'replacement_sample_missing': [], 'explanation': 'The two settings explanation components referenced the 178-glyph telop SDF, which lacks Simplified Chinese UI characters. The approved custom SDF was already packaged for dialogue and the CN map; these components were not bound to it.'}, 'changed_scene_files': {name: {k: v for k, v in result.items() if k != 'output_bytes'} for name, result in level_results.items()}, 'preview': preview, 'package_validation': {'zip_crc': 'passed', 'duplicate_members': duplicate_names, 'member_set_preserved_plus_two_level_overrides': True, 'untouched_baseline_members_byte_identical': True, 'runtime_manifest_entries': len(runtime_names), 'runtime_members': runtime_names, 'all_runtime_hashes_match': True, 'packaged_component_readback': package_readbacks, 'runtime_tested': False}}
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
