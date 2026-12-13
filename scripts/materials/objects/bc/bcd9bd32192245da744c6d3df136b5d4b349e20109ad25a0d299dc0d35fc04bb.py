raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, collections
import UnityPy
env = UnityPy.load(_ptp_config.value('input_f5072fc8d3'))

def utf8_runs(b, minlen=2):
    out = []
    for m in re.finditer(b'(?:[\\x20-\\x7e]|[\\xe3\\xe2][\\x80-\\xbf][\\x80-\\xbf]|[\\xe4-\\xe9][\\x80-\\xbf]{2}|[\\xef][\\xbd-\\xbe][\\x80-\\xbf]){2,}', b):
        try:
            s = m.group().decode('utf-8')
        except Exception:
            continue
        out.append(s)
    return out
jp = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
res = collections.Counter()
for obj in env.objects:
    if obj.type.name != 'MonoBehaviour':
        continue
    try:
        raw = obj.get_raw_data()
    except Exception:
        continue
    for s in utf8_runs(raw):
        if jp.search(s):
            res[s] += 1
print('distinct jp strings in MonoBehaviours:', len(res))
items = sorted(res.items(), key=lambda x: -x[1])
with open(_ptp_config.value('input_26b37d3516'), 'w', encoding='utf-8') as f:
    for s, c in items:
        f.write('%5d  %r\n' % (c, s))
for s, c in items[:80]:
    print('%5d %r' % (c, s))
