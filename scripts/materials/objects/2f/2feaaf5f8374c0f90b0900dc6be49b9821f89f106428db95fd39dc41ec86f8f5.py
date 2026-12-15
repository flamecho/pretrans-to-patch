"""Create actual outline-weight samples, without producing an installable patch."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from array import array
from ctypes import byref
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'dependencies'))
sys.path.insert(0, str(WORK / 'scripts'))
import freetype
import numpy as np
import UnityPy
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates
from fontTools.ttLib.tables.ttProgram import Program
from PIL import Image, ImageDraw, ImageFont
import prepare_font_reselection as native
from inspect_baseline import progress
from prepare_font_preview import dynamic_row, obj_find, render_sdf
from prepare_neo_zhisong_preview import corpus_chars, EXPECTED_FONT_SHA, FONT
OUT = WORK / 'preview/user_neo_zhisong_bold_20261206_v2'
DERIVED = OUT / 'font/KamigamiSerif-Medium.ttf'
STRENGTH = 32
FAMILY = 'Kamigami Serif'
POSTSCRIPT = 'KamigamiSerif-Medium'
SAMPLE = '春夏秋冬花月星空物語'

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def line_metrics(font):
    fields = {'head': ('unitsPerEm',), 'hhea': ('ascent', 'descent', 'lineGap'), 'OS/2': ('sTypoAscender', 'sTypoDescender', 'sTypoLineGap', 'usWinAscent', 'usWinDescent')}
    return {table: {name: getattr(font[table], name) for name in names} for table, names in fields.items()}

def derive_font():
    assert sha(FONT) == EXPECTED_FONT_SHA
    OUT.mkdir(exist_ok=True)
    DERIVED.parent.mkdir(exist_ok=True)
    if DERIVED.exists():
        raise FileExistsError(DERIVED)
    font = TTFont(FONT, recalcTimestamp=False)
    before_metrics = line_metrics(font)
    before_advances = {name: value[0] for name, value in font['hmtx'].metrics.items()}
    before_cmap = font.getBestCmap().copy()
    face = freetype.Face(io.BytesIO(FONT.read_bytes()))
    assert face.num_glyphs == len(font.getGlyphOrder())
    changed = 0
    empty = 0
    for index, name in enumerate(font.getGlyphOrder()):
        old = font['glyf'][name]
        old_xmin = getattr(old, 'xMin', 0)
        face.load_glyph(index, freetype.FT_LOAD_NO_SCALE | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_BITMAP)
        outline = face.glyph.outline
        glyph = Glyph()
        if outline.n_points:
            for i in range(outline.n_points):
                outline._FT_Outline.points[i].x *= 64
                outline._FT_Outline.points[i].y *= 64
            error = freetype.FT_Outline_EmboldenXY(byref(outline._FT_Outline), STRENGTH * 64, STRENGTH * 64)
            if error:
                raise freetype.FT_Exception(error)
            freetype.FT_Outline_Translate(byref(outline._FT_Outline), -STRENGTH * 32, -STRENGTH * 32)
            assert freetype.FT_Outline_Check(byref(outline._FT_Outline)) == 0
            glyph.numberOfContours = outline.n_contours
            glyph.coordinates = GlyphCoordinates([(round(x / 64), round(y / 64)) for x, y in outline.points])
            glyph.endPtsOfContours = list(outline.contours)
            assert all((tag & 3 in (0, 1) for tag in outline.tags)), name
            glyph.flags = array('B', [tag & 1 for tag in outline.tags])
            glyph.program = Program()
            glyph.program.fromBytecode(b'')
            glyph.recalcBounds(font['glyf'])
            advance, lsb = font['hmtx'].metrics[name]
            font['hmtx'].metrics[name] = (advance, lsb + glyph.xMin - old_xmin)
            changed += 1
        else:
            glyph.numberOfContours = 0
            empty += 1
        font['glyf'][name] = glyph
    for table in ('fpgm', 'prep', 'cvt ', 'hdmx', 'LTSH', 'VDMX', 'DSIG'):
        if table in font:
            del font[table]
    for table in ('fpgm', 'prep'):
        font[table] = newTable(table)
        font[table].program = Program()
        font[table].program.fromBytecode(bytes([0]))
    for field, value in {'maxZones': 2, 'maxTwilightPoints': 0, 'maxStorage': 1, 'maxFunctionDefs': 1, 'maxInstructionDefs': 1, 'maxStackElements': 256}.items():
        setattr(font['maxp'], field, value)
    font['head'].flags &= ~(1 << 4)
    if 'gasp' in font:
        font['gasp'].gaspRange = {65535: 10}
    names = font['name']
    replace = {1: FAMILY, 2: 'Medium', 3: 'KamigamiSerif-Medium-20261206-32u', 4: FAMILY + ' Medium', 5: 'Version 1.071; Kamigami outline weight revision 32u', 6: POSTSCRIPT, 16: FAMILY, 17: 'Medium', 18: FAMILY + ' Medium'}
    for record in list(names.names):
        if record.nameID in replace:
            names.removeNames(nameID=record.nameID, platformID=record.platformID, platEncID=record.platEncID, langID=record.langID)
    for name_id, value in replace.items():
        names.setName(value, name_id, 3, 1, 1033)
    font['OS/2'].usWeightClass = 500
    font.save(DERIVED)
    font.close()
    with TTFont(DERIVED) as saved:
        assert line_metrics(saved) == before_metrics
        assert saved.getBestCmap() == before_cmap
        assert {name: value[0] for name, value in saved['hmtx'].metrics.items()} == before_advances
        assert saved['name'].getDebugName(1) == FAMILY
        assert saved['name'].getDebugName(6) == POSTSCRIPT
    return {'source_path': str(FONT), 'source_sha256': EXPECTED_FONT_SHA, 'derived_path': str(DERIVED), 'derived_sha256': sha(DERIVED), 'family': FAMILY, 'postscript': POSTSCRIPT, 'source_user_label': '霞鹜新致宋标准版v1.071的加粗派生', 'method': 'FT_Outline_EmboldenXY; decomposed unhinted outlines; symmetric ink expansion', 'freetype_version': freetype.version(), 'strength_font_units': STRENGTH, 'total_stroke_expansion_at_48px': STRENGTH / 2048 * 48, 'origin_translation_font_units': [-STRENGTH / 2, -STRENGTH / 2], 'all_horizontal_advances_preserved': True, 'cmap_preserved': True, 'line_metrics_unchanged': before_metrics, 'outlined_glyphs': changed, 'empty_glyphs': empty, 'hinting': 'Removed stale glyph hint programs; minimal no-op fpgm/prep preserve native phantom advances and prevent automatic-hinter symbol drift; no renderer-specific bold effect', 'license': 'IPA Font License v1.0; renamed derivative, source and replacement information retained'}

def load_sample(path):
    env = UnityPy.load(str(path / 'approval_sdf_sample.bundle'))
    obj = next((obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and 'm_CharacterTable' in obj.read_typetree()))
    tree = obj.read_typetree()
    alpha = obj_find(env, obj.assets_file.name, tree['m_AtlasTextures'][0]['m_PathID']).read().image.convert('RGBA').getchannel('A')
    env = UnityPy.load(str(path / 'approval_dynamic_sample.bundle'))
    data = bytes(next((obj for obj in env.objects if obj.type.name == 'Font')).read_typetree()['m_FontData'])
    return (tree, alpha, data)

def main():
    progress('正在生成新致宋真实轮廓加粗版：2048upem下总笔画扩张32单位（48px基准约0.75px），保持原字号、全部advance及字体行度量。')
    derivation = derive_font()
    for name in ('LICENSE.md', 'LICENSE_CHS.md'):
        shutil.copy2(FONT.parent / name, DERIVED.parent / name)
    (DERIVED.parent / '来源与替换说明.md').write_text(f"{_ptp_config.value('text_data_fcf47931f6')}{FONT}`\n\n原字体SHA256：`{EXPECTED_FONT_SHA}{_ptp_config.value('text_data_60d17c7a5a')}", encoding='utf-8')
    (DERIVED.parent / 'derivation.json').write_text(json.dumps(derivation, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f"真实加粗TTF已完成：{derivation['outlined_glyphs']}个轮廓字形；全部字符映射、advance、行度量回读一致。开始写入并回读动态Font和SDF审批资源。")
    native.OUT = OUT
    native.SYMBOLS += '♪長馬'
    required, pages, assets = corpus_chars()
    evidence, tree, alpha, data = native.native_sample('Bold32u', '新致宋来源：真实轮廓加粗32u', DERIVED, required)
    regular_tree, regular_alpha, regular_data = load_sample(WORK / 'preview/user_neo_zhisong_20261206/NeoZhiSong')

    def advances(t):
        glyphs = {row['m_Index']: row for row in t['m_GlyphTable']}
        return {row['m_Unicode']: glyphs[row['m_GlyphIndex']]['m_Metrics']['m_HorizontalAdvance'] for row in t['m_CharacterTable']}
    assert advances(tree) == advances(regular_tree)
    for size in (24, 32, 48, 96):
        a = ImageFont.truetype(io.BytesIO(regular_data), size)
        b = ImageFont.truetype(io.BytesIO(data), size)
        assert all((a.getlength(ch) == b.getlength(ch) for ch in required)), size
        assert a.getlength(SAMPLE) == b.getlength(SAMPLE), size
    original = UnityPy.load(str(WORK / 'original/Data/StreamingAssets/scene/scene'))
    obj = next((obj for obj in original.objects if obj.type.name == 'MonoBehaviour' and 'm_CharacterTable' in obj.read_typetree()))
    original_tree = obj.read_typetree()
    original_alpha = obj_find(original, obj.assets_file.name, original_tree['m_AtlasTextures'][0]['m_PathID']).read().image.convert('RGBA').getchannel('A')
    original_data = next((WORK / 'preview/fonts').glob('original_Data_data.unity3d_*.ttf')).read_bytes()
    rows = [('原版 FOT-Skip Std M', original_tree, original_alpha, original_data), ('上一版 新致宋常规', regular_tree, regular_alpha, regular_data), ('本次 新致宋加粗', tree, alpha, data)]
    labels = ImageFont.truetype(str(WORK.parent / 'resources/fonts/source-han-sans/SourceHanSansSC-Regular.otf'), 24)
    small = ImageFont.truetype(str(WORK.parent / 'resources/fonts/source-han-sans/SourceHanSansSC-Regular.otf'), 19)
    canvas = Image.new('RGB', (1400, 1540), '#f8f5ef')
    draw = ImageDraw.Draw(canvas)
    draw.text((26, 16), '神々の悪戯 Unite Edition｜霞鹜新致宋 加粗对比', font=labels, fill='#292521')
    draw.text((26, 54), '相同十字：春夏秋冬花月星空物語｜字号、字距、基线保留｜真实轮廓加粗，非图片描边', font=small, fill='#60574e')
    draw.text((26, 96), '① 实际 SDF 字库，48px 基准', font=labels, fill='#292521')
    sdf_rows = []
    for i, (label, t, atlas, payload) in enumerate(rows):
        y = 138 + i * 100
        draw.text((26, y + 20), label, font=small, fill='#60574e')
        image = render_sdf(t, atlas, SAMPLE)
        sdf_rows.append(image)
        canvas.paste(image, (260, y), image)
    draw.text((26, 458), '② 同一字形放大 2 倍：查看细笔画与内部留白', font=labels, fill='#292521')
    for i, ((label, *_), image) in enumerate(zip(rows, sdf_rows)):
        y = 503 + i * 197
        draw.text((26, y), label, font=small, fill='#60574e')
        zoom = image.resize((image.width * 2, image.height * 2), Image.Resampling.NEAREST)
        canvas.paste(zoom, (160, y + 20), zoom)
    draw.text((26, 1116), '③ 动态字体 32px：从保存后的 Font 资源读取', font=labels, fill='#292521')
    for i, (label, t, atlas, payload) in enumerate(rows):
        y = 1158 + i * 76
        draw.text((26, y + 16), label, font=small, fill='#60574e')
        image = dynamic_row(payload, 32, SAMPLE)
        canvas.paste(image, (260, y), image)
    draw.text((26, 1400), '加粗版标点与简体', font=small, fill='#60574e')
    image = render_sdf(tree, alpha, native.CHINESE + '……——？！♪長馬', 32)
    canvas.paste(image, (250, 1376), image)
    draw.text((26, 1484), '实际字库 CPU 静态预览；已保存并重新解码。不是游戏截图，GPU描边与显示效果仍待游戏内复测。', font=small, fill='#706155')
    image_path = OUT / '原版_常规_加粗_实际字库十字对比.png'
    canvas.save(image_path)
    ink_checks = []
    for ch in SAMPLE:
        a = ImageFont.truetype(io.BytesIO(regular_data), 192)
        b = ImageFont.truetype(io.BytesIO(data), 192)
        ink_a = float(np.asarray(a.getmask(ch)).sum())
        ink_b = float(np.asarray(b.getmask(ch)).sum())
        assert ink_b > ink_a, ch
        ink_checks.append({'character': ch, 'regular_ink': ink_a, 'bold_ink': ink_b, 'ratio': ink_b / ink_a})
    evidence.update({'derivation': derivation, 'preview_approved': False, 'runtime_tested': False, 'date': '2026-12-06', 'current_corpus_characters': len(required), 'missing_current_corpus_characters': evidence['missing_db_characters'], 'current_scenario_pages_and_choices': pages, 'current_json_assets': assets, 'preview_sample': SAMPLE, 'sample_count': len(SAMPLE), 'dynamic_advance_sizes_verified': [24, 32, 48, 96], 'sdf_advances_unchanged': True, 'actual_outline_emboldening': True, 'ink_checks_192px': ink_checks, 'component_sizes_changed': False, 'synthetic_bold_adjustment': '32 font-unit total expansion baked into TTF outlines', 'preview_contract': 'Incomplete approval-only native samples, not installable; SDF sample embedding does not establish production stream ownership.', 'coverage_scope': 'Current corrected translations/widgets/JSON superset; final additions/native literals/custom names require recheck.', 'images': [{'path': str(image_path), 'sha256': sha(image_path)}]})
    (WORK / 'reports/font_user_neo_zhisong_bold_20261206.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f'真实加粗Font/SDF小样已保存回读，十字每字墨量均增加；{len(required)}种当前字符无缺字，24/32/48/96px advance及行度量不变。新预览待确认，未制作正式补丁。')
    print(json.dumps({'preview': str(image_path), 'derived_sha256': sha(DERIVED), 'characters': len(required), 'missing': evidence['missing_db_characters'], 'preview_approved': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
