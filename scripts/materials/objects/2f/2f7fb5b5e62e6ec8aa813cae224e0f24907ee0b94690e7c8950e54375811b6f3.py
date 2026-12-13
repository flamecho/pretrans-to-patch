"""D 组：列出 bundle 内最大对象 + 检测 UTF-8 日文密度，定位正文载体。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
import collections
import UnityPy
env = UnityPy.load(sys.argv[1])
rows = []
for o in env.objects:
    try:
        raw = o.get_raw_data()
    except Exception:
        continue
    if not raw:
        continue
    jp = 0
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if 227 <= b <= 233:
            jp += 1
        i += 1
    rows.append((len(raw), jp, o.type.name, o.path_id))
rows.sort(reverse=True)
print('== top by size ==')
for ln, jp, t, pid in rows[:15]:
    print('%-16s pid=%-10d %10d jp=%6d' % (t, pid, ln, jp))
print('== top by jp count ==')
for ln, jp, t, pid in sorted(rows, key=lambda r: -r[1])[:15]:
    print('%-16s pid=%-10d %10d jp=%6d' % (t, pid, ln, jp))
c = collections.Counter((t for _, _, t, _ in rows))
print(c.most_common(8))
