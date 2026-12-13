"""在 83 个已确认平假名(gi 129..211)上做模板匹配参数网格搜索。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageDraw, ImageFont
IDX = np.load('IDX.npy')
B = IDX[:109 * 8, :512].reshape(109, 8, 64, 8).transpose(0, 2, 1, 3)[:, :, :7, :7].astype(np.float32) / 255.0
tbl = []
for lead in list(range(129, 160)) + list(range(224, 253)):
    for trail in range(64, 253):
        if trail == 127:
            continue
        try:
            s = bytes([lead, trail]).decode('cp932')
        except Exception:
            continue
        if len(s) == 1:
            tbl.append(s)
GT = {gi: tbl[gi + 80] for gi in range(129, 212)}
GTCELL = {gi: gi + 132 for gi in GT}
cands = [GT[gi] for gi in sorted(GT)]
FONTS = {'msgothic': _ptp_config.value('input_7d1414ee10'), 'meiryo': _ptp_config.value('input_61b4b3ef58'), 'YuGothM': _ptp_config.value('input_3d80ddd5bd'), 'BIZUDGothicR': _ptp_config.value('input_ffb5aed1ed'), 'msmincho': _ptp_config.value('input_415f7ad9c7')}

def bank(fontpath, size, pad=3):
    bank = {}
    try:
        f = ImageFont.truetype(fontpath, size)
    except Exception:
        return None
    for ch in cands:
        im = Image.new('L', (size + 2 * pad, size + 2 * pad), 0)
        ImageDraw.Draw(im).text((pad, pad), ch, fill=255, font=f)
        a = np.asarray(im, np.float32) / 255.0
        sub = a[pad:pad + size, pad:pad + size]
        g7 = np.asarray(Image.fromarray((sub * 255).astype(np.uint8), 'L').resize((7, 7), Image.BOX), np.float32) / 255.0
        m = g7.max()
        if m > 0:
            g7 = g7 / m
        bank[ch] = g7
    return bank

def shift_score(a, b):
    best = -1
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            A = np.roll(np.roll(a, dy, 0), dx, 1)
            na, nb = (np.linalg.norm(A), np.linalg.norm(b))
            if na < 1e-06 or nb < 1e-06:
                continue
            v = float((A * b).sum() / (na * nb))
            best = max(best, v)
    return best
results = []
for fname, fp in FONTS.items():
    for size in (8, 10, 12, 16, 24):
        bk = bank(fp, size)
        if not bk:
            continue
        top1 = 0
        top3 = 0
        for gi in sorted(GT):
            g = B[GTCELL[gi] // 64, GTCELL[gi] % 64]
            sc = sorted(((shift_score(g, bk[c]), c) for c in cands), reverse=True)
            if sc[0][1] == GT[gi]:
                top1 += 1
            if GT[gi] in [c for _, c in sc[:3]]:
                top3 += 1
        n = len(GT)
        results.append((top1 / n, top3 / n, fname, size))
        print('%-14s size=%2d  top1=%2d/%d (%.2f)  top3=%2d (%.2f)' % (fname, size, top1, n, top1 / n, top3, top3 / n))
print()
results.sort(reverse=True)
print('BEST:', results[:6])
