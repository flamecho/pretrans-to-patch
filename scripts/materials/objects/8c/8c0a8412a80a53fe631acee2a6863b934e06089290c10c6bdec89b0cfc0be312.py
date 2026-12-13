"""把 UNION.CPK 里的 STCM 解到 project-bakudanhandan/stcm/ 缓存。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
from cpk import CPK
src = sys.argv[1]
dst = sys.argv[2]
os.makedirs(dst, exist_ok=True)
c = CPK(src)
ents = sorted([e for e in c.entries if e['name'] and e['name'].isdigit()], key=lambda e: int(e['name']))
n = 0
for e in ents:
    p = os.path.join(dst, e['name'] + '.bin')
    if os.path.exists(p):
        continue
    d = c.raw(e)
    if d[:4] == b'STCM':
        open(p, 'wb').write(d)
        n += 1
print('dumped', n, 'entries', len(ents), flush=True)
