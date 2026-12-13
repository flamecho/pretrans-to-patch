"""Read native font and component geometry without changing source resources."""
from pathlib import Path
import collections, json, struct, sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from font_preview import read_font, aligned_string
import UnityPy
OUT = ROOT / 'font_layout'
DATA = ROOT / 'romfs_v102/Data'

def resolve(ptr):
    if not ptr:
        return None
    return ptr.deref_parse_as_object()

def rect_for(go):
    for c in go.m_Component:
        ptr = c[1] if isinstance(c, tuple) else c.component
        obj = ptr.deref()
        if obj.type.name == 'RectTransform':
            return obj.read_typetree()
    return None

def inspect():
    OUT.mkdir(exist_ok=True)
    fonts = []
    components = []
    layouts = []
    for file in ('resources.assets', 'level1', 'sharedassets1.assets', 'globalgamemanagers.assets'):
        env = UnityPy.load(str(DATA / file))
        for o in env.objects:
            if o.type.name != 'MonoBehaviour':
                continue
            h = o.parse_monobehaviour_head()
            if not h.m_Script:
                continue
            cls = h.m_Script.deref_parse_as_object().m_ClassName
            b = o.get_raw_data()
            if cls == 'TMP_FontAsset':
                f = read_font(o)
                f['chars'] = {c: x for c, x in f['chars'].items()}
                fonts.append(f)
                continue
            if cls == 'TextMeshProUGUI':
                text, q = aligned_string(b, 88)
                go = h.m_GameObject.deref_parse_as_object()
                r = rect_for(go)
                tail = [dict(off=q + i, u=struct.unpack_from('<I', b, q + i)[0], f=struct.unpack_from('<f', b, q + i)[0]) for i in range(184, min(len(b) - q, 380), 4)]
                fid, pid, mid, mpid = struct.unpack_from('<iqiq', b, q + 4)
                size, base, weight, auto, lo, hi = struct.unpack_from('<ffIIff', b, q + 192)
                components.append(dict(file=file, pid=o.path_id, object=go.m_Name, text=text, font_file=fid, font=pid, material_file=mid, material=mpid, size=size, base=base, weight=weight, auto=auto, min=lo, max=hi, rect=r, tail=tail, raw_hex=b.hex()))
                continue
            if 'MessageWindow' in cls or 'Selection' in cls or 'TextMesh' in cls or ('Font' in cls):
                go = resolve(h.m_GameObject)
                layouts.append(dict(file=file, pid=o.path_id, component=cls, object=getattr(go, 'm_Name', ''), raw_hex=b.hex()))
    report = dict(fonts=fonts, components=components, layouts=layouts)
    (OUT / 'inventory.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=True), encoding='utf8')
    print('fonts', len(fonts), 'TMP', len(components), 'layouts', len(layouts))
    print('consumers', collections.Counter(((x['font'], x['material']) for x in components)))
    for c in components:
        if c['object'] in ('MessageText', 'NameText') or any((t in c['object'] for t in ('Selection', 'Select', 'Choice'))):
            r = c['rect']
            print(c['file'], c['pid'], c['object'], c['size'], r)
    for f in fonts:
        o = next((x for x in UnityPy.load(str(DATA / 'resources.assets')).objects if x.path_id == f['id']))
        print('font', f['id'], f['name'], len(f['chars']), len(o.get_raw_data()), f['mode'], f['face'])
if __name__ == '__main__':
    inspect()
