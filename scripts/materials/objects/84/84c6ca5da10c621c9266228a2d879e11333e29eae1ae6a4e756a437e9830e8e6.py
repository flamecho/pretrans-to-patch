raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections, re
TEXTOPS = {221708, 221804, 221788}
mid2 = []
mid3 = []
end2 = []
end3 = []
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    for o, ic, op, np_, ln, ps in lib.walk(d):
        if op not in TEXTOPS or ln <= 28:
            continue
        t = lib.rec(d, ps[0]) or ''
        for m in re.finditer('[②③]', t):
            rest = t[m.end():]
            rec = (t, ord(m.group()))
            (mid2 if rest.strip('\u3000 ') == '' and m.group() == '②' else end2).append(rec) if m.group() == '②' else (mid3 if rest.strip('\u3000 ') == '' else end3).append(rec)
print('② mid', len(mid2), '② end', len(end2), '③ mid', len(mid3), '③ end', len(end3))
print('--② mid')
[print(repr(x[0])) for x in mid2[:15]]
print('--③ mid')
[print(repr(x[0])) for x in mid3[:15]]
