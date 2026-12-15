"""Bake ONLY preview characters, read native FFUs back, and compare real pixels."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent
FONT_ROOT = WORK.parent / 'resources/fonts'
SKILL = Path(_ptp_config.value('input_dc78bf6c04'))
sys.path.insert(0, str(SKILL))
from _lib.uf_font import Font, read_font, write_font, utf8key
from _lib.indexed_uf import decode_glyph
from preview_raster import bake_glyph_round
TEN = '天地世界王子公主人心'
EXTRA = ''
PROFILES = [dict(name='advfont.ffu', role='① 原版宋／明朝体', label='思源宋体 SC Regular', font=str(FONT_ROOT / 'source-han-serif/SourceHanSerifSC-Regular.otf'), raster_size=42.5, baseline=41.5, embolden=0.25, outline=1.75, thinning=0, x_offset=-1), dict(name='advfont2.ffu', role='② 原版圆体', label='寒蝉全圆体 F Regular', font=str(FONT_ROOT / 'chill-round-v3.200/ChillRoundFRegular.otf'), raster_size=40, baseline=40, embolden=0, outline=2.0, thinning=0.5, x_offset=1), dict(name='sysfont.ffu', role='③ 原版系统黑体', label='思源黑体 SC Medium', font=str(FONT_ROOT / 'source-han-sans/SourceHanSansSC-Medium.otf'), raster_size=27, baseline=27.5, embolden=0.125, outline=0, thinning=0, x_offset=0)]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def metrics(blob, chars):
    boxes, areas = ([], [])
    for char in chars:
        pixels = np.asarray(decode_glyph(blob, char))
        alpha = pixels[:, :, 3] > 32
        white = alpha & (pixels[:, :, 0] > 128)
        yy, xx = np.where(alpha)
        boxes.append([int(xx.min()), int(yy.min()), int(xx.max() + 1), int(yy.max() + 1)])
        areas.append([int(white.sum()), int(alpha.sum())])
    return {'mean_bbox': np.mean(boxes, axis=0).round(3).tolist(), 'mean_fill_outer_area': np.mean(areas, axis=0).round(3).tolist()}

def strip(blob, chars, gap=0):
    images = [decode_glyph(blob, char) for char in chars]
    canvas = Image.new('RGBA', (sum((i.width + gap for i in images)) + 12, max((i.height for i in images)) + 12), '#747b86')
    x = 6
    for tile in images:
        canvas.alpha_composite(tile, (x, 6))
        x += tile.width + gap
    return canvas.convert('RGB')

def main():
    output = WORK / 'font_preview_v1'
    output.mkdir(exist_ok=True)
    database = WORK / 'baseline/translation.sqlite'
    required = set(''.join(('尤莉娅尤莉', TEN, EXTRA)))
    with sqlite3.connect(f'file:{database.as_posix()}?mode=ro', uri=True) as connection:
        for payload, in connection.execute('select machineTrans from artificialtrans'):
            text = json.loads(payload or '{}').get('rengong', '')
            text = re.sub('#[A-Za-z]+\\[[^\\]]*\\]|#n', '', text)
            required.update((c for c in text if ord(c) >= 32 and (not c.isspace())))
    report = {'sample': TEN, 'sample_count': len(TEN), 'extra_sample': EXTRA, 'scope': 'Only preview glyphs baked; no patch or full replacement fonts produced', 'spacing': 'Storage cells side by side; no additional tracking. This is a glyph/style comparison, not a runtime spacing claim.', 'runtime_tested': False, 'approved': False, 'profiles': []}
    W, H = (1320, 1580)
    image = Image.new('RGB', (W, H), '#f3f4f2')
    draw = ImageDraw.Draw(image)
    family = _ptp_config.value('input_bca8194272')
    title = ImageFont.truetype(family, 30)
    label = ImageFont.truetype(family, 22)
    small = ImageFont.truetype(family, 18)
    draw.text((28, 20), '《猛兽们与公主》原版字库 → 中文候选字体', font=title, fill='#172b43')
    draw.text((28, 65), '同样十字：' + TEN + '  ｜ 原版直接解码；候选写入 UF 后独立解码', font=label, fill='#40546b')
    draw.text((28, 100), '保留原字格、调色板和透明度；下方放大图仅用最近邻放大像素。尚未制作补丁。', font=small, fill='#526478')
    for index, profile in enumerate(PROFILES):
        original = (WORK / 'font_analysis' / profile['name']).read_bytes()
        source = read_font(original)
        assert write_font(source) == original
        palette = [tuple(source.prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)]
        chars = ''.join(dict.fromkeys(TEN + EXTRA))
        font = Font(source.header, source.prefix, source.footer, [], {})
        hashes = {}
        with TTFont(profile['font']) as vector:
            cmap = vector.getBestCmap()
            missing = ''.join(sorted((c for c in required if ord(c) not in cmap)))
            family_names = sorted({n.toUnicode() for n in vector['name'].names if n.nameID == 1})
            version = sorted({n.toUnicode() for n in vector['name'].names if n.nameID == 5})
            weight = vector['OS/2'].usWeightClass
        for char in chars:
            assert ord(char) in cmap, (profile['name'], char)
            old = source.glyphs[source.mapping[utf8key(char)]] if utf8key(char) in source.mapping else source.glyphs[source.mapping[utf8key(TEN[0])]]
            width, height = old[:2]
            raster_size = profile['raster_size']
            if ord(char) < 128:
                raster_size = min(raster_size, width - 2 * profile['outline'] - 1)
            try:
                native = bake_glyph_round(char, profile['font'], width, height, palette, raster_size=raster_size, baseline=profile['baseline'], embolden=profile['embolden'], outline=profile['outline'], supersample=8, thinning=profile['thinning'], x_offset=profile['x_offset'])
            except ValueError:
                print('Failed preview character', profile['name'], repr(char), flush=True)
                raise
            font.mapping[utf8key(char)] = len(font.glyphs)
            font.glyphs.append((width, height, native))
            hashes[char] = {'width': width, 'height': height, 'raster_size': raster_size, 'pixel_sha256': sha(native)}
        packed = write_font(font)
        reread = read_font(packed)
        assert reread.glyphs == font.glyphs and reread.mapping == font.mapping
        (output / profile['name']).write_bytes(packed)
        entry = dict(profile, glyphs=hashes, original_sha256=sha(original), sample_ffu_sha256=sha(packed), font_sha256=sha(Path(profile['font']).read_bytes()), source_metrics=metrics(original, TEN), candidate_metrics=metrics(packed, TEN), coverage_required=len(required), missing=missing, family_names=family_names, version=version, weight=weight)
        report['profiles'].append(entry)
        print(profile['name'], 'source', entry['source_metrics'], 'candidate', entry['candidate_metrics'], 'required', len(required), 'missing', repr(missing), flush=True)
        y = 150 + index * 470
        draw.rounded_rectangle((18, y, 1302, y + 450), radius=12, fill='#ffffff', outline='#d9dfde')
        draw.text((34, y + 12), profile['role'] + '  ' + profile['name'] + '  →  ' + profile['label'], font=label, fill='#172b43')
        sample_dimensions = source.glyphs[source.mapping[utf8key(TEN[0])]][:2]
        draw.text((34, y + 46), f"原字格 {sample_dimensions[0]}×{sample_dimensions[1]} px；候选栅格 {profile['raster_size']} px；基线 {profile['baseline']}；描边 {profile['outline']} px；加粗 {profile['embolden']}／收细 {profile['thinning']}", font=small, fill='#526478')
        for k, (caption, blob) in enumerate((('原版', original), ('候选', packed))):
            line = strip(blob, TEN)
            draw.text((34, y + 90 + k * 116), caption + ' 2×', font=label, fill='#172b43')
            image.paste(line.resize((line.width * 2, line.height * 2), Image.Resampling.NEAREST), (170, y + 82 + k * 116))
        draw.text((34, y + 330), '1×像素：原版（左）／候选（右）', font=small, fill='#526478')
        image.paste(strip(original, TEN), (34, y + 361))
        image.paste(strip(packed, TEN), (690, y + 361))
    image.save(output / '字体十字对照.png')
    (output / 'preview_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    main()
