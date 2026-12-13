raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, collections, sys, struct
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
env = UnityPy.load(path)
scripts = {}
for o in env.objects:
    if o.type.name == 'MonoScript':
        try:
            d = o.read()
            scripts[o.path_id] = (getattr(d, 'm_Namespace', '') or '') + '.' + (getattr(d, 'm_ClassName', '') or '')
        except Exception:
            pass
print('monoscripts:', len(scripts))

def get_script_pathid(o):
    raw = o.get_raw_data()
    if len(raw) < 24:
        return None
    return struct.unpack_from('<q', raw, 16)[0]
per = collections.defaultdict(collections.Counter)
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    pid = get_script_pathid(o)
    cls = scripts.get(pid, 'unknown(%s)' % pid)
    raw = o.get_raw_data()
    for s in utf8_runs(raw):
        if jp.search(s):
            per[cls][s] += 1
print('classes with jp text:', len(per))
order = sorted(per.items(), key=lambda kv: -sum(kv[1].values()))
for cls, c in order[:25]:
    print('%-55s total=%-6d distinct=%d' % (cls, sum(c.values()), len(c)))
with open(_ptp_config.value('input_e7ae435ff6'), 'w', encoding='utf-8') as f:
    for cls, c in order:
        f.write('##### %s  total=%d distinct=%d\n' % (cls, sum(c.values()), len(c)))
        for s, n in c.most_common():
            f.write('%6d  %r\n' % (n, s))
print('written')
