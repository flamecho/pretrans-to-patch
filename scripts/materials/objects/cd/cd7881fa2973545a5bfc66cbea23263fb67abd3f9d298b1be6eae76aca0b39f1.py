raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, json, re, collections, struct
sys.path.insert(0, _ptp_config.value('input_7f0420caee'))
from fontTools.ttLib import TTFont
from PIL import Image, ImageFont, ImageDraw
w = Path(__file__).parent
fld = Path(_ptp_config.value('input_0240e8bacc'))
rows = json.loads((w / 'intake/database_rows.json').read_text(encoding='utf8'))
chars = set(''.join((r['target'] or '' for r in rows)))
chars = {c for c in chars if not c.isspace() and ord(c) >= 32}
src = set(json.loads((w / 'intake/source_character_set.json').read_text(encoding='utf8')))
src = {c for c in src if not c.isspace() and ord(c) >= 32 and (not 57344 <= ord(c) <= 63743)}
for weight in ['Regular', 'Medium']:
    p = fld / f'SourceHanSerifSC-{weight}.otf'
    ft = TTFont(p)
    cm = ft.getBestCmap()
    print(weight, 'donor needed', len(chars), 'missing', ''.join(sorted((c for c in chars if ord(c) not in cm))), 'source missing', ''.join(sorted((c for c in src if ord(c) not in cm))))
    for ni in [1, 2, 5]:
        print(ni, ft['name'].getDebugName(ni))
    for size in [15, 16, 17]:
        f = ImageFont.truetype(str(p), size * 8)
        print('raster', size, 'bbox', f.getbbox('世界時間主名前私心愛', anchor='ls'), 'length', f.getlength('世') / 8)
f = (w / 'font_original.uf').read_bytes()
nr = struct.unpack_from('<H', f, 2)[0]
ranges, entry, pixels = struct.unpack_from('<3I', f, 20)
for c in '世界時間主名前私心愛':
    k = int.from_bytes(c.encode('cp932'), 'big')
    idx = next((g + k - a for a, b, g in [struct.unpack_from('<3I', f, ranges + i * 12) for i in range(nr)] if a <= k < b))
    x, y, L, o = struct.unpack_from('<BBHI', f, entry + idx * 8)
    raw = f[pixels + o:pixels + o + L]
    stride = L // y
    for threshold in [3, 5, 12]:
        ink = [(xx, yy) for yy in range(y) for xx in range(x) if raw[yy * stride + xx // 2] >> (4 if xx % 2 == 0 else 0) & 15 >= threshold]
        print(c, 'cut', threshold, 'bounds', (min((a[0] for a in ink)), min((a[1] for a in ink)), max((a[0] for a in ink)) + 1, max((a[1] for a in ink)) + 1))
