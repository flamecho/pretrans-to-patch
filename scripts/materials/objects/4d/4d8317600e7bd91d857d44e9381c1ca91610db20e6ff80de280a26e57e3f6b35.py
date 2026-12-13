raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, re
import UnityPy
env = UnityPy.load(_ptp_config.value('input_d49393ef10'))
want = set((int(x) for x in sys.argv[1:])) if len(sys.argv) > 1 else None

def describe(v, path, out, depth=0, seen=None):
    if seen is None:
        seen = set()
    if depth > 5:
        return
    if isinstance(v, str):
        out.append('%s %r' % (path, v))
        return
    if isinstance(v, (int, float, bool)) or v is None:
        out.append('%s = %r' % (path, v))
        return
    if isinstance(v, bytes):
        out.append('%s = <bytes %d>' % (path, len(v)))
        return
    if isinstance(v, (list, tuple)):
        out.append('%s : list(%d)' % (path, len(v)))
        for i, x in enumerate(v[:3]):
            describe(x, path + '[%d]' % i, out, depth + 1, seen)
        return
    t = type(v).__name__
    if 'PPtr' in t:
        return
    if id(v) in seen:
        return
    seen.add(id(v))
    out.append('%s : %s' % (path, t))
    for a in dir(v):
        if a.startswith('_') or a in ('assets_file', 'object_reader', 'set_object_reader', 'save', 'm_GameObject'):
            continue
        try:
            x = getattr(v, a)
        except Exception:
            continue
        if callable(x):
            continue
        describe(x, path + '.' + a, out, depth + 1, seen)
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    try:
        d = o.read()
        pid = o.path_id
    except Exception:
        continue
    if want and pid not in want:
        continue
    try:
        sp = d.m_Script
        cls = sp.m_PathID
    except Exception:
        cls = '?'
    out = []
    describe(d, '', out)
    print('===== pathid=%d  script=%s' % (pid, cls))
    for line in out[:120]:
        print('  ' + line)
