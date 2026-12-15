"""Write and reopen four approval-only native font samples, then compare them."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import copy
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import UnityPy
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parents[1]
ROOT = WORK.parent
sys.path.insert(0, str(WORK / 'scripts'))
sys.path.insert(0, str(ROOT / 'tools'))
from build_kamigami_patch import _sdf_glyph_bitmap
from inspect_baseline import progress
from prepare_font_preview import obj_find, render_sdf, dynamic_row, write_bundle
FONT_ROOT = ROOT / 'resources/fonts'
NEW = FONT_ROOT / 'Kamigami_NS_candidates_20261206'
OUT = WORK / 'preview/reselection_20261206'
REPORT = WORK / 'reports/font_reselection_v2.json'
SAMPLE = '春夏秋冬花月星空物語'
SYMBOLS = '，。？！……——「」'
CHINESE = '约定的学园，结衣的故事。'
CANDIDATES = [('A', 'IBM Plex Sans SC Regular', NEW / 'IBMPlexSansSC/IBMPlexSansSC-Regular.ttf'), ('B', '思源黑体 Normal（350）', NEW / 'SourceHanSans350/SourceHanSansSC-Normal.otf'), ('C', '霞鹜新晰黑 Regular', FONT_ROOT / 'Kamigami_NS_candidates_20261205/LxgwNeoXiHei/LXGWNeoXiHei.ttf'), ('D', '未来荧黑 Normal Regular', NEW / 'GlowSans/release/GlowSansSC-Normal-Regular.otf')]

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def required_chars():
    chars = set(SAMPLE + SYMBOLS + CHINESE)
    database = next((WORK / 'database').glob('*.sqlite'))
    corrections = {row['database_row']: row['after'] for row in map(json.loads, (WORK / 'reports/translation_corrections.jsonl').read_text(encoding='utf-8').splitlines())}
    with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as connection:
        for row_id, value in connection.execute('select id,machineTrans from artificialtrans'):
            target = json.loads(value or '{}').get('rengong', '')
            if isinstance(target, str):
                chars.update(corrections.get(row_id, target))
    return {ch for ch in chars if ord(ch) >= 32 and (not ch.isspace())}

def native_sample(identifier, name, path, required):
    directory = OUT / identifier
    directory.mkdir(exist_ok=True)
    payload = path.read_bytes()
    with TTFont(io.BytesIO(payload)) as font:
        family = font['name'].getDebugName(1)
        postscript = font['name'].getDebugName(6)
        cmap = font.getBestCmap()
        missing = sorted((ch for ch in required if ord(ch) not in cmap or cmap[ord(ch)] == '.notdef'))
        info = {'family': family, 'postscript': postscript, 'weight_class': font['OS/2'].usWeightClass, 'units_per_em': font['head'].unitsPerEm, 'hhea_ascent': font['hhea'].ascent, 'hhea_descent': font['hhea'].descent}
    if any((ch in missing for ch in SAMPLE + SYMBOLS + CHINESE)):
        raise ValueError(f'Preview glyph missing: {identifier}: {missing}')
    dynamic_path = directory / 'approval_dynamic_sample.bundle'
    if not dynamic_path.exists():
        env = UnityPy.load(str(WORK / 'original/Data/StreamingAssets/ui/uiobj00'))
        target = next((obj for obj in env.objects if obj.type.name == 'Font'))
        key = (target.assets_file.name, target.path_id)
        tree = target.read_typetree()
        tree['m_FontData'] = payload
        tree['m_FontNames'] = [family, postscript]
        target.save_typetree(tree)
        write_bundle(env, dynamic_path)
    dynamic = UnityPy.load(str(dynamic_path))
    target = next((obj for obj in dynamic.objects if obj.type.name == 'Font'))
    reopened_font = bytes(target.read_typetree()['m_FontData'])
    assert reopened_font == payload
    sdf_path = directory / 'approval_sdf_sample.bundle'
    if not sdf_path.exists():
        env = UnityPy.load(str(WORK / 'original/Data/StreamingAssets/scene/scene'))
        target = next((obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and 'm_CharacterTable' in obj.read_typetree()))
        tree = copy.deepcopy(target.read_typetree())
        texture_obj = obj_find(env, target.assets_file.name, tree['m_AtlasTextures'][0]['m_PathID'])
        texture = texture_obj.read()
        alpha = Image.new('L', (texture.m_Width, texture.m_Height), 0)
        padding = tree['m_AtlasPadding']
        face = ImageFont.truetype(io.BytesIO(reopened_font), 48)
        high_face = ImageFont.truetype(io.BytesIO(reopened_font), 192)
        glyphs, chars, used = ([], [], [])
        x, y, row_height = (16, 16, 0)
        for index, ch in enumerate(sorted(set(SAMPLE + SYMBOLS + CHINESE)), 1):
            image, size, bearing, advance = _sdf_glyph_bitmap(face, high_face, ch, padding, 4)
            if x + image.width > alpha.width:
                x, y, row_height = (16, y + row_height + 2, 0)
            assert y + image.height <= alpha.height
            alpha.paste(image, (x, alpha.height - y - image.height))
            glyphs.append({'m_Index': index, 'm_Metrics': {'m_Width': float(size[0]), 'm_Height': float(size[1]), 'm_HorizontalBearingX': float(bearing[0]), 'm_HorizontalBearingY': float(-bearing[1]), 'm_HorizontalAdvance': float(advance)}, 'm_GlyphRect': {'m_X': x + padding, 'm_Y': y + padding, 'm_Width': size[0], 'm_Height': size[1]}, 'm_Scale': 1.0, 'm_AtlasIndex': 0})
            chars.append({'m_ElementType': 1, 'm_Unicode': ord(ch), 'm_GlyphIndex': index, 'm_Scale': 1.0})
            used.append({'m_X': x, 'm_Y': y, 'm_Width': image.width, 'm_Height': image.height})
            x += image.width + 2
            row_height = max(row_height, image.height)
        tree['m_CharacterTable'], tree['m_GlyphTable'] = (chars, glyphs)
        tree['m_UsedGlyphRects'], tree['m_FreeGlyphRects'] = (used, [])
        target.save_typetree(tree)
        rgba = Image.new('RGBA', alpha.size)
        rgba.putalpha(alpha)
        texture.set_image(rgba, target_format=texture.m_TextureFormat, mipmap_count=1)
        texture.save()
        saved = write_bundle(env, sdf_path)
        saved_texture = obj_find(saved, texture_obj.assets_file.name, texture_obj.path_id).read().image.convert('RGBA').getchannel('A')
        assert saved_texture.tobytes() == alpha.tobytes()
        assert obj_find(saved, target.assets_file.name, target.path_id).read_typetree() == tree
    env = UnityPy.load(str(sdf_path))
    target = next((obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and 'm_CharacterTable' in obj.read_typetree()))
    tree = target.read_typetree()
    alpha = obj_find(env, target.assets_file.name, tree['m_AtlasTextures'][0]['m_PathID']).read().image.convert('RGBA').getchannel('A')
    for row in tree['m_CharacterTable']:
        assert row['m_Unicode'] in {ord(ch) for ch in SAMPLE + SYMBOLS + CHINESE}
    record = {'id': identifier, 'label': name, 'source_path': str(path), 'font_sha256': sha(payload), **info, 'sdf_sample_sha256': sha(sdf_path.read_bytes()), 'dynamic_sample_sha256': sha(dynamic_path.read_bytes()), 'required_characters': len(required), 'missing_db_characters': missing, 'component_sizes_changed': False, 'sdf_font_base_point_size': 48, 'outline_adjustment': 0, 'synthetic_bold_adjustment': 0, 'approved': False, 'runtime_tested': False}
    (directory / 'sample_evidence.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f'新候选{identifier}已完成原生字体小样写入/回读：{name}；修正后译库字符预检缺失{len(missing)}种。')
    return (record, tree, alpha, reopened_font)

def main():
    OUT.mkdir(exist_ok=True)
    required = required_chars()
    outputs = [native_sample(identifier, name, path, required) for identifier, name, path in CANDIDATES]
    original_env = UnityPy.load(str(WORK / 'original/Data/StreamingAssets/scene/scene'))
    original_obj = next((obj for obj in original_env.objects if obj.type.name == 'MonoBehaviour' and 'm_CharacterTable' in obj.read_typetree()))
    original_tree = original_obj.read_typetree()
    original_alpha = obj_find(original_env, original_obj.assets_file.name, original_tree['m_AtlasTextures'][0]['m_PathID']).read().image.convert('RGBA').getchannel('A')
    original_dynamic = next((WORK / 'preview/fonts').glob('original_Data_data.unity3d_*.ttf')).read_bytes()
    fonts = [('原版', 'FOT-Skip Std M', original_tree, original_alpha, original_dynamic)]
    fonts.extend(((record['id'], record['label'], tree, alpha, dynamic) for record, tree, alpha, dynamic in outputs))
    labels = ImageFont.truetype(str(FONT_ROOT / 'source-han-sans/SourceHanSansSC-Regular.otf'), 22)
    small = ImageFont.truetype(str(FONT_ROOT / 'source-han-sans/SourceHanSansSC-Regular.otf'), 18)
    canvas = Image.new('RGB', (1370, 200 + len(fonts) * 185), '#f8f5ef')
    draw = ImageDraw.Draw(canvas)
    draw.text((26, 16), '神々の悪戯 Unite Edition｜第二轮实际字库对照', font=labels, fill='#292521')
    draw.text((26, 50), '统一 48px 字库基准｜候选均已写入原生字体样本后重新解码｜未添加额外加粗', font=small, fill='#60574e')
    for i, (identifier, name, tree, alpha, payload) in enumerate(fonts):
        y = 96 + i * 185
        draw.line((26, y - 6, 1344, y - 6), fill='#d8d0c5')
        draw.text((26, y), f'{identifier}  {name}', font=labels, fill='#292521')
        row = render_sdf(tree, alpha, SAMPLE)
        canvas.paste(row, (24, y + 25), row)
        draw.text((620, y + 5), '动态字体 32px', font=small, fill='#60574e')
        row = dynamic_row(payload, 32, SAMPLE)
        canvas.paste(row, (610, y + 28), row)
        draw.text((26, y + 113), '标点', font=small, fill='#60574e')
        available = {row['m_Unicode'] for row in tree['m_CharacterTable']}
        symbol_text = '，。？！……——'
        if all((ord(ch) in available for ch in '♪長馬')):
            symbol_text += '♪長馬'
        symbols = render_sdf(tree, alpha, symbol_text, 32)
        canvas.paste(symbols, (82, y + 93), symbols)
        if identifier != '原版':
            phrase = render_sdf(tree, alpha, CHINESE, 32)
            canvas.paste(phrase, (610, y + 93), phrase)
    if any((row[0]['id'] == 'A' and 'derived' in row[0]['source_path'] for row in outputs)):
        draw.text((26, canvas.height - 85), 'A：缺少的♪、長、馬已用同系列日文字体补齐；原有样本笔画与字距不变。', font=small, fill='#706155')
    draw.text((26, canvas.height - 49), 'CPU 静态字库预览，不是游戏截图；实际描边、行距与 GPU 平滑仍需游戏内复测。', font=small, fill='#706155')
    main_path = OUT / '原版与新候选_实际字库.png'
    canvas.save(main_path)
    zoom = Image.new('RGB', (1160, 95 + len(fonts) * 207), '#f8f5ef')
    draw = ImageDraw.Draw(zoom)
    draw.text((24, 16), '十字笔画放大对照｜同一字库解码结果放大 2 倍', font=labels, fill='#292521')
    for i, (identifier, name, tree, alpha, payload) in enumerate(fonts):
        y = 65 + i * 207
        draw.text((24, y), f'{identifier}  {name}', font=labels, fill='#292521')
        row = render_sdf(tree, alpha, SAMPLE)
        row = row.resize((row.width * 2, row.height * 2), Image.Resampling.NEAREST)
        zoom.paste(row, (20, y + 22), row)
    zoom.save(OUT / '十字字形放大对比.png')
    records = [row[0] for row in outputs]
    evidence = {'date': '2026-12-06', 'reason': 'User rejected initial Marker Gothic likeness; all new candidates pending approval', 'sample': SAMPLE, 'sample_count': len(SAMPLE), 'runtime_tested': False, 'approval_required': True, 'complete_patch_built': False, 'candidates': records, 'coverage_scope': 'Database translation chars after two separately logged corrections, plus ten-character/Chinese/punctuation preview; not final game/custom-name coverage.', 'preview_contract': 'Standalone approval samples only; embedded SDF texture does not establish the production stream contract. Never install samples.'}
    REPORT.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f'{len(outputs)}组新候选的实际字库与放大对照已生成，全部仍待用户确认。上一版漫黑方案不再采用；未制作或安装正式补丁。')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
