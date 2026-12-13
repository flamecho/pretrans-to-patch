"""字形模板匹配器 v2：先在「已目视确认的假名」上标定准确率，再用于汉字区。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageDraw, ImageFont
IDX = np.load('IDX.npy')
CW = CH = 8
COLS = 512 // CW
GW = GH = 7

def game_glyph(cell):
    r, c = divmod(cell, COLS)
    g = IDX[r * CH:r * CH + GH, c * CW:c * CW + GW].astype(np.float32)
    return g / 255.0
FONTS = [_ptp_config.value('input_43033dab01'), _ptp_config.value('input_b7f339d44c'), _ptp_config.value('input_38927f79ce'), _ptp_config.value('input_0d37f517da')]
BLUR = np.array([[1, 2, 1], [2, 4, 2], [1, 2, 1]], np.float32)
BLUR /= 16.0

def blur(a):
    p = np.pad(a, 1, mode='constant')
    out = np.zeros_like(a)
    for dy in range(3):
        for dx in range(3):
            out += BLUR[dy, dx] * p[dy:dy + a.shape[0], dx:dx + a.shape[1]]
    return out

def render(ch, size=13, pad=2):
    """返回 7x7 灰度（0..1），取多字体最佳对齐结果由调用方处理"""
    res = []
    for fp in FONTS:
        try:
            f = ImageFont.truetype(fp, size)
        except Exception:
            continue
        im = Image.new('L', (size + 2 * pad, size + 2 * pad), 0)
        d = ImageDraw.Draw(im)
        d.text((pad, pad), ch, fill=255, font=f)
        a = np.asarray(im, np.float32) / 255.0
        ys, xs = np.where(a > 0.12)
        if not len(ys):
            continue
        a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        h, w = a.shape
        s = min(GW / max(h, 1), GW / max(w, 1))
        nh, nw = (max(1, round(h * s)), max(1, round(w * s)))
        img = Image.fromarray((a * 255).astype(np.uint8), 'L').resize((nw, nh), Image.BILINEAR)
        b = np.asarray(img, np.float32) / 255.0
        canvas = np.zeros((GH, GW), np.float32)
        canvas[(GH - nh) // 2:(GH - nh) // 2 + nh, (GW - nw) // 2:(GW - nw) // 2 + nw] = b
        res.append(canvas)
    return res

def sim(a, b):
    """带 ±1 平移的最佳余弦相似度"""
    best = -1
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            A = np.roll(np.roll(a, dy, 0), dx, 1)
            A = blur(A)
            B = blur(b)
            na = np.linalg.norm(A)
            nb = np.linalg.norm(B)
            if na < 1e-06 or nb < 1e-06:
                continue
            v = float((A * B).sum() / (na * nb))
            if v > best:
                best = v
    return best
if __name__ == '__main__':
    GT = {130: 'あ', 132: 'い', 134: 'う', 136: 'え', 138: 'お', 139: 'か', 141: 'き', 143: 'く', 145: 'け', 292: 'ヱ'}
    cands = list(_ptp_config.value('text_data_68dd6336b8'))
    refs = {c: render(c) for c in cands}
    for gi, ch in sorted(GT.items()):
        g = game_glyph(gi + 132)
        sc = sorted(((max((sim(g, r) for r in refs[c])), c) for c in cands), reverse=True)
        rank = [c for _, c in sc].index(ch) + 1
        top = ', '.join(('%s%.3f' % (c, s) for s, c in sc[:5]))
        print('gi=%3d 真值=%s  rank=%2d/%d   top5: %s' % (gi, ch, rank, len(cands), top))
