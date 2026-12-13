raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, glob, os, collections, re

def walk(d):
    u = lambda o: struct.unpack_from('<I', d, o)[0]
    i = d.find(b'CODE_START_')
    if i < 0:
        return []
    o = i + 12
    out = []
    while o + 16 <= len(d):
        ic, op, np_, ln = (u(o), u(o + 4), u(o + 8), u(o + 12))
        if ln < 16 or o + ln > len(d) or np_ > 16:
            break
        out.append((o, ic, op, np_, ln, tuple((u(o + 16 + 12 * j) for j in range(np_)))))
        o += ln
    return (out, o)
jp = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
stat = collections.Counter()
jpstat = collections.Counter()
maxlen = collections.defaultdict(int)
files = sorted(glob.glob('story/SCRIPT/*.DAT'))
print('files', len(files))
endok = 0
for f in files[:20]:
    d = open(f, 'rb').read()
    r = walk(d)
    if not r:
        continue
    ins, end = r
    endok += 1
    for o, ic, op, np_, ln, ps in ins:
        stat[ic, op, np_] += 1
        for p in ps:
            if 32 <= p < len(d) - 16:
                L = struct.unpack_from('<I', d, p + 12)[0]
                if L < 1024 and p + 16 + L <= len(d):
                    try:
                        t = d[p + 16:p + 16 + L].decode('cp932')
                    except:
                        continue
                    if jp.search(t):
                        jpstat[ic, op, np_] += 1
                        maxlen[ic, op, np_] = max(maxlen[ic, op, np_], len(t))
print('endok', endok)
print('--- jp-carrying ops ---')
for k, v in jpstat.most_common(12):
    print(k, v, 'maxlen', maxlen[k])
print('--- top ops ---')
for k, v in stat.most_common(20):
    print(k, v)
