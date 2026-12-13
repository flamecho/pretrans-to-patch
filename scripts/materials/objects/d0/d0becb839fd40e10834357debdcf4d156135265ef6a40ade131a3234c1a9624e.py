from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import datetime
import hashlib
import json
import sqlite3
import sys
import time
import unicodedata
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '_pydeps'))
import UnityPy
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

def log(message):
    stamp = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    for path in [ROOT / 'progress.md', Path(_ptp_config.value('input_e15097d7d2'))]:
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp}：{message}\n')
    print(message, flush=True)

def main():
    approved = json.loads((ROOT / 'preview/approved_975_font.json').read_text(encoding='utf-8'))
    path = Path(approved['source_font'])
    assert hashlib.sha256(path.read_bytes()).hexdigest() == approved['source_font_sha256']
    assert (approved['raster_px'], approved['oversampling'], approved['synthetic_emboldening']) == (22, 8, 0.375)
    cmap = TTFont(path).getBestCmap()
    env = UnityPy.load(str(ROOT / 'extract/cache/psarc/Media/resources.assets'))
    original = {r['index'] for r in env.file.objects[5670].read_typetree()['m_CharacterRects']}
    chars = set(original) & set(cmap)
    for a in range(161, 248):
        for b in range(161, 255):
            try:
                char = bytes([a, b]).decode('gb2312')
            except UnicodeDecodeError:
                continue
            chars.add(ord(char))
    with sqlite3.connect(str(ROOT / 'db/TOKYOヤマノテBOYS for V FAN DISC.sqlite')) as db:
        for row in db.execute('select machineTrans from artificialtrans'):
            chars.update(map(ord, json.loads(row[0])['rengong']))
    chars.discard(65533)
    chars = sorted((c for c in chars if c in cmap and (not unicodedata.category(chr(c)).startswith('C'))))
    font = ImageFont.truetype(str(path), 22 * 8)
    cache_path = ROOT / 'preview/approved_975_glyph_cache_v2.sqlite'
    cache = sqlite3.connect(cache_path)
    cache.execute('create table if not exists glyphs (codepoint integer primary key, rect_json text not null, width integer not null, height integer not null, alpha blob not null, alpha_sha256 text not null)')
    cache.execute('create table if not exists metadata (key text primary key, value text not null)')
    config = {'source_font_sha256': approved['source_font_sha256'], 'raster_px': 22, 'oversampling': 8, 'synthetic_emboldening': 0.375, 'baseline_x': 36, 'baseline_y': 56, 'diagnostic_canvas': [96, 96], 'advance': 'natural source-font advance at the approved raster size'}
    cfg = json.dumps(config, sort_keys=True)
    previous = cache.execute("select value from metadata where key='config'").fetchone()
    if previous:
        assert previous[0] == cfg
    else:
        cache.execute('insert into metadata values (?,?)', ('config', cfg))
        cache.commit()
    existing = {x[0] for x in cache.execute('select codepoint from glyphs')}
    last_log = time.monotonic()
    for n, codepoint in enumerate(chars, 1):
        if codepoint not in existing:
            char = chr(codepoint)
            padded = Image.new('L', (96 * 8, 96 * 8), 0)
            ImageDraw.Draw(padded).text((36 * 8, 56 * 8), char, font=font, anchor='ls', fill=255, stroke_width=3, stroke_fill=255)
            padded = padded.resize((96, 96), Image.Resampling.LANCZOS)
            bounds = padded.getbbox()
            if bounds:
                assert bounds[0] >= 2 and bounds[1] >= 2 and (bounds[2] <= 94) and (bounds[3] <= 94), (codepoint, bounds)
                box = (bounds[0] - 1, bounds[1] - 1, bounds[2] + 1, bounds[3] + 1)
                bitmap = padded.crop(box)
                vert = {'x': float(box[0] - 36), 'y': float(56 - box[1]), 'width': float(bitmap.width), 'height': float(-bitmap.height)}
            else:
                assert char.isspace() or unicodedata.category(char).startswith('M'), hex(codepoint)
                bitmap = Image.new('L', (1, 1), 0)
                vert = {'x': 0.0, 'y': 0.0, 'width': 1.0, 'height': -1.0}
            advance = font.getlength(char) / 8
            rect = {'index': codepoint, 'vert': vert, 'advance': advance, 'flipped': False}
            data = bitmap.tobytes()
            cache.execute('insert into glyphs values (?,?,?,?,?,?)', (codepoint, json.dumps(rect, sort_keys=True), bitmap.width, bitmap.height, data, hashlib.sha256(data).hexdigest()))
        if n % 500 == 0:
            cache.commit()
        if time.monotonic() - last_log > 90:
            log(f'975 字形缓存已栅格化/验证 {n}/{len(chars)} 字；仅缓存，尚未构建发行补丁。')
            last_log = time.monotonic()
    cache.commit()
    for sample in approved['glyphs']:
        rect_json, data, sha = cache.execute('select rect_json, alpha, alpha_sha256 from glyphs where codepoint=?', (ord(sample['character']),)).fetchone()
        rect = json.loads(rect_json)
        assert sha == sample['alpha_sha256'] == hashlib.sha256(data).hexdigest(), sample['character']
        for field in ['index', 'vert', 'advance', 'flipped']:
            assert rect[field] == sample['record'][field], (sample['character'], field)
    count = cache.execute('select count(*) from glyphs').fetchone()[0]
    cache.close()
    log(f'975 字库已缓存 {count} 字形，批准小样28字的 Alpha、基线矩形及advance全部精确相同；正式字库仍将按最终显示字符选择并回读。')
if __name__ == '__main__':
    main()
