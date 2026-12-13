"""Resolve native text boxes and explicit window names."""
from pathlib import Path
import collections, json, struct, sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from font_preview import aligned_string
import UnityPy

def ptrs(go):
    return [x.component if hasattr(x, 'component') else x[1] for x in go.m_Component]

def rectangle(go):
    o = next((x.deref() for x in ptrs(go) if x.deref().type.name == 'RectTransform'), None)
    return o

def rect_dims(obj):
    r = obj.read()
    if r.m_AnchorMax.x == r.m_AnchorMin.x and r.m_AnchorMax.y == r.m_AnchorMin.y:
        return (r.m_SizeDelta.x, r.m_SizeDelta.y)
    if not r.m_Father:
        raise ValueError('No rect parent')
    p = r.m_Father.deref()
    w, h = rect_dims(p)
    return (w * (r.m_AnchorMax.x - r.m_AnchorMin.x) + r.m_SizeDelta.x, h * (r.m_AnchorMax.y - r.m_AnchorMin.y) + r.m_SizeDelta.y)

def chain(go):
    out = []
    for _ in range(30):
        o = rectangle(go)
        out.append(go.m_Name)
        if o is None or not o.read().m_Father:
            break
        go = o.read().m_Father.deref_parse_as_object().m_GameObject.deref_parse_as_object()
    return out

def main():
    out = []
    settings = []
    for file in ('resources.assets', 'level1', 'sharedassets1.assets', 'globalgamemanagers.assets'):
        env = UnityPy.load(str(ROOT / 'romfs_v102/Data' / file))
        for o in env.objects:
            if o.type.name != 'MonoBehaviour':
                continue
            h = o.parse_monobehaviour_head()
            if not h.m_Script:
                continue
            cl = h.m_Script.deref_parse_as_object().m_ClassName
            b = o.get_raw_data()
            go = h.m_GameObject.deref_parse_as_object() if h.m_GameObject else None
            if cl in ('FontFallbackSettingsRuntime', 'FontFallbackSettingsInEditor', 'FontSettings', 'UtageForTextMeshPro', 'MyUguiMessageWindow', 'AdvUguiMessageWindowManager', 'AdvMessageWindowManager', 'TextMeshProNovelText', 'TextMeshProRuby', 'SystemUiGuideMessageTMP'):
                settings.append(dict(file=file, pid=o.path_id, cls=cl, go=go.m_Name if go else '', raw=b.hex()))
            if cl != 'TextMeshProUGUI':
                continue
            t, q = aligned_string(b, 88)
            ro = rectangle(go)
            w, height = rect_dims(ro)
            row = dict(file=file, pid=o.path_id, game_object=go.m_Name, chain=chain(go), width=w, height=height, font=struct.unpack_from('<q', b, q + 8)[0], material=struct.unpack_from('<q', b, q + 20)[0], font_size=struct.unpack_from('<f', b, q + 192)[0], auto=bool(struct.unpack_from('<I', b, q + 204)[0]), char_spacing=struct.unpack_from('<f', b, q + 232)[0], horizontal_scale=struct.unpack_from('<f', b, q + 236)[0], word_spacing=struct.unpack_from('<f', b, q + 240)[0], line_spacing=struct.unpack_from('<f', b, q + 244)[0], wrap=struct.unpack_from('<I', b, q + 260)[0], overflow=struct.unpack_from('<I', b, q + 268)[0], margin=struct.unpack_from('<4f', b, q + 340))
            out.append(row)
    (ROOT / 'font_layout/geometry.json').write_text(json.dumps(dict(components=out, settings=settings), ensure_ascii=False, indent=2), encoding='utf8')
    for row in out:
        if row['game_object'] == 'MessageText' or row['pid'] == 4340:
            print({k: v for k, v in row.items() if k != 'chain'}, row['chain'][3:5])
    for row in settings:
        if row['cls'] not in ('MyUguiMessageWindow', 'TextMeshProNovelText'):
            print(row)
if __name__ == '__main__':
    main()
