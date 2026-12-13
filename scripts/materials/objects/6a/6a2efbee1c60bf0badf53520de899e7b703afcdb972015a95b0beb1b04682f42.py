raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os
import UnityPy
assets = sys.argv[1]
outdir = sys.argv[2] if len(sys.argv) > 2 else None
env = UnityPy.load(assets)
rows = []
for o in env.objects:
    if o.type.name != 'TextAsset':
        continue
    d = o.read()
    nm = getattr(d, 'm_Name', None) or getattr(d, 'name', '')
    raw = d.m_Script
    if isinstance(raw, str):
        raw = raw.encode('utf-8', 'surrogateescape')
    else:
        raw = bytes(raw)
    rows.append((nm, raw))
rows.sort(key=lambda x: x[0])
print('TextAsset count:', len(rows))
for nm, raw in rows:
    head = raw[:16]
    kind = 'txt' if all((32 <= b < 127 or b in (9, 10, 13) or b >= 128 for b in raw[:64])) else 'bin'
    print('%-60s %9d  %s  %s' % (nm, len(raw), kind, head.hex()))
if outdir:
    os.makedirs(outdir, exist_ok=True)
    for nm, raw in rows:
        safe = nm.replace('/', '__').replace('\\', '__')
        with open(os.path.join(outdir, safe), 'wb') as f:
            f.write(raw)
    print('dumped', len(rows), '->', outdir)
