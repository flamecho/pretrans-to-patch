"""假设: gap = 22 + [7 位值...] + 奇数字节(低 bit=1) 终止。
 每字节 v: 若 v&1==1 -> 终止(且 v 本身可能含数据: 高7位?);
            否则数据 = v>>1。
检验 value -> kana 的一致性。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, collections
data = json.load(open('gap22.json'))

def parse(bs):
    """bs 去掉首字节 22, 返回 (values, term)"""
    vals = []
    i = 1
    while i < len(bs):
        b = bs[i]
        if b & 1 == 1:
            return (vals, b)
        vals.append(b >> 1)
        i += 1
    return (vals, None)
pair = collections.defaultdict(collections.Counter)
bad = 0
for d in data:
    bs = bytes.fromhex(d['g'])
    if not bs or bs[0] != 34:
        continue
    vals, term = parse(bs)
    fill = d['fill']
    if len(vals) != len(fill):
        bad += 1
        continue
    for v, ch in zip(vals, fill):
        pair[v][ch] += 1
print('解析: 匹配 %d, 不匹配 %d' % (len(data) - bad, bad))
print()
print('value -> kana 映射 (按支持度):')
rows = []
for v, c in pair.items():
    tot = sum(c.values())
    top = c.most_common(1)[0]
    rows.append((top[1] / tot, tot, v, top[0], c.most_common(4)))
rows.sort(reverse=True)
shown = 0
for cons, tot, v, topch, ms in rows:
    if tot < 3:
        continue
    print('  %3d (0x%02x): n=%-4d cons=%.2f  %s' % (v, v, tot, cons, ' '.join(('%s:%d' % (a, b) for a, b in ms))))
    shown += 1
    if shown > 50:
        break
allc = [r[0] for r in rows if r[1] >= 3]
print()
print('平均一致性 (n>=3): %.3f, 覆盖值数 %d' % (sum(allc) / len(allc) if allc else 0, len(allc)))
