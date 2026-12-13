raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from collections import Counter
from fontTools.ttLib import TTFont
import UnityPy
from PIL import ImageFont
p = Path(_ptp_config.value('input_e0699cb775'))
ft = Path(_ptp_config.value('input_2ff8d2b85c'))
env = UnityPy.load(str(p))
fonts = [o for o in env.objects if o.type.name == 'MonoBehaviour' and (o.peek_name() or '').endswith(' SDF')]
main = next((o for o in fonts if (o.peek_name() or '').startswith('FOT-TsukuBMinPr6-D')))
tree = main.read_typetree()
chars = {c['m_Unicode']: c for c in tree['m_CharacterTable']}
glyphs = {g['m_Index']: g for g in tree['m_GlyphTable']}
tt = TTFont(ft)
cmap = set().union(*(set(t.cmap.keys()) for t in tt['cmap'].tables))
missing = sorted(set(chars) - cmap)
print('font internal names', [(n.nameID, n.toUnicode()) for n in tt['name'].names if n.nameID in (1, 2, 4, 6)][:8])
print('required', len(chars), 'cmap missing', len(missing), [hex(x) for x in missing[:30]])
f = ImageFont.truetype(str(ft), 60)
invalid = []
font_bbox_mismatch = []
rect_sizes = Counter()
ink_sizes = Counter()
extremes = []
for cp, c in chars.items():
    g = glyphs.get(c['m_GlyphIndex'])
    r = g['m_GlyphRect']
    m = g['m_Metrics']
    w, h = (r['m_Width'], r['m_Height'])
    rect_sizes[w, h] += 1
    if cp in (9, 10, 13, 32, 160) or w == 0 or h == 0:
        continue
    ch = chr(cp)
    try:
        b = f.getbbox(ch, anchor='ls')
    except Exception as e:
        invalid.append((cp, 'ERR', str(e)))
        continue
    x0, y0, x1, y1 = b
    tx0 = x0 + round(m['m_HorizontalBearingX'])
    tx1 = x1 + round(m['m_HorizontalBearingX'])
    ty0 = y0 + round(m['m_HorizontalBearingY'])
    ty1 = y1 + round(m['m_HorizontalBearingY'])
    if tx0 < 0 or ty0 < 0 or tx1 > w or (ty1 > h):
        invalid.append((cp, (x0, y0, x1, y1), (tx0, ty0, tx1, ty1), (w, h), m['m_HorizontalBearingX'], m['m_HorizontalBearingY']))
    if x1 - x0 != m['m_Width'] or y1 - y0 != m['m_Height']:
        font_bbox_mismatch.append((cp, (x1 - x0, y1 - y0), (m['m_Width'], m['m_Height'])))
    ink_sizes[x1 - x0, y1 - y0] += 1
    if len(extremes) < 15 and (x1 - x0 > 60 or y1 - y0 > 60):
        extremes.append((cp, b, (w, h)))
print('rect sizes top', rect_sizes.most_common(15))
print('raster ink size top', ink_sizes.most_common(15))
print('out of bounds count', len(invalid))
print('out of bounds sample', [(hex(x[0]), x[1:]) for x in invalid[:40]])
print('font box versus metrics differences', len(font_bbox_mismatch), 'sample', [(hex(x[0]), x[1:]) for x in font_bbox_mismatch[:20]])
