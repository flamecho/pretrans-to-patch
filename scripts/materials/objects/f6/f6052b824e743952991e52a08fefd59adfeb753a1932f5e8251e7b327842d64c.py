from __future__ import annotations
import _ptp_source_config_50b437fb59 as _ptp_config
import json
from pathlib import Path
import sys
import numpy as np
import UnityPy
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_font_replacements import read_tree_node
STAGE_ROOT = ROOT / 'stage_v030_revision_2026-12-02'
BASE = STAGE_ROOT / 'baseline_payload' / 'romfs' / 'Data' / 'StreamingAssets' / 'aa' / 'Switch'
RASTERIZED = ROOT / 'stage_nameplate_font_rasterization_2026-12-03_v15' / 'romfs' / 'Data' / 'StreamingAssets' / 'aa' / 'Switch'
OUTPUT = ROOT / 'reports' / 'font_rasterization_2026-12-03_v15_review'
LABEL_FONT = Path(_ptp_config.value('input_673b3290de'))
PREVIEW_SCALE = 1.5
GLYPH_SCALE = 1.12
ADVANCE_SCALE = 0.98
FACE_GUID = bytes.fromhex('95a18f96f4201d2d26ded9ca2123d2ad')
SPECS = ({'asset': 'NotoSansSC-Regular SDF', 'bundle': 'a13c1752e06d4f61e43bca250c2e0fa7.bundle', 'display': '对白 42 pt', 'font_size': 42.0, 'spacing': 4.0, 'text': '嘿……好厉害。好多啊。〈想赚很多钱〉'}, {'asset': 'DFHSG9 SDF_advNameplate', 'bundle': 'd468f7d442dc18da0e6b5a7719f4a4da.bundle', 'display': '名札 32 pt', 'font_size': 32.0, 'spacing': 10.0, 'text': '幼年利亚姆\u3000卡诺亚·福蒂斯'})
BG = (21, 23, 29, 255)
PANEL = (30, 32, 39, 255)
WHITE = (240, 240, 243, 255)
MUTED = (173, 178, 189, 255)
ACCENT = (123, 190, 214, 255)

def read_font(path: Path, asset_name: str) -> dict:
    env = UnityPy.load(path.read_bytes())
    node = read_tree_node()
    matches = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour' or getattr(obj.serialized_type, 'script_id', None) != FACE_GUID:
            continue
        tree = obj.read_typetree(nodes=node)
        if tree.get('m_Name') == asset_name:
            matches.append((obj, tree))
    if len(matches) != 1:
        raise ValueError(f'Expected one {asset_name} in {path}, found {len(matches)}')
    obj, tree = matches[0]
    atlas_refs = tree['m_AtlasTextures']
    atlas_ref = atlas_refs[int(tree['m_AtlasTextureIndex'])]
    atlas_obj = next((item for item in env.objects if item.type.name == 'Texture2D' and item.path_id == int(atlas_ref['m_PathID'])), None)
    if atlas_obj is None:
        raise ValueError(f'Could not resolve active atlas for {asset_name} in {path}')
    atlas = atlas_obj.read().image.convert('RGBA').getchannel('A')
    chars = {int(item['m_Unicode']): int(item['m_GlyphIndex']) for item in tree['m_CharacterTable']}
    glyphs = {int(item['m_Index']): item for item in tree['m_GlyphTable']}
    material_ref = tree.get('m_Material', {})
    material_obj = next((item for item in env.objects if item.type.name == 'Material' and int(item.path_id) == int(material_ref.get('m_PathID', 0))), None)
    gradient = float(tree.get('m_AtlasPadding', 5)) + 1.0
    if material_obj is not None:
        material = material_obj.read_typetree()
        floats = {str(k): float(v) for k, v in material.get('m_SavedProperties', {}).get('m_Floats', [])}
        gradient = floats.get('_GradientScale', gradient)
    return {'asset': asset_name, 'path': str(path), 'atlas': atlas, 'chars': chars, 'glyphs': glyphs, 'face': tree['m_FaceInfo'], 'gradient_scale': gradient, 'atlas_size': list(atlas.size)}

def glyph_crop(data: dict, char: str) -> tuple[Image.Image, dict]:
    index = data['chars'].get(ord(char))
    glyph = data['glyphs'].get(index)
    if glyph is None:
        raise ValueError(f'Missing preview glyph U+{ord(char):04X} {char!r}')
    rect = glyph['m_GlyphRect']
    w, h = (int(rect['m_Width']), int(rect['m_Height']))
    x = int(rect['m_X'])
    y = data['atlas'].height - int(rect['m_Y']) - h
    return (data['atlas'].crop((x, y, x + w, y + h)), glyph['m_Metrics'])

def render_sdf_text(data: dict, text: str, font_size: float, spacing: float) -> tuple[Image.Image, dict]:
    face = data['face']
    scale = font_size / float(face['m_PointSize']) * float(face['m_Scale']) * PREVIEW_SCALE
    baseline = 78
    pen_x = 4.0
    placements = []
    right = pen_x
    for char in text:
        sdf, metrics = glyph_crop(data, char)
        width = float(metrics['m_Width']) * GLYPH_SCALE * scale
        height = float(metrics['m_Height']) * GLYPH_SCALE * scale
        left = pen_x + float(metrics['m_HorizontalBearingX']) * GLYPH_SCALE * scale
        top = baseline - float(metrics['m_HorizontalBearingY']) * GLYPH_SCALE * scale
        placements.append((sdf, left, top, width, height, char))
        right = max(right, left + width)
        pen_x += (float(metrics['m_HorizontalAdvance']) * ADVANCE_SCALE + spacing) * scale
    canvas = Image.new('RGBA', (max(2, int(np.ceil(right + 8))), 112), (0, 0, 0, 0))
    ink_coverage = 0.0
    for sdf, left, top, width, height, _char in placements:
        size = (max(1, round(width)), max(1, round(height)))
        resized = sdf.resize(size, Image.Resampling.BILINEAR)
        field = np.asarray(resized, dtype=np.float32)
        signed_pixels = (field - 128.0) * data['gradient_scale'] / 127.0 * scale
        alpha = np.clip(signed_pixels + 0.5, 0.0, 1.0)
        alpha8 = np.rint(alpha * 255.0).astype(np.uint8)
        ink_coverage += float(alpha.sum())
        rgba = Image.new('RGBA', size, WHITE)
        rgba.putalpha(Image.fromarray(alpha8, mode='L'))
        canvas.alpha_composite(rgba, (round(left), round(top)))
    return (canvas, {'preview_scale': PREVIEW_SCALE, 'glyph_metric_scale': GLYPH_SCALE, 'horizontal_advance_scale': ADVANCE_SCALE, 'face_scale': float(face['m_Scale']), 'gradient_scale': data['gradient_scale'], 'ink_coverage_px': round(ink_coverage, 2), 'canvas_width_px': canvas.width, 'text': text})

def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    if not LABEL_FONT.is_file():
        raise FileNotFoundError(LABEL_FONT)
    OUTPUT.mkdir(parents=True)
    title_font = ImageFont.truetype(str(LABEL_FONT), 31)
    label_font = ImageFont.truetype(str(LABEL_FONT), 23)
    small_font = ImageFont.truetype(str(LABEL_FONT), 18)
    width, height = (1840, 640)
    page = Image.new('RGBA', (width, height), BG)
    draw = ImageDraw.Draw(page)
    draw.text((44, 25), '文楷字库重新栅格化对照', font=title_font, fill=WHITE)
    draw.text((46, 69), '两行均读取实际 TMP SDF 图集；右侧按输出像素做灰阶边缘平滑，保留字形放大 112%、水平步进 98%。', font=small_font, fill=MUTED)
    audit = {'runtime_tested': False, 'method': 'Read actual v0.3.0 SDF atlases and the new eight-times-supersampled candidate. Bilinearly sample SDF values and approximate TMP edge coverage with a half-output-pixel linear ramp rather than binarizing at 128.', 'glyph_metric_scale': GLYPH_SCALE, 'horizontal_advance_scale': ADVANCE_SCALE, 'styles': []}
    y = 120
    for spec in SPECS:
        candidate_root = RASTERIZED if spec['asset'] == 'DFHSG9 SDF_advNameplate' else BASE
        candidate_label = '8×重栅格化 · 名札 Regular 无外扩' if spec['asset'] == 'DFHSG9 SDF_advNameplate' else '本轮对白字库保持原样'
        row = Image.new('RGBA', (width - 88, 230), PANEL)
        rd = ImageDraw.Draw(row)
        rd.text((18, 12), f"{spec['asset']} · {spec['display']}", font=label_font, fill=ACCENT)
        rd.text((19, 42), f"样例：{spec['text']}", font=small_font, fill=MUTED)
        style = {'asset': spec['asset'], 'bundle': spec['bundle'], 'text': spec['text'], 'variants': []}
        for index, (label, root) in enumerate((('v0.3.0 当前字库', BASE), (candidate_label, candidate_root))):
            path = root / spec['bundle']
            if not path.is_file():
                raise FileNotFoundError(path)
            data = read_font(path, spec['asset'])
            image, metrics = render_sdf_text(data, spec['text'], spec['font_size'], spec['spacing'])
            row_y = 77 + index * 72
            rd.text((19, row_y + 15), label, font=small_font, fill=WHITE)
            x = 430
            max_w = row.width - x - 20
            if image.width > max_w:
                factor = max_w / image.width
                image = image.resize((max_w, max(1, round(image.height * factor))), Image.Resampling.LANCZOS)
                metrics['fit_scale'] = factor
            row.alpha_composite(image, (x, row_y - 5))
            style['variants'].append({'label': label, **metrics})
        page.alpha_composite(row, (44, y))
        audit['styles'].append(style)
        y += 248
    draw = ImageDraw.Draw(page)
    draw.text((46, height - 39), '平滑预览用于检查栅格化与名札字重；最终行距、裁切及颜色仍需游戏内验收。', font=small_font, fill=MUTED)
    output_image = OUTPUT / '文楷字库重栅格化对照.png'
    output_json = OUTPUT / '文楷字库重栅格化对照.json'
    page.convert('RGB').save(output_image, format='PNG', optimize=True)
    output_json.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'image': str(output_image), 'audit': str(output_json), 'size': [width, height]}))
if __name__ == '__main__':
    main()
