raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json, struct, sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from font_preview import aligned_string
import UnityPy
DATA = ROOT / 'romfs_v102/Data'
env = UnityPy.load(str(DATA / 'resources.assets'))
obs = {o.path_id: o for o in env.objects}
for i in (23, 29, 30, 31, 32, 33, 34):
    o = obs[i]
    t = o.read_typetree()
    print('TEXTURE', i, {k: v for k, v in t.items() if k not in ('image data', 'm_ImageData')})
for i in range(61, 72):
    if i not in obs:
        continue
    o = obs[i]
    if o.type.name == 'Font':
        print('FONT SOURCE', i, o.read().m_Name, len(o.read().m_FontData))
        continue
    if i in (66, 68, 70):
        b = o.get_raw_data()
        for q in range(28, min(len(b), 440), 4):
            n = struct.unpack_from('<I', b, q)[0]
            if n <= 100 and q + 4 + n <= len(b):
                try:
                    s = b[q + 4:q + 4 + n].decode('utf8')
                except:
                    continue
                if s and all((x.isprintable() for x in s)):
                    print('S', i, q, repr(s))
        print('FONT RAW', i, b[:440].hex(), b[-200:].hex())
inv = json.loads((ROOT / 'font_layout/inventory.json').read_text(encoding='utf8'))
for pid in (1557, 1579, 1565, 1631, 4340):
    c = next((x for x in inv['components'] if x['pid'] == pid))
    print('TAIL', pid, c['tail'])
    env2 = UnityPy.load(str(DATA / c['file']))
    o = next((x for x in env2.objects if x.path_id == pid))
    go = o.parse_monobehaviour_head().m_GameObject.deref_parse_as_object()
    for step in range(9):
        print('PARENT', pid, go.m_Name)
        ps = [x.component if hasattr(x, 'component') else x[1] for x in go.m_Component]
        transform = next((x.deref() for x in ps if x.deref().type.name == 'RectTransform'), None)
        if transform is None:
            break
        t = transform.read_typetree()
        print(t)
        parent = transform.read().m_Father
        if not parent:
            break
        go = parent.deref_parse_as_object().m_GameObject.deref_parse_as_object()
