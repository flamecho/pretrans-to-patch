raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import UnityPy, os
from PIL import Image, ImageDraw
env = UnityPy.load(_ptp_config.value('input_8e3c6baf83'))
font = [o for o in env.objects if o.path_id == 173][0]
d = font.read()
fd = d.m_fontData
chars = fd.m_chars
pages = getattr(d, 'm_textures', None)
print('pages', pages)
tex_obj = pages[0].read()
img = tex_obj.image
print('atlas size', img.size, tex_obj.m_Name)
W, H = img.size
want = [13115, 9834, 9734, 9829, 9825, 9824, 12290, 12289, 12354, 65311]
found = {}
for c in chars:
    code = None
    try:
        s = str(c.m_description)
        import re
        m = re.search('Code: \\[(\\d+)\\]', s)
        if m:
            code = int(m.group(1))
    except Exception:
        continue
    if code in want and code not in found:
        found[code] = c
SC = 4
cell = 44 * SC
out = Image.new('RGB', (cell * len(want), cell + 30), (255, 255, 255))
dr = ImageDraw.Draw(out)
for i, code in enumerate(want):
    c = found.get(code)
    if c is None:
        continue
    x, y, w, h = (int(c.m_x), int(c.m_y), int(c.m_width), int(c.m_height))
    if w <= 0 or h <= 0:
        continue
    crop = img.crop((x, y, x + w, y + h))
    crop = crop.resize((cell, cell), Image.NEAREST)
    out.paste(crop, (i * cell, 0))
    dr.text((i * cell + 4, cell + 4), 'U+%04X' % code, fill=(0, 0, 0))
out.save(_ptp_config.value('input_fe42ad605d'))
print('saved')
