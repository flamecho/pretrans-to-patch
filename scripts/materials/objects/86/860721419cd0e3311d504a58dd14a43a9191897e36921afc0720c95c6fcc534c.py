raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy, collections
from PIL import ImageFont
p = Path(_ptp_config.value('input_07a1564a76'))
ft = Path(_ptp_config.value('input_19445579da'))
e = UnityPy.load(str(p))
o = next((x for x in e.objects if x.type.name == 'MonoBehaviour' and (x.peek_name() or '').startswith('FOT-TsukuBMinPr6-D')))
t = o.read_typetree()
cmap = {c['m_GlyphIndex']: c['m_Unicode'] for c in t['m_CharacterTable']}
f = ImageFont.truetype(str(ft), 60)
fits = []
bad = []
for g in t['m_GlyphTable']:
    r = g['m_GlyphRect']
    w, h = (r['m_Width'], r['m_Height'])
    cp = cmap.get(g['m_Index'])
    if not cp or not w or (not h):
        continue
    b = f.getbbox(chr(cp), anchor='mm')
    gw, gh = (b[2] - b[0], b[3] - b[1])
    scale = min(1, w / max(1, gw), h / max(1, gh))
    fits.append(scale)
    if scale < 0.995:
        bad.append((cp, (w, h), (gw, gh), round(scale, 3), b))
print('glyphs with ink', len(fits), 'needs downscale', len(bad), 'scale min', min(fits), 'percentiles', [(p, sorted(fits)[int((len(fits) - 1) * p)]) for p in (0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99)])
print('low examples', [(hex(cp), r, ink, s) for cp, r, ink, s, b in sorted(bad, key=lambda x: x[3])[:35]])
