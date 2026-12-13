raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, collections
import UnityPy
jp = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
env = UnityPy.load(_ptp_config.value('input_aacab81dc1'))
script_cls = {}
for o in env.objects:
    if o.type.name == 'MonoScript':
        try:
            d = o.read()
            script_cls[o.path_id] = (d.m_Namespace or '') + ('.' if d.m_Namespace else '') + (d.m_ClassName or '')
        except Exception:
            pass
SKIP = {'assets_file', 'object_reader', 'set_object_reader', 'save', '_abc_impl', 'm_GameObject'}

def walk(v, path, acc, seen, depth):
    if depth > 6:
        return
    if isinstance(v, str):
        if jp.search(v):
            acc.append((path, v))
        return
    if isinstance(v, (int, float, bytes, bytearray)) or v is None:
        return
    if isinstance(v, (list, tuple)):
        for i, x in enumerate(v):
            walk(x, path + '[%d]' % i, acc, seen, depth + 1)
        return
    if isinstance(v, dict):
        for k, x in v.items():
            walk(x, path + '.' + str(k), acc, seen, depth + 1)
        return
    t = type(v).__name__
    if 'PPtr' in t or 'BaseObject' in t or t in ('MonoScript',):
        return
    if id(v) in seen:
        return
    seen.add(id(v))
    for a in dir(v):
        if a.startswith('_') or a in SKIP:
            continue
        try:
            x = getattr(v, a)
        except Exception:
            continue
        if callable(x):
            continue
        walk(x, path + '.' + a, acc, seen, depth + 1)
per = collections.defaultdict(list)
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    try:
        d = o.read()
    except Exception:
        continue
    cls = '?'
    try:
        sp = d.m_Script
        if sp is not None:
            cls = script_cls.get(sp.m_PathID, 'pid%d' % sp.m_PathID)
    except Exception:
        pass
    acc = []
    walk(d, '', acc, set(), 0)
    acc = [(p, s) for p, s in acc if not p.endswith('.m_Name')]
    if acc:
        per[cls].append((o.path_id, acc))
tot = sum((len(v) for v in per.values()))
print('MB with jp text objects:', tot, 'classes:', len(per))
for cls, lst in sorted(per.items(), key=lambda kv: -len(kv[1]))[:30]:
    n = sum((len(a) for _, a in lst))
    print('%-55s objs=%-5d strings=%d' % (cls, len(lst), n))
with open(_ptp_config.value('input_84a64ad993'), 'w', encoding='utf-8') as f:
    for cls, lst in sorted(per.items(), key=lambda kv: -len(kv[1])):
        f.write('########## %s  objs=%d\n' % (cls, len(lst)))
        for pid, acc in lst[:5]:
            f.write('--- pathid=%s\n' % pid)
            for p, s in acc[:60]:
                f.write('   %-45s %r\n' % (p[:45], s[:130]))
print('written')
