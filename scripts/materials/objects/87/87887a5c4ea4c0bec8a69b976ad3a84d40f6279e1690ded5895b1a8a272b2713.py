"""检测: 同一 gap 字节串 是否总对应同一补齐文本? (确定性)"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, collections
data = json.load(open('gap22.json'))
bygap = collections.defaultdict(collections.Counter)
ex = collections.defaultdict(list)
for d in data:
    bygap[d['g']][d['fill']] += 1
    if len(ex[d['g']]) < 3:
        ex[d['g']].append((d['lb'][-5:], d['rb'][:5]))
multi = 0
cons = 0
for g, c in bygap.items():
    if sum(c.values()) >= 2:
        if len(c) == 1:
            cons += 1
        else:
            multi += 1
print('gap 重复出现且填充唯一: %d ; 填充有歧义: %d' % (cons, multi))
print()
print('=== 重复 gap 样例 ===')
n = 0
for g, c in sorted(bygap.items(), key=lambda x: -sum(x[1].values())):
    if sum(c.values()) >= 3:
        fills = ', '.join(('%s×%d' % (k, v) for k, v in c.most_common(4)))
        print('  %-14s n=%-3d %s   e.g. %s' % (g, sum(c.values()), fills, ex[g][0]))
        n += 1
        if n > 40:
            break
