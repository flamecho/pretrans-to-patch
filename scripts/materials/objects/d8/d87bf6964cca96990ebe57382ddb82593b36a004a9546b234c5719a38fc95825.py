raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, re, collections
import UnityPy
assets = _ptp_config.value('input_733e36dcac')
env = UnityPy.load(assets)
jp = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
types = collections.Counter()
hits = []

def walk(o, path, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            walk(v, path + '/' + str(k), acc)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, path + '/[]', acc)
    elif isinstance(o, str):
        if jp.search(o):
            acc.append((path, o))
n = 0
for obj in env.objects:
    if obj.type.name != 'MonoBehaviour':
        continue
    n += 1
    try:
        tt = obj.read_typetree()
    except Exception as e:
        types['ERR'] += 1
        continue
    sc = tt.get('m_Script') if isinstance(tt, dict) else None
    acc = []
    walk(tt, '', acc)
    if acc:
        hits.append((obj.path_id, acc))
print('monobehaviours:', n, 'with-jp:', len(hits), dict(types))
with open(_ptp_config.value('input_5c091d615a'), 'w', encoding='utf-8') as f:
    for pid, acc in hits[:400]:
        f.write('### pathid=%s\n' % pid)
        seen = set()
        for p, s in acc:
            if s in seen:
                continue
            seen.add(s)
            f.write('  %-40s %r\n' % (p[:40], s))
print('written')
