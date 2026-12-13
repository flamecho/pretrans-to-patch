raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections, re
TEXTOPS = {221708, 221804, 221788}
mid = []
end = []
both = []
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    for o, ic, op, np_, ln, ps in lib.walk(d):
        if op not in TEXTOPS or ln <= 28:
            continue
        t = lib.rec(d, ps[0]) or ''
        for m in re.finditer('[\\u2461-\\u2463]', t):
            rest = t[m.end():]
            if rest.strip('\u3000 ') == '':
                end.append((t, m.group()))
            else:
                mid.append((t, m.group()))
print('end', len(end), 'mid', len(mid))
print('--- mid samples')
for x in mid[:15]:
    print(repr(x))
print('--- end samples')
for x in end[:6]:
    print(repr(x))
