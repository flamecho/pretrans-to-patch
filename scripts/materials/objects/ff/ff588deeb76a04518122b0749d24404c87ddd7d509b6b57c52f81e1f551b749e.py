raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy, collections
from PIL import Image, ImageDraw, ImageFont, ImageFilter
p = Path(_ptp_config.value('input_7790d9acd2'))
ft = Path(_ptp_config.value('input_bc7293c727'))
e = UnityPy.load(str(p))
o = next((x for x in e.objects if x.type.name == 'MonoBehaviour' and (x.peek_name() or '').startswith('FOT-TsukuBMinPr6-D')))
t = o.read_typetree()
cmap = {c['m_GlyphIndex']: c['m_Unicode'] for c in t['m_CharacterTable']}
f = ImageFont.truetype(str(ft), 240)
overflow = []
scales = []
non = []
for g in t['m_GlyphTable']:
    r = g['m_GlyphRect']
    w, h = (r['m_Width'], r['m_Height'])
    cp = cmap.get(g['m_Index'])
    if not cp or not w or (not h):
        continue
    pad = 16
    temp = Image.new('L', (w * 4 + pad * 2, h * 4 + pad * 2), 0)
    ImageDraw.Draw(temp).text((temp.width // 2, temp.height // 2), chr(cp), font=f, fill=255, anchor='mm')
    b = temp.getbbox()
    if not b:
        continue
    bw, bh = (b[2] - b[0], b[3] - b[1])
    s = min(1, (w * 4 - 4) / bw, (h * 4 - 4) / bh)
    scales.append(s)
    if s < 0.999:
        overflow.append((cp, (w, h), (bw / 4, bh / 4), s))
    non.append((cp, (w, h), (bw / 4, bh / 4), b))
print('ink glyphs', len(non), 'overflow', len(overflow), 'scales min/percentile', min(scales), [(x, sorted(scales)[int((len(scales) - 1) * x)]) for x in (0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99)])
print('overflow examples', [(hex(cp), r, ink, round(s, 3)) for cp, r, ink, s in sorted(overflow, key=lambda x: x[3])[:40]])
