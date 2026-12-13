"""假设: gap = 22 + [kana bytes...] + [终止/杂项字节], 每 payload 字节 = 1 假名。
检验: 对每个字节位置（第1个/第2个...），统计其对应的 fill 字符一致性。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, collections
data = json.load(open('gap22.json'))
samp = []
for d in data:
    bs = bytes.fromhex(d['g'])
    if len(bs) >= 3:
        samp.append((bs[1:], d['fill']))
print('样本:', len(samp))
for drop_tail in (0, 1):
    print('\n--- 假设末尾 %d 字节为杂项 ---' % drop_tail)
    for i in range(4):
        c = collections.Counter()
        for pl, fill in samp:
            if drop_tail:
                pl2 = pl[:-drop_tail] if drop_tail else pl
            else:
                pl2 = pl
            if i < len(pl2) and i < len(fill):
                c[pl2[i], fill[i]] += 1
        byb = collections.defaultdict(collections.Counter)
        for (b, ch), n in c.items():
            byb[b][ch] += n
        cons = [max(v.values()) / sum(v.values()) for v in byb.values() if sum(v.values()) >= 3]
        print('  位置%d: 字节数=%d 平均一致性=%.3f' % (i, len(byb), sum(cons) / len(cons) if cons else 0))
print('\n=== payload[0] -> fill[0] 映射 (n>=5) ===')
c = collections.defaultdict(collections.Counter)
for pl, fill in samp:
    if len(pl) >= 1 and len(fill) >= 1:
        c[pl[0]][fill[0]] += 1
for b in sorted(c):
    tot = sum(c[b].values())
    if tot >= 5:
        top = c[b].most_common(3)
        print('  %02x x%-4d %s' % (b, tot, ' '.join(('%s:%d' % (a, n) for a, n in top))))
