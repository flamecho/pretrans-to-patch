raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
from PIL import Image, ImageFont
from distortedcode_font import configure, glyph_index, glyph_box
import yamiiro_cz_font as y
root = Path(__file__).resolve().parents[1]
w = root / _ptp_config.value('input_6743ed4168')
configure(w)
raw = (w / 'FONTMARU.bin').read_bytes()
im = Image.frombytes('L', (5600, 3200), raw[18 + 1024:]).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
alpha = [raw[18 + 4 * i + 3] for i in range(256)]
im = im.point(alpha)
font = ImageFont.truetype(str(root / 'resources/fonts/LXGWWenKai-Regular.ttf'), 46)
for c in 'Aagj!。あ国，。！？「」':
    code = int.from_bytes(c.encode('cp932'), 'big')
    idx = glyph_index(code)
    print('DC', repr(c), 'source_ink', im.crop(glyph_box(idx)).getbbox(), 'newbbox', font.getbbox(c, anchor='ls'), 'advance', font.getlength(c))
w = root / _ptp_config.value('input_67d0590260')
p = w / 'resources/font_switch_1920'
for suffix, face in [('16', 'ゴシック16'), ('30', 'ゴシック30')]:
    try:
        info = y.member(p / 'FONT__INFO.PAK', 'info' + suffix)
        size, cell, count, shape, draw, indexes, metrics = y.read_info(info)
        print('YAMIIRO', suffix, size, cell, count)
        font = ImageFont.truetype(str(root / 'resources/fonts/LXGWWenKai-Regular.ttf'), size)
        for c in 'Aa，。あ国「」':
            ix = indexes[ord(c)]
            d = draw[ix * 3:ix * 3 + 3]
            print(repr(c), ix, list(d), 'unicode_metric', list(metrics[ord(c) * 2:ord(c) * 2 + 2]), 'newbbox', font.getbbox(c, anchor='ls'))
    except ValueError as ex:
        print(ex)
