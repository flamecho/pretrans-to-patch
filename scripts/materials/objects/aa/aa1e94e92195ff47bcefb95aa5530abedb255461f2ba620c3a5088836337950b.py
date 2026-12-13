raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections, re, unicodedata
cnt = collections.Counter()
ctx = collections.defaultdict(collections.Counter)
TEXTOPS = {221708, 221804, 221788}
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    for o, ic, op, np_, ln, ps in lib.walk(d):
        if op not in TEXTOPS or ln <= 28:
            continue
        t = lib.rec(d, ps[0]) or ''
        for i, ch in enumerate(t):
            cp = ord(ch)
            if cp < 32:
                continue
            if 12352 <= cp <= 12543 or 19968 <= cp <= 40959 or 12288 <= cp <= 12351 or (cp in (65281, 65311, 65288, 65289, 65374)):
                continue
            if cp in (12289, 12290, 12300, 12301, 12302, 12303, 12539, 12304, 12305, 12540):
                continue
            cnt[ch] += 1
            ctx[ch][t[max(0, i - 4):i + 5]] += 1
print(len(cnt))
for c, n in cnt.most_common(60):
    print('U+%04X %s x%-5d %s' % (ord(c), c, n, list(ctx[c].items())[:3]))
