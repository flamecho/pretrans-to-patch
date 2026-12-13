raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
p = Path(_ptp_config.value('input_435843a435'))
e = UnityPy.load(str(p))
obj = {o.path_id: o for o in e.objects}
consumers = {}
for o in e.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    try:
        t = o.read_typetree()
    except:
        continue
    if 'm_fontAsset' in t:
        consumers[o.path_id] = t
for o in e.objects:
    if o.type.name != 'GameObject':
        continue
    try:
        t = o.read_typetree()
    except:
        continue
    comps = []
    for c in t.get('m_Component', []):
        pp = c.get('component', {})
        pid = pp.get('m_PathID')
        if pid in consumers:
            comps.append((pid, consumers[pid]))
    for pid, t2 in comps:
        print('GO', t.get('m_Name'), 'COMP', pid, 'size', t2.get('m_fontSize'), 'text', repr(t2.get('m_text', '')[:100]), 'font', t2.get('m_fontAsset'))
