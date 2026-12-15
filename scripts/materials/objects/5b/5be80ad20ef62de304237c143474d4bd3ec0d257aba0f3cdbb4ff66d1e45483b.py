"""Measure this title's TMP3 serialized consumers and source TTF advances."""
from pathlib import Path
import collections, hashlib, json, re, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'font_layout')]
from source_inventory import ROOT
from inventory import string
import UnityPy
from PIL import ImageFont
from fontTools.ttLib import TTFont
OUT = ROOT / 'font_layout'
DATA = ROOT / 'romfs_v101/Data'

def ptrs(go):
    return [x.component if hasattr(x, 'component') else x[1] for x in go.m_Component]

def rectangle(go):
    return next((p.deref() for p in ptrs(go) if p.deref().type.name == 'RectTransform'), None)

def dimensions(obj):
    r = obj.read()
    if r.m_AnchorMax.x == r.m_AnchorMin.x and r.m_AnchorMax.y == r.m_AnchorMin.y:
        return (r.m_SizeDelta.x, r.m_SizeDelta.y)
    assert r.m_Father
    w, h = dimensions(r.m_Father.deref())
    return (w * (r.m_AnchorMax.x - r.m_AnchorMin.x) + r.m_SizeDelta.x, h * (r.m_AnchorMax.y - r.m_AnchorMin.y) + r.m_SizeDelta.y)

def chain(go):
    out = []
    for _ in range(35):
        rect = rectangle(go)
        out.append(go.m_Name)
        if rect is None or not rect.read().m_Father:
            break
        go = rect.read().m_Father.deref_parse_as_object().m_GameObject.deref_parse_as_object()
    return out

def scales(go):
    result = []
    for _ in range(35):
        obj = rectangle(go)
        if obj is None:
            break
        rect = obj.read()
        s = rect.m_LocalScale
        result.append(dict(go=go.m_Name, x=s.x, y=s.y, z=s.z))
        if not rect.m_Father:
            break
        go = rect.m_Father.deref_parse_as_object().m_GameObject.deref_parse_as_object()
    return result

def characters():
    chars = set(map(chr, range(32, 127)))
    for rel in ('story_final.jsonl', 'story_intake/story_ledger.jsonl', 'native_ui/ui_ledger.jsonl'):
        path = ROOT / rel
        if not path.exists():
            continue
        for line in path.read_text('utf8').splitlines():
            row = json.loads(line)
            texts = [row[k] for k in ('target', 'target_flat', 'source') if isinstance(row.get(k), str)]
            texts.extend((x['target'] for x in row.get('candidates', []) if x.get('target')))
            chars.update((c for t in texts for c in re.sub('<[^>]+>', '', t) if c.isprintable()))
    p = ROOT / 'story_intake/glyphs.txt'
    if p.exists():
        chars.update((c for c in p.read_text('utf8') if c.isprintable()))
    inv = json.loads((OUT / 'inventory.json').read_text('utf8'))
    for face in inv['fonts']:
        chars.update(face['chars'])
    return chars

def make_metrics():
    chars = characters()
    out = {}
    for weight in ('Light', 'Regular', 'Medium'):
        path = ROOT.parent / 'resources/fonts' / f'LXGWWenKai-{weight}.ttf'
        f = ImageFont.truetype(str(path), 240)
        tt = TTFont(path, lazy=True)
        cmap = tt.getBestCmap()
        missing = {x for x in chars if ord(x) not in cmap}
        assert not missing, (weight, missing)
        out[weight] = {x: float(f.getlength(x) / 8) for x in sorted(chars)}
        tt.close()
    (OUT / 'advances_30.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf8')
    return len(chars)

def main():
    components = []
    settings = []
    legacy = []
    for fn in ('resources.assets', 'level1', 'sharedassets1.assets', 'globalgamemanagers.assets'):
        env = UnityPy.load(str(DATA / fn))
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            head = obj.parse_monobehaviour_head()
            if not head.m_Script:
                continue
            cls = head.m_Script.deref_parse_as_object().m_ClassName
            raw = obj.get_raw_data()
            go = head.m_GameObject.deref_parse_as_object() if head.m_GameObject else None
            if cls in ('FontFallbackSettingsRuntime', 'FontFallbackSettingsInEditor', 'FontSettings', 'UtageForTextMeshPro', 'MyUguiMessageWindow', 'AdvUguiMessageWindowManager', 'AdvMessageWindowManager', 'TextMeshProNovelText', 'TextMeshProRuby', 'TMP_Settings'):
                settings.append(dict(file=fn, pid=obj.path_id, cls=cls, go=go.m_Name if go else '', raw=raw.hex()))
            if cls == 'Text':
                text, p = string(raw, 144)
                assert p == len(raw)
                legacy.append(dict(file=fn, pid=obj.path_id, go=go.m_Name, text=text, font=struct.unpack_from('<iq', raw, 88), size=struct.unpack_from('<I', raw, 100)[0], font_style=struct.unpack_from('<I', raw, 104)[0], best_fit=struct.unpack_from('<I', raw, 108)[0], fontdata_raw=raw[88:144].hex()))
            if cls != 'TextMeshProUGUI':
                continue
            text, p = string(raw, 88)
            assert len(raw) == p + 408, (fn, obj.path_id, len(raw), p)
            rect = rectangle(go)
            width, height = dimensions(rect)
            local_scales = scales(go)
            font_ref = struct.unpack_from('<iq', raw, p + 4)
            mat_ref = struct.unpack_from('<iq', raw, p + 16)
            margin = struct.unpack_from('<4f', raw, p + 352)
            assert all((abs(x) < 10000 for x in margin))
            wrap, ratio, overflow = struct.unpack_from('<IfI', raw, p + 256)
            assert wrap in (0, 1) and 0 <= ratio <= 1 and (0 <= overflow <= 7)
            row = dict(file=fn, pid=obj.path_id, game_object=go.m_Name, chain=chain(go), width=width, height=height, font=font_ref[1], font_reference=font_ref, material=mat_ref[1], material_reference=mat_ref, font_size=struct.unpack_from('<f', raw, p + 192)[0], font_size_base=struct.unpack_from('<f', raw, p + 196)[0], font_weight=struct.unpack_from('<I', raw, p + 200)[0], font_style=struct.unpack_from('<I', raw, p + 216)[0], is_orthographic=bool(struct.unpack_from('<I', raw, p + 312)[0]), auto=bool(struct.unpack_from('<I', raw, p + 204)[0]), char_spacing=struct.unpack_from('<f', raw, p + 232)[0], word_spacing=struct.unpack_from('<f', raw, p + 236)[0], line_spacing=struct.unpack_from('<f', raw, p + 240)[0], paragraph_spacing=struct.unpack_from('<f', raw, p + 248)[0], max_char_width_adjustment=struct.unpack_from('<f', raw, p + 252)[0], wrap=bool(wrap), wrap_ratio=ratio, overflow=overflow, margin=margin, usable_width=width - margin[0] - margin[2], horizontal_scale=local_scales[0]['x'], vertical_scale=local_scales[0]['y'], local_scale_chain=local_scales, scale_usage='compare local TMP advances with local RectTransform width; ancestors scale text and rect equally', source_sha256=hashlib.sha256(raw).hexdigest(), serialized_layout='TMP3 2022.3; text suffix408B; char232 word236 line240 wrap256 overflow264 margin352')
            components.append(row)
    assert len(components) == 168 and len(legacy) == 14
    count = make_metrics()
    result = dict(components=components, settings=settings, legacy=legacy, metric_characters=count, metric_point_size=30, runtime_tested=False, formula='orthographic: glyph.advance * current_font_size / 30 * FaceInfo.scale + (characterSpacing + normalSpacingOffset + boldSpacing_if_style_bold) * base_font_size * .01 + cSpacing; wordSpacing * base_font_size * .01 only at whitespace; nonorthographic factor .1 multiplies glyph and base spacing', source='actual RectTransform anchor chain, native TMP3 serialized field order, target TTF FreeType advance at 240px /8')
    (OUT / 'geometry.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for row in components:
        if row['game_object'] == 'MessageText' or row['pid'] == 3943:
            print({k: row[k] for k in ('file', 'pid', 'chain', 'usable_width', 'height', 'font_size', 'char_spacing', 'word_spacing', 'line_spacing', 'wrap', 'overflow', 'margin')})
    print('components', len(components), 'legacy', len(legacy), 'metric chars', count)
if __name__ == '__main__':
    main()
