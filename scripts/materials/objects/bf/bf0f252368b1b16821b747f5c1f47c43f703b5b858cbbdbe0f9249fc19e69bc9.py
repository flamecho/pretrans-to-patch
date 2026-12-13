"""稳健消息提取：任意 [style][FE][cmd] 头部 + 参数跳过 + 码集校验。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, os, json, collections

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239
old = json.load(open(_ptp_config.value('input_fd78b1a4df'), encoding='utf-8'))
CODESET = set()
for m in old:
    for c in m:
        if c != '0a':
            CODESET.add(c)
print('codeset', len(CODESET))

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
files = sorted(glob.glob(_ptp_config.value('input_65ba9d9c6f')))
cands = []
for fn in files:
    d = open(fn, 'rb').read()
    n = len(d)
    for i in range(n - 4):
        if d[i + 1] == 254 and d[i] <= 15:
            for skip in range(0, 5):
                s = i + 3 + skip
                cur, end = parse_from(d, s)
                if cur is None or not cur:
                    continue
                codes = [c for c in cur if c != '0a']
                if not codes:
                    continue
                inset = sum((1 for c in codes if c in CODESET)) / len(codes)
                if inset >= 0.9:
                    cands.append((i, s, end, inset, len(codes), cur, os.path.basename(fn)))
print('candidates', len(cands))
cands.sort(key=lambda x: (x[0], x[2]))
chosen = []
lastend = -1
lastfile = None
for c in cands:
    if c[6] != lastfile:
        lastend = -1
        lastfile = c[6]
    if c[1] >= lastend:
        chosen.append(c)
        lastend = c[2]
print('chosen', len(chosen))
oldkeys = set(('\x01'.join(m) for m in old))
newmsgs = [c[5] for c in chosen]
newkeys = set(('\x01'.join(m) for m in newmsgs))
extra = [c for c in chosen if '\x01'.join(c[5]) not in oldkeys]
print('extra vs old', len(extra))
kindcnt = collections.Counter()
for c in chosen:
    d = None
    print('', end='')
json.dump([c[5] for c in chosen], open(_ptp_config.value('input_812ab0b580'), 'w'))
for c in extra[:12]:
    print(' ', c[6], c[4], ''.join(c[5]))
