"""用高置信样本 (n>=3 且填充唯一) 求解 22-payload 编码。
打印每个样本的: 字节, 二进制, 已知 kana 及其 SJIS 与 0x3041 偏移。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, collections
data = json.load(open('gap22.json'))
bygap = collections.defaultdict(collections.Counter)
for d in data:
    bygap[d['g']][d['fill']] += 1
reliable = []
for g, c in bygap.items():
    if sum(c.values()) >= 3 and len(c) == 1:
        reliable.append((g, list(c)[0], sum(c.values())))
print('高置信样本:', len(reliable))
print()
print('%-16s %-8s %s' % ('gap', 'fill', 'bytes(hi7 列表)'))
for g, fill, n in sorted(reliable, key=lambda x: -x[2]):
    bs = bytes.fromhex(g)
    pl = bs[1:]
    hi = [b >> 1 for b in pl]
    lo = [b & 1 for b in pl]
    idx = [ord(ch) - 12353 if 12353 <= ord(ch) <= 12353 + 86 else ord(ch) for ch in fill]
    print('  %-14s %-6s n=%-3d  payload=%s  hi7=%s lo=%s kana_idx=%s' % (g, fill, n, ' '.join(('%02x' % b for b in pl)), hi, lo, idx))
