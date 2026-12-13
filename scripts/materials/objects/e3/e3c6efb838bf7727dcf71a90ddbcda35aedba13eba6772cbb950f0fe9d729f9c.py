"""对 need_glyphs.npy（每格 8x8）做模板匹配，输出 top4。
并在「已知假名」上做准确率自检。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, os
import numpy as np
from PIL import Image, ImageFont, ImageDraw
W = _ptp_config.value('input_b7bb9761a8')
FONTS = [f for f in [_ptp_config.value('input_a9a83b3a2e'), _ptp_config.value('input_33e3ce8409'), _ptp_config.value('input_1c6d91f877'), _ptp_config.value('input_21a0ec2a48')] if os.path.exists(f)]
print('fonts:', [os.path.basename(f) for f in FONTS])
tbl = []
for lead in range(129, 253):
    for trail in list(range(64, 127)) + list(range(128, 253)):
        try:
            s = bytes([lead, trail]).decode('cp932')
        except Exception:
            continue
        if len(s) == 1:
            tbl.append(s)
print('sjis table:', len(tbl))
SZ = 16

def norm(ink):
    ys, xs = np.where(ink > 0.2)
    if len(ys) == 0:
        return np.zeros(SZ * SZ, np.float32)
    c = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    im = Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8), 'L').resize((SZ, SZ), Image.BILINEAR)
    v = np.asarray(im, np.float32).ravel()
    v -= v.mean()
    n = np.linalg.norm(v)
    return (v / n).astype(np.float32) if n > 1e-06 else v.astype(np.float32)
refs, rchars = ([], [])
for fp in FONTS:
    for size in (8, 9, 10, 11, 12):
        try:
            ft = ImageFont.truetype(fp, size)
        except Exception:
            continue
        for ch in tbl:
            im = Image.new('L', (24, 24), 255)
            ImageDraw.Draw(im).text((4, 2), ch, fill=0, font=ft)
            ink = (255 - np.asarray(im, np.float32)) / 255.0
            v = norm(ink)
            if v.any():
                refs.append(v)
                rchars.append(ch)
R = np.stack(refs)
print('refs:', R.shape)
gs = np.load(W + 'need_glyphs.npy').astype(np.float32) / 15.0
need = json.load(open(W + 'need_codes.json', encoding='utf-8'))
Q = np.stack([norm(g) for g in gs])
print('queries:', Q.shape)
S = R @ Q.T
res = []
for k in range(len(need)):
    order = np.argsort(-S[:, k])[:5]
    r = dict(need[k])
    r['top'] = [[rchars[j], round(float(S[j, k]), 3)] for j in order]
    res.append(r)
json.dump(res, open(W + 'match_map.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('saved match_map.json')
ok = bad = 0
miss = []
for r in res:
    gi = r['gi']
    if gi is None:
        continue
    j = gi + 80
    if not 0 <= j < len(tbl):
        continue
    t = tbl[j]
    if 12353 <= ord(t) <= 12438 or 12449 <= ord(t) <= 12534:
        if r['top'][0][0] == t:
            ok += 1
        else:
            bad += 1
            miss.append((r['code'], t, r['top'][0]))
print('KANA acc: %d/%d = %.1f%%' % (ok, ok + bad, 100.0 * ok / max(1, ok + bad)))
for m in miss[:20]:
    print('   miss', m)
import pickle
D = pickle.load(open(W + 'map_bestM7.pkl', 'rb'))
sym2id = D['sym2id']
chars = D['chars']
M = D['M']
agree = dis = 0
for r in res:
    gi = r['gi']
    if gi is None:
        continue
    j = gi + 80
    if not 0 <= j < len(tbl):
        continue
    if 12353 <= ord(tbl[j]) < 12544:
        continue
    sid = sym2id.get(r['code'])
    if sid is None or sid >= len(M):
        continue
    sa = chars[M[sid]] if 0 <= M[sid] < len(chars) else '?'
    if sa == '〓':
        continue
    if sa == r['top'][0][0]:
        agree += 1
    else:
        dis += 1
print('SA vs TM: agree=%d dis=%d  (TM with SA agree rate %.1f%%)' % (agree, dis, 100.0 * agree / max(1, agree + dis)))
