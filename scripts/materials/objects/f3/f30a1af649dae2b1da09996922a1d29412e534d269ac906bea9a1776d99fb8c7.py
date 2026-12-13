raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections, re
pat = re.compile('[\\u2460-\\u24ff\\u2160-\\u2183\\u2170-\\u217f]')
cnt = collections.Counter()
ctx = collections.defaultdict(collections.Counter)

def feed(t):
    for m in pat.finditer(t):
        c = m.group()
        cnt[c] += 1
        ctx[c][t[max(0, m.start() - 6):m.start() + 7]] += 1
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    for o, ic, op, np_, ln, ps in lib.walk(d):
        for p in ps:
            t = lib.rec(d, p)
            if t and lib.JP.search(t):
                feed(t)
d = open('system/database/dbDictionary.gbin', 'rb').read()
s = d[1008:].decode('cp932', 'replace')
for part in s.split('\x00'):
    if part:
        feed(part)
for c, n in cnt.most_common(50):
    print('U+%04X %s x%-4d' % (ord(c), c, n), list(ctx[c].items())[:4])
