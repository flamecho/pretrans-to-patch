raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections, re
pat = re.compile('[\\u2460-\\u24ff\\u2160-\\u2183\\u3220-\\u32ff]')
ctx = collections.defaultdict(collections.Counter)
cnt = collections.Counter()
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    ins = lib.walk(d)
    for o, ic, op, np_, ln, ps in ins:
        if op not in (221708, 221804, 221788) or ln <= 28:
            continue
        t = lib.rec(d, ps[0]) or ''
        for m in pat.finditer(t):
            c = m.group()
            cnt[c] += 1
            ctx[c][t[max(0, m.start() - 3):m.start() + 4]] += 1
for c, n in cnt.most_common(40):
    print('%s U+%04X x%d' % (c, ord(c), n), list(ctx[c].items())[:5])
