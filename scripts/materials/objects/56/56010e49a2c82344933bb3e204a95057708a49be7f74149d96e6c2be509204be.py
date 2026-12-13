raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, re, collections, os
import UnityPy
jp = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')

def utf8_runs(b):
    out = []
    for m in re.finditer(b'(?:[\\x20-\\x7e]|[\\xe3\\xe2][\\x80-\\xbf][\\x80-\\xbf]|[\\xe4-\\xe9][\\x80-\\xbf]{2}|[\\xef][\\xbd-\\xbe][\\x80-\\xbf]){2,}', b):
        try:
            out.append(m.group().decode('utf-8'))
        except Exception:
            pass
    return out
path = sys.argv[1]
outdir = sys.argv[2] if len(sys.argv) > 2 else None
env = UnityPy.load(path)
types = collections.Counter()
tas = []
mb_jp = collections.Counter()
go_jp = collections.Counter()
for o in env.objects:
    types[o.type.name] += 1
    if o.type.name == 'TextAsset':
        d = o.read()
        nm = getattr(d, 'm_Name', None) or getattr(d, 'name', '')
        raw = d.m_Script
        raw = raw.encode('utf-8', 'surrogateescape') if isinstance(raw, str) else bytes(raw)
        tas.append((nm, raw))
    elif o.type.name == 'MonoBehaviour':
        try:
            raw = o.get_raw_data()
        except Exception:
            continue
        for s in utf8_runs(raw):
            if jp.search(s):
                mb_jp[s] += 1
    elif o.type.name in ('GameObject',):
        try:
            d = o.read()
            nm = getattr(d, 'm_Name', getattr(d, 'name', ''))
        except Exception:
            continue
        if nm and jp.search(nm):
            go_jp[nm] += 1
print('===', os.path.basename(path))
print('types:', dict(types))
print('TextAssets:', len(tas))
for nm, raw in sorted(tas)[:60]:
    print('   TA %-40s %8d' % (nm, len(raw)))
print('MonoBehaviour jp strings:', len(mb_jp))
for s, c in mb_jp.most_common(40):
    print('   MB %5d %r' % (c, s[:90]))
print('GameObject jp names:', len(go_jp))
for s, c in go_jp.most_common(30):
    print('   GO %5d %r' % (c, s))
if outdir and tas:
    os.makedirs(outdir, exist_ok=True)
    for nm, raw in tas:
        with open(os.path.join(outdir, nm.replace('/', '__')), 'wb') as f:
            f.write(raw)
    print('dumped TAs ->', outdir)
