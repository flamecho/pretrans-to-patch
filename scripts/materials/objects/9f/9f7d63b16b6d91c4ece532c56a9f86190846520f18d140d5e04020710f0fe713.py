"""Decode packaged body glyphs and compose native CPU placement, without edits."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b55e1740dd as _ptp_config
from pathlib import Path
import hashlib
import json
import math
import sys
import zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent
sys.path[:0] = [_ptp_config.value('input_3cf6eb4cf1'), _ptp_config.value('input_ad1fb30770')]
from bws_ffu_font import read_uf, utf8key
from cpk import CPK
from ghp_native_renderer import Renderer
OUT = WORK / 'body_spacing_preview_20261205'
SAMPLE = '少女心中充满无限希望'
LABEL_FONT = _ptp_config.value('input_d5872abaec')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def decode(font, char):
    width, height, packed = font.glyphs[font.mapping[utf8key(char)]]
    stride = (width + 7) // 8 * 8
    raw = np.frombuffer(packed, dtype=np.uint8).reshape(height, stride // 2)
    indices = np.empty((height, stride), dtype=np.uint8)
    indices[:, 0::2] = raw >> 4
    indices[:, 1::2] = raw & 15
    palette = np.frombuffer(font.prefix[8:72], dtype=np.uint8).reshape(16, 4)[:, [2, 1, 0, 3]]
    return Image.fromarray(palette[indices[:, :width]], 'RGBA')

def main():
    OUT.mkdir(exist_ok=True)
    assert len(SAMPLE) == 10
    record = json.loads((WORK / 'release_record.json').read_text(encoding='utf-8'))
    archive = Path(record['archive'])
    assert sha(archive.read_bytes()) == record['sha256']
    source_cpk = WORK / 'package_readback/SYSTEM.CPK'
    member = 'atmosphere/contents/01002AB02254C000/romfs/SYSTEM.CPK'
    with zipfile.ZipFile(archive) as z:
        assert sha(z.read(member)) == sha(source_cpk.read_bytes())
    cpk = CPK(str(source_cpk))
    try:
        fonts = {label: cpk.raw(next((e for e in cpk.entries if e['name'] == 'WINDOW/FONT/' + label + '.ffu'))) for label in ('advfont', 'sysfont')}
    finally:
        cpk.f.close()
    for label, data in fonts.items():
        assert sha(data) == record['summary']['font_faces'][label]['sha256']
    image = (WORK / 'main.revision.flat').read_bytes()
    assert sha(image) == record['summary']['patched_flat_sha256']
    native = Renderer(image, fonts)
    placements = native.render('~GH~' + SAMPLE)
    fd = native.render('~GF~' + SAMPLE)
    assert len(placements['lines']) == 1
    assert placements['placements'] == fd['placements']
    assert ''.join((p['char'] for p in placements['placements'])) == SAMPLE
    face = read_uf(fonts['advfont'])
    steps = [b['left'] - a['left'] for a, b in zip(placements['placements'], placements['placements'][1:])]
    gaps = [b['left'] - a['right'] for a, b in zip(placements['placements'], placements['placements'][1:])]
    assert max(steps) - min(steps) < 0.001
    assert all((abs(gap - 6 * 48 / 99) < 0.001 for gap in gaps))
    oversample = 8
    pad = 12
    right = max((p['right'] for p in placements['placements']))
    strip = Image.new('RGBA', ((math.ceil(right) + pad * 2) * oversample, (48 + pad * 2) * oversample), '#30434f')
    for p in placements['placements']:
        glyph = decode(face, p['char'])
        width = p['right'] - p['left']
        scale = width / glyph.width
        height = glyph.height * scale
        resized = glyph.resize((round(width * oversample), round(height * oversample)), Image.Resampling.BILINEAR)
        strip.alpha_composite(resized, (round((p['left'] + pad) * oversample), round((p['y'] - height / 2 + pad) * oversample)))
    strip = strip.resize((strip.width // oversample, strip.height // oversample), Image.Resampling.LANCZOS).convert('RGB')
    strip.save(OUT / '正文十字_原比例.png')
    big = strip.resize((strip.width * 3, strip.height * 3), Image.Resampling.NEAREST)
    big.save(OUT / '正文十字_三倍.png')
    sheet = Image.new('RGB', (1440, 560), '#202b35')
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.truetype(LABEL_FONT, 32)
    label = ImageFont.truetype(LABEL_FONT, 25)
    note = ImageFont.truetype(LABEL_FONT, 22)
    draw.text((30, 18), '游戏正文实际字间距 · 十个字', font=title, fill='#ffffff')
    draw.text((30, 65), '成品字库 + 原生正文排字位置；主篇 / FD 普通正文相同', font=note, fill='#bcd0df')
    draw.text((30, 110), '原比例 · 按游戏 960×720 内部画布', font=label, fill='#f3cc90')
    sheet.paste(strip, (30, 151))
    draw.text((30, 244), '3 倍像素放大 · 字间距同步放大', font=label, fill='#f3cc90')
    sheet.paste(big, (30, 283))
    draw.text((30, 508), f'相邻字格起点间距 {sum(steps) / len(steps):.2f}；字格间额外空隙 {sum(gaps) / len(gaps):.2f} 逻辑像素', font=note, fill='#c9d9e5')
    sheet.save(OUT / '正文十字_实际字距预览.png')
    metrics = {'sample': SAMPLE, 'characters': len(SAMPLE), 'patch_sha256': record['sha256'], 'font_sha256': sha(fonts['advfont']), 'native_font_size': 48, 'native_advance_spacing': 6, 'cell_width': 82, 'cell_height': 99, 'mean_origin_step_logical_px': sum(steps) / len(steps), 'mean_extra_cell_gap_logical_px': sum(gaps) / len(gaps), 'placements': placements, 'main_fd_plain_geometry_identical': True, 'rendering': 'Actual packaged palette glyphs at isolated native CPU quad positions; bilinear bitmap preview; not a GPU screenshot', 'runtime_tested': False}
    (OUT / '正文十字_度量.json').write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in metrics.items() if k != 'placements'}, ensure_ascii=False, indent=2))
    print(str(OUT / '正文十字_实际字距预览.png'))
if __name__ == '__main__':
    main()
