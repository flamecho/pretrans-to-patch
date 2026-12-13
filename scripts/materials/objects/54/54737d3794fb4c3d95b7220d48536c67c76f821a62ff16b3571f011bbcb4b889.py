"""v4：保留旧规则消息 + 补充其它头部形式中不重叠、且码集高度匹配的文本。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, os, json, collections

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239
old = json.load(open(_ptp_config.value('input_972d3aa3d2'), encoding='utf-8'))
CODESET = set()
for m in old:
    for c in m:
        if c != '0a':
            CODESET.add(c)

def parse_from(d, p, limit=800):
    n = len(d)
    cur = []
    while p < n and len(cur) < limit:
        b = d[p]
        if is_lead(b) and p + 1 < n:
            cur.append('%02x%02x' % (b, d[p + 1]))
            p += 2
        elif b == 10:
            if p + 2 < n and d[p + 1] == 0 and (d[p + 2] == 0):
                return (cur, p + 3)
            cur.append('0a')
            p += 1
        else:
            return (None, None)
    return (None, None)
files = sorted(glob.glob(_ptp_config.value('input_f0e0025756')))
allmsgs = []
nold = 0
nnew = 0
kinds = collections.Counter()
for fn in files:
    d = open(fn, 'rb').read()
    n = len(d)
    oldlist = []
    i = 0
    while i < n - 2:
        if d[i + 1] == 254 and d[i] <= 15 and (d[i + 2] in (0, 2)):
            cur, end = parse_from(d, i + 3)
            if cur:
                oldlist.append((i, end, cur))
                i = end
            else:
                i += 1
        else:
            i += 1
    occupied = [(s, e) for s, e, _ in oldlist]
    newlist = []
    for i in range(n - 4):
        if d[i + 1] == 254 and d[i] <= 15 and (d[i + 2] not in (0, 2)):
            for skip in range(0, 6):
                s = i + 3 + skip
                cur, end = parse_from(d, s)
                if not cur:
                    continue
                codes = [c for c in cur if c != '0a']
                if not codes:
                    continue
                inset = sum((1 for c in codes if c in CODESET)) / len(codes)
                if inset < 0.95:
                    continue
                if any((not (end <= a or s >= b) for a, b in occupied)):
                    continue
                if any((not (end <= a or s >= b) for a, b, _ in newlist)):
                    continue
                newlist.append((s, end, cur))
                kinds[d[i + 2]] += 1
                break
    merged = sorted(oldlist + newlist, key=lambda x: x[0])
    allmsgs.extend((cur for _, _, cur in merged))
    nold += len(oldlist)
    nnew += len(newlist)
print('old', nold, 'new', nnew, 'total', len(allmsgs))
print('new header cmds:', dict(kinds))
json.dump(allmsgs, open(_ptp_config.value('input_9e758e4318'), 'w'))
for c in ['8124', '8e13']:
    pass
