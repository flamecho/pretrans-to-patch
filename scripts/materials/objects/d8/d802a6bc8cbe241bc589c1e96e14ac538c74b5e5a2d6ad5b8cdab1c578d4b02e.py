"""多假说检验：汉字区的排列顺序到底遵循什么 key？用 Spearman 相关。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, json, math
import numpy as np
W = _ptp_config.value('input_67a7d9c120')
D = pickle.load(open(W + 'map_bestM7.pkl', 'rb'))
sym2id, chars, M = (D['sym2id'], D['chars'], D['M'])

def jis2sjis(ku, ten):
    if ku <= 62:
        lead = 129 + (ku - 1) // 2
    else:
        lead = 224 + (ku - 63) // 2
    trail = 63 + ten if ku % 2 == 1 and ten <= 63 else 64 + ten if ku % 2 == 1 else 158 + ten
    return bytes([lead, trail])
jis_map = {}
for ku in range(1, 95):
    for ten in range(1, 95):
        try:
            s = jis2sjis(ku, ten).decode('cp932')
        except Exception:
            continue
        if len(s) == 1:
            jis_map[s] = ku * 94 + ten
msgs = json.load(open(W + 'full_msgs_v4.json', encoding='utf-8'))
cnt = {}
for m in msgs:
    for c in m:
        cnt[c] = cnt.get(c, 0) + 1
rows = []
for code, sid in sym2id.items():
    v = int(code, 16)
    gi = ((v >> 8) - 129) * 256 + (v & 255)
    if gi < 380 or sid >= len(M):
        continue
    ch = chars[M[sid]]
    o = ord(ch)
    if not 19968 <= o <= 40959:
        continue
    rows.append((gi, ch, o, jis_map.get(ch, -1), cnt.get(code, 0)))
rows.sort()
print('kanji-only rows', len(rows))
bad = sum((1 for r in rows if r[3] < 0))
print('无 JIS 区点映射:', bad)

def spearman(a, b):

    def rank(x):
        order = sorted(range(len(x)), key=lambda i: x[i])
        r = [0] * len(x)
        for i, idx in enumerate(order):
            r[idx] = i
        return r
    ra, rb = (rank(a), rank(b))
    n = len(a)
    ma, mb = (sum(ra) / n, sum(rb) / n)
    num = sum(((ra[i] - ma) * (rb[i] - mb) for i in range(n)))
    den = math.sqrt(sum(((ra[i] - ma) ** 2 for i in range(n))) * sum(((rb[i] - mb) ** 2 for i in range(n))))
    return num / den if den else 0.0
gis = [r[0] for r in rows]
print('Spearman(gi, JIS区点)  = %.4f' % spearman(gis, [r[3] for r in rows]))
print('Spearman(gi, Unicode)  = %.4f' % spearman(gis, [r[2] for r in rows]))
print('Spearman(gi, -游戏频次) = %.4f' % spearman(gis, [-r[4] for r in rows]))
print()
print('前 40 个（gi 从小到大）：')
print(' '.join(('%d:%s(%d)' % (g, c, f) for g, c, o, j, f in rows[:40])))
