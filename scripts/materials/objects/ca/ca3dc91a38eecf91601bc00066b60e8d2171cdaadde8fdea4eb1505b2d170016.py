"""测量漂移：对汉字区每个 gi，取 SA 近似解字符，求它在「SJIS 稠密序」中的下标 j，
考察 d = j - gi 随 gi 的变化。若字库是 SJIS 序的删减切片，d 应分段常数（单调不减）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, json, numpy as np
W = _ptp_config.value('input_a68c60548d')
D = pickle.load(open(W + 'map_bestM7.pkl', 'rb'))
sym2id, chars, M = (D['sym2id'], D['chars'], D['M'])
print('chars', len(chars), 'M', len(M), 'sym2id', len(sym2id))
seq = []
for lead in range(129, 256):
    if 160 <= lead <= 223:
        continue
    if lead in (253, 254, 255):
        continue
    for trail in list(range(64, 127)) + list(range(128, 253)):
        try:
            ch = bytes([lead, trail]).decode('cp932')
            if len(ch) == 1:
                seq.append(ch)
        except Exception:
            pass
pos = {}
for k, c in enumerate(seq):
    pos.setdefault(c, k)
print('seq', len(seq))
print('chars[0..20]', ''.join(chars[:20]))
print('same list?', chars[:len(seq)] == seq if len(chars) >= len(seq) else 'len differ')
msgs = json.load(open(W + 'full_msgs_v4.json', encoding='utf-8'))
cnt = {}
for m in msgs:
    for c in m:
        cnt[c] = cnt.get(c, 0) + 1
rows = []
for code, sid in sym2id.items():
    v = int(code, 16)
    lead = v >> 8
    gi = (lead - 129) * 256 + (v & 255)
    if gi < 380:
        continue
    if sid >= len(M):
        continue
    ch = chars[M[sid]] if 0 <= M[sid] < len(chars) else None
    if ch is None or ch not in pos:
        continue
    rows.append((gi, pos[ch], ch, cnt.get(code, 0)))
rows.sort()
print('kanji-region rows', len(rows))
print('\n gi     n   SA字  j     d=j-gi  | 每 64 个 gi 一箱的 d 中位数')
import statistics
for k in range(0, len(rows), 12):
    grp = rows[k:k + 12]
    ds = [j - g for g, j, _, _ in grp]
    print('%5d %4d  %s %5d %6d' % (grp[0][0], len(grp), ''.join((c for _, _, c, _ in grp[:8])), grp[0][1], statistics.median(ds)))
