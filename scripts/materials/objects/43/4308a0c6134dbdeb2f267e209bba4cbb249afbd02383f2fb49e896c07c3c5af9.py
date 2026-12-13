raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np, sys
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_a7f7528bcf')
d = open(W + 'ar999_0000.bin', 'rb').read()
e = struct.unpack_from('<I', d, 4)[0]
ents = []
o = 8
for i in range(e):
    ents.append((struct.unpack_from('<I', d, o)[0], struct.unpack_from('<I', d, o + 4)[0]))
    o += 8
off, end = ents[0]
e0 = d[off:end]
px = np.frombuffer(e0[64:64 + 512 * 872], dtype=np.uint8)
Wd, Hd = (512, 872)
idx = np.arange(Wd * Hd)
y = idx // Wd
x = idx % Wd
rowblocks = Wd // 32
bb = 32 * 8
off2 = (y // 8 * rowblocks + x // 32) * bb + y % 8 * 32 + x % 32
img = px[off2].reshape(Hd, Wd).astype(np.float32) / 255.0

def atlas_glyph(i):
    r, c = (i // 64, i % 64)
    return img[r * 8:r * 8 + 7, c * 8:c * 8 + 7].copy()
cands = []
for cp in range(32, 127):
    cands.append(chr(cp))
for cp in range(65377, 65439 + 1):
    cands.append(chr(cp))
seen = set()
for row in range(1, 95):
    for cell in range(1, 95):
        b = bytes([row + 160, cell + 160])
        try:
            ch = b.decode('euc_jp')
            if len(ch) == 1 and ch not in seen:
                seen.add(ch)
                cands.append(ch)
        except Exception:
            pass
cands = list(dict.fromkeys(cands))
print('candidates', len(cands))
S = 64
fontpath = _ptp_config.value('input_1a0107b0f9')
font = ImageFont.truetype(fontpath, S)

def render(ch):
    im = Image.new('L', (S * 2, S * 2), 0)
    dr = ImageDraw.Draw(im)
    dr.text((S // 2, S // 2), ch, fill=255, font=font)
    bb = im.getbbox()
    if bb is None:
        return None
    im = im.crop(bb)
    w, h = im.size
    m = max(w, h)
    sq = Image.new('L', (m, m), 0)
    sq.paste(im, ((m - w) // 2, (m - h) // 2))
    g = sq.resize((7, 7), Image.BOX)
    a = np.asarray(g, dtype=np.float32) / 255.0
    a = a / (a.max() if a.max() > 0 else 1)
    return a
templates = {}
for ch in cands:
    t = render(ch)
    if t is not None:
        templates[ch] = t
print('templates', len(templates))

def sim(a, b):
    aa = a - a.mean()
    bb2 = b - b.mean()
    na = np.linalg.norm(aa)
    nb = np.linalg.norm(bb2)
    if na < 1e-06 or nb < 1e-06:
        return 0.0
    return float((aa * bb2).sum() / (na * nb))

def best(g):
    gg = g / (g.max() if g.max() > 0 else 1)
    res = []
    for ch, t in templates.items():
        res.append((sim(gg, t), ch))
    res.sort(reverse=True)
    return res[:5]

def art(g, thr=0.35):
    s = ''
    for yy in range(7):
        s += ''.join(('#' if g[yy, xx] >= thr else '.' for xx in range(7))) + '\n'
    return s
rng = sys.argv[1] if len(sys.argv) > 1 else '128-140'
a, b = rng.split('-')
a = int(a)
b = int(b)
for i in range(a, b + 1):
    g = atlas_glyph(i)
    top = best(g)
    print('cell %d:' % i)
    print(art(g))
    print('  top:', [(c, round(100 * s)) for s, c in top])
