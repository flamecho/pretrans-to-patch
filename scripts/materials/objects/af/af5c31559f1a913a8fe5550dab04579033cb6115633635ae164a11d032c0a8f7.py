"""Make approval-only native font samples; never produce a game patch."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
import copy
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import numpy as np
import UnityPy
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont, ImageFilter
WORK = Path(__file__).resolve().parents[1]
ROOT = WORK.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(WORK / 'scripts'))
from build_kamigami_patch import _sdf_glyph_bitmap
from inspect_baseline import progress
SOURCE_FONT = next((ROOT / 'resources/fonts/Kamigami_NS_candidates_20261205/LxgwMarkerGothic/release').glob('*/fonts/ttf/*.ttf'))
SAMPLE = '春夏秋冬花月星空物語'
SYMBOLS = '，。？！……——「」'
SUPPLEMENT = '约定的学园，结衣的故事。'
PREVIEW = WORK / 'preview'
LABEL = ROOT / 'resources/fonts/source-han-sans/SourceHanSansSC-Regular.otf'

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def obj_find(env, file, path_id):
    rows = [obj for obj in env.objects if obj.assets_file.name == file and obj.path_id == path_id]
    if len(rows) != 1:
        raise ValueError((file, path_id, len(rows)))
    return rows[0]

def write_bundle(env, path):
    if path.exists():
        raise FileExistsError(path)
    path.write_bytes(next(iter(env.files.values())).save(packer='lz4'))
    return UnityPy.load(str(path))

def render_sdf(tree, alpha, text, point_size=48, bold=False):
    chars = {row['m_Unicode']: row for row in tree['m_CharacterTable']}
    glyphs = {row['m_Index']: row for row in tree['m_GlyphTable']}
    scale = point_size / tree['m_FaceInfo']['m_PointSize']
    pad = tree['m_AtlasPadding']
    target = Image.new('RGBA', (int(len(text) * point_size + 40), int(point_size * 1.7)), (0, 0, 0, 0))
    pen = 15.0
    baseline = round(point_size * 1.2)
    for ch in text:
        row = chars[ord(ch)]
        glyph = glyphs[row['m_GlyphIndex']]
        metrics = glyph['m_Metrics']
        rect = glyph['m_GlyphRect']
        x, y, width, height = (rect[key] for key in ('m_X', 'm_Y', 'm_Width', 'm_Height'))
        cell = alpha.crop((x - pad, alpha.height - y - height - pad, x + width + pad, alpha.height - y + pad))
        target_size = (max(1, round((metrics['m_Width'] + 2 * pad) * scale)), max(1, round((metrics['m_Height'] + 2 * pad) * scale)))
        cell = cell.resize(target_size, Image.Resampling.BILINEAR)
        signal = np.asarray(cell, dtype=np.float32)
        contour = 128.0 - (4.0 if bold else 0.0)
        coverage = np.clip((signal - contour) * (scale * pad / 127.0) + 0.5, 0, 1)
        mask = Image.fromarray(np.rint(coverage * 255).astype(np.uint8))
        ink = Image.new('RGBA', mask.size, (27, 24, 22, 0))
        ink.putalpha(mask)
        px = round(pen + (metrics['m_HorizontalBearingX'] - pad) * scale)
        py = round(baseline - (metrics['m_HorizontalBearingY'] + pad) * scale)
        target.alpha_composite(ink, (px, py))
        pen += metrics['m_HorizontalAdvance'] * scale
    return target

def dynamic_row(payload, size, text, outline=0, bold=0):
    font = ImageFont.truetype(io.BytesIO(payload), size)
    scale = 4
    hi = Image.new('RGBA', (round((font.getlength(text) + 40) * scale), round(size * 1.7 * scale)), (0, 0, 0, 0))
    face = ImageFont.truetype(io.BytesIO(payload), size * scale)
    draw = ImageDraw.Draw(hi)
    draw.text((15 * scale, size * 1.2 * scale), text, font=face, anchor='ls', fill=(27, 24, 22, 255), stroke_width=round((outline + bold) * scale), stroke_fill=(65, 61, 57, 255))
    return hi.resize((hi.width // scale, hi.height // scale), Image.Resampling.LANCZOS)

def main():
    progress(_ptp_config.value('text_data_3cd4898acc'))
    original_dynamic = next((PREVIEW / 'fonts').glob('original_Data_data.unity3d_*.ttf')).read_bytes()
    candidate_dynamic = SOURCE_FONT.read_bytes()
    ui_path = WORK / 'original/Data/StreamingAssets/ui/uiobj00'
    ui = UnityPy.load(str(ui_path))
    font_obj = next((obj for obj in ui.objects if obj.type.name == 'Font'))
    tree = font_obj.read_typetree()
    font_key = (font_obj.assets_file.name, font_obj.path_id)
    tree['m_FontData'] = candidate_dynamic
    tree['m_FontNames'] = ['LXGW Marker Gothic', 'LXGWMarkerGothic-Regular']
    font_obj.save_typetree(tree)
    read_ui = write_bundle(ui, PREVIEW / 'approval_dynamic_sample.bundle')
    reopened = bytes(obj_find(read_ui, *font_key).read_typetree()['m_FontData'])
    assert reopened == candidate_dynamic
    scene = UnityPy.load(str(WORK / 'original/Data/StreamingAssets/scene/scene'))
    tmp_obj = next((obj for obj in scene.objects if obj.type.name == 'MonoBehaviour' and 'm_CharacterTable' in obj.read_typetree()))
    original_tree = tmp_obj.read_typetree()
    font_tree = copy.deepcopy(original_tree)
    key = (tmp_obj.assets_file.name, tmp_obj.path_id)
    tex_obj = obj_find(scene, tmp_obj.assets_file.name, font_tree['m_AtlasTextures'][0]['m_PathID'])
    texture = tex_obj.read()
    original_alpha = texture.image.convert('RGBA').getchannel('A')
    alpha = Image.new('L', original_alpha.size, 0)
    chars = sorted(set(SAMPLE + SYMBOLS + SUPPLEMENT))
    face = ImageFont.truetype(io.BytesIO(reopened), 48)
    super_face = ImageFont.truetype(io.BytesIO(reopened), 48 * 4)
    glyphs, characters, used = ([], [], [])
    padding = font_tree['m_AtlasPadding']
    pen_x, pen_y, row_height = (16, 16, 0)
    for index, ch in enumerate(chars, 1):
        sdf, size, bearing, advance = _sdf_glyph_bitmap(face, super_face, ch, padding, 4)
        if pen_x + sdf.width >= alpha.width:
            pen_x = 16
            pen_y += row_height + 2
            row_height = 0
        alpha.paste(sdf, (pen_x, alpha.height - pen_y - sdf.height))
        glyphs.append({'m_Index': index, 'm_Metrics': {'m_Width': float(size[0]), 'm_Height': float(size[1]), 'm_HorizontalBearingX': float(bearing[0]), 'm_HorizontalBearingY': float(-bearing[1]), 'm_HorizontalAdvance': float(advance)}, 'm_GlyphRect': {'m_X': pen_x + padding, 'm_Y': pen_y + padding, 'm_Width': size[0], 'm_Height': size[1]}, 'm_Scale': 1.0, 'm_AtlasIndex': 0})
        characters.append({'m_ElementType': 1, 'm_Unicode': ord(ch), 'm_GlyphIndex': index, 'm_Scale': 1.0})
        used.append({'m_X': pen_x, 'm_Y': pen_y, 'm_Width': sdf.width, 'm_Height': sdf.height})
        pen_x += sdf.width + 2
        row_height = max(row_height, sdf.height)
    font_tree['m_CharacterTable'] = characters
    font_tree['m_GlyphTable'] = glyphs
    font_tree['m_UsedGlyphRects'] = used
    font_tree['m_FreeGlyphRects'] = []
    tmp_obj.save_typetree(font_tree)
    rgba = Image.new('RGBA', alpha.size, (0, 0, 0, 0))
    rgba.putalpha(alpha)
    texture.set_image(rgba, target_format=texture.m_TextureFormat, mipmap_count=1)
    texture.save()
    candidate_path = PREVIEW / 'approval_sdf_sample.bundle'
    saved = write_bundle(scene, candidate_path)
    saved_font = obj_find(saved, *key).read_typetree()
    saved_alpha = obj_find(saved, tex_obj.assets_file.name, tex_obj.path_id).read().image.convert('RGBA').getchannel('A')
    assert saved_alpha.tobytes() == alpha.tobytes()
    assert saved_font == font_tree
    required = set(SUPPLEMENT + SAMPLE + SYMBOLS)
    db_path = next((WORK / 'database').glob('*.sqlite'))
    with sqlite3.connect(db_path.as_uri() + '?mode=ro', uri=True) as db:
        records = db.execute('select machineTrans from artificialtrans').fetchall()
        for translations, in records:
            values = json.loads(translations or '{}')
            for value in values.values():
                if isinstance(value, str):
                    required.update(value)
    required = {ch for ch in required if ord(ch) >= 32 and (not ch.isspace())}
    with TTFont(io.BytesIO(reopened)) as source:
        cmap = source.getBestCmap()
        missing = sorted((ch for ch in required if ord(ch) not in cmap or cmap[ord(ch)] == '.notdef'))
    evidence = {'sample': SAMPLE, 'sample_count': len(SAMPLE), 'candidate': '霞鹜漫黑 v1.013 Regular (original-metrics TTF)', 'original': 'FOT-Skip Std M', 'source_font_path': str(SOURCE_FONT), 'approved': False, 'runtime_tested': False, 'candidate_font_sha256': sha(reopened), 'sdf_sample_bundle_sha256': sha(candidate_path.read_bytes()), 'sdf_nominal_point_size': 48, 'component_size_changed': False, 'required_db_characters': len(required), 'translation_rows': len(records), 'missing_db_characters': missing, 'coverage_limit': 'Database-only preflight plus preview punctuation; final visible text and name-input audit pending.', 'preview_limit': 'Native decoded SDF; CPU contour/UGUI treatment simulation, not a game screenshot. Sample bundle is incomplete and must never be installed.'}
    (WORK / 'reports/font_preview_evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    label_font = ImageFont.truetype(str(LABEL), 22)
    small = ImageFont.truetype(str(LABEL), 18)
    canvas = Image.new('RGB', (1460, 1130), '#f6f3ed')
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 18), '神々の悪戯 Unite Edition｜实际字库十字对比（静态预览）', font=label_font, fill='#25211f')
    draw.text((28, 52), '上：原版 FOT-Skip Std M\u3000下：候选 霞鹜漫黑 Regular v1.013', font=small, fill='#5b5550')
    draw.text((28, 79), '相同十字：春夏秋冬花月星空物語\u3000｜保留原字号、基线和原生样式设置', font=small, fill='#5b5550')

    def paste_pair(y, title, a, b):
        draw.text((28, y), title, font=label_font, fill='#25211f')
        top = y + 34
        below = top + max(70, a.height + 12)
        draw.text((28, top + 18), '原版', font=small, fill='#5b5550')
        canvas.paste(a, (105, top), a)
        draw.text((28, below + 18), '候选', font=small, fill='#5b5550')
        canvas.paste(b, (105, below), b)
    original_sdf = render_sdf(original_tree, original_alpha, SAMPLE)
    candidate_sdf = render_sdf(saved_font, saved_alpha, SAMPLE)
    paste_pair(120, '① TMP 图集：字库基准 48px，均从实际资源的字形与度量解码', original_sdf, candidate_sdf)
    paste_pair(345, '② 上组字形放大 2 倍：查看笔画与边缘', original_sdf.resize((original_sdf.width * 2, original_sdf.height * 2), Image.Resampling.NEAREST), candidate_sdf.resize((candidate_sdf.width * 2, candidate_sdf.height * 2), Image.Resampling.NEAREST))
    paste_pair(740, '③ 动态字体 32px：原版提取字体／写入资源后重读的候选字体', dynamic_row(original_dynamic, 32, SAMPLE), dynamic_row(reopened, 32, SAMPLE))
    draw.text((28, 958), '标点与简体：', font=small, fill='#5b5550')
    sym = render_sdf(saved_font, saved_alpha, SUPPLEMENT + '……——？！', 32)
    canvas.paste(sym, (150, 938), sym)
    draw.text((28, 1060), 'CPU 静态对照，不是游戏截图；GPU 抗锯齿、实际描边与运行时效果仍需游戏内复测。', font=small, fill='#6f6258')
    output = PREVIEW / '神恶戏_实际字库十字对比_v1.png'
    canvas.save(output)
    style = Image.new('RGB', (1200, 390), '#f6f3ed')
    sd = ImageDraw.Draw(style)
    sd.text((24, 16), '动态字体样式诊断｜同等加粗与描边，非游戏截图', font=label_font, fill='#25211f')
    sd.text((190, 45), '原版', font=small, fill='#5b5550')
    sd.text((650, 45), '候选', font=small, fill='#5b5550')
    for i, (name, outline, bold) in enumerate((('常规 32px', 0, 0), ('加粗诊断 32px', 0, 0.3), ('描边诊断 32px', 0.7, 0))):
        y = 78 + i * 100
        sd.text((24, y), name, font=small, fill='#5b5550')
        a = dynamic_row(original_dynamic, 32, SAMPLE, outline, bold)
        b = dynamic_row(reopened, 32, SAMPLE, outline, bold)
        style.paste(a, (190, y - 6), a)
        style.paste(b, (650, y - 6), b)
    style.save(PREVIEW / '神恶戏_加粗描边诊断_v1.png')
    progress(f'独立原生字体样本已保存并回读验证，十字预览已生成；译库{len(records)}行、{len(required)}种字符的候选cmap预检缺字{len(missing)}种。等待字体预览确认；没有生成或安装新补丁。')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
