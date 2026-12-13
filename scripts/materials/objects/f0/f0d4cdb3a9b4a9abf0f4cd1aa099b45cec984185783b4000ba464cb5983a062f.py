"""Read sideA v1.0.1 TMP font tables and consuming components."""
from pathlib import Path
import collections, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
import UnityPy
DATA = ROOT / 'romfs_v101/Data'
OUT = ROOT / 'font_layout'

def string(b, p):
    n, = struct.unpack_from('<I', b, p)
    assert p + 4 + n <= len(b)
    end = p + 4 + n + 3 & ~3
    assert not any(b[p + 4 + n:end])
    return (b[p + 4:p + 4 + n].decode('utf8'), end)

def font(o):
    b = o.get_raw_data()
    name, p = string(b, 28)
    namehash, = struct.unpack_from('<I', b, p)
    material = struct.unpack_from('<iq', b, p + 4)
    materialhash, = struct.unpack_from('<I', b, p + 16)
    version, p = string(b, p + 20)
    guid, p = string(b, p)
    assert version == '1.1.0'
    old_font = struct.unpack_from('<iq', b, p)
    old_material = struct.unpack_from('<iq', b, p + 12)
    family, p = string(b, p + 20)
    style, p = string(b, p)
    point, scale, upem = struct.unpack_from('<IfI', b, p)
    metrics = struct.unpack_from('<15f', b, p + 12)
    assert point == 30 and scale == 1.0 and (metrics[4] == 0.0)
    face = dict(point_size=point, scale=scale, upem=upem, line=metrics[0], ascent=metrics[1], descent=metrics[5], baseline=metrics[4])
    p += 72
    glyph_start = p
    ng, = struct.unpack_from('<I', b, p)
    p += 4
    glyphs = {}
    for _ in range(ng):
        gid, w, h, bx, by, advance, x, y, rw, rh, gscale, atlas, cls = struct.unpack_from('<I5f4if2i', b, p)
        assert gid not in glyphs and gscale == 1 and (atlas == 0)
        glyphs[gid] = dict(width=w, height=h, left=bx, top=by, advance=advance, rect=[x, y, rw, rh])
        p += 52
    nc, = struct.unpack_from('<I', b, p)
    p += 4
    chars = {}
    for _ in range(nc):
        kind, u, gid, cscale = struct.unpack_from('<IIIf', b, p)
        assert kind == 1 and gid in glyphs and (cscale == 1) and (chr(u) not in chars)
        chars[chr(u)] = dict(gid=gid, **glyphs[gid])
        p += 16
    atlas_count, = struct.unpack_from('<I', b, p)
    assert atlas_count == 1
    atlas_ref = struct.unpack_from('<iq', b, p + 4)
    suffix = p + 16
    used_p = suffix + 12
    nu, = struct.unpack_from('<I', b, used_p)
    free_p = used_p + 4 + nu * 16
    nf, = struct.unpack_from('<I', b, free_p)
    feature = free_p + 4 + nf * 16
    assert b[feature:feature + 96] == bytes(96)
    width, height, padding, render = struct.unpack_from('<4I', b, feature + 96)
    assert width == height and width in (64, 256, 4096) and (padding == 3) and (render == 4165)
    assert b[feature + 112:feature + 128] == bytes(16)
    nfall, = struct.unpack_from('<I', b, feature + 128)
    fallbacks = [struct.unpack_from('<iq', b, feature + 132 + i * 12) for i in range(nfall)]
    assert all((fid == 0 for fid, pid in fallbacks))
    return dict(id=o.path_id, name=name, family=family, style=style, version=version, material=material, name_hash=namehash, material_hash=materialhash, guid=guid, face=face, glyph_count=ng, char_count=nc, chars=chars, texture_id=atlas_ref[1], texture_ref=atlas_ref, padding=padding, atlas_width=width, atlas_height=height, fallbacks=fallbacks, feature_offset=feature, static_mode=True, glyph_offset=glyph_start, post_chars=p, post_hex=b[p:p + 256].hex(), total_bytes=len(b))

def main():
    OUT.mkdir(exist_ok=True)
    fonts = []
    consumers = []
    materials = []
    legacy = []
    fontfiles = []
    for fn in ('resources.assets', 'level1', 'sharedassets1.assets'):
        env = UnityPy.load(str(DATA / fn))
        for o in env.objects:
            if o.type.name == 'Font':
                t = o.read()
                fontfiles.append(dict(id=o.path_id, name=t.m_Name, bytes=len(t.m_FontData)))
            if fn == 'resources.assets' and o.type.name == 'Material':
                t = o.read_typetree()
                materials.append(dict(id=o.path_id, **t))
            if o.type.name != 'MonoBehaviour':
                continue
            h = o.parse_monobehaviour_head()
            if not h.m_Script:
                continue
            cl = h.m_Script.deref_parse_as_object().m_ClassName
            b = o.get_raw_data()
            if cl == 'TMP_FontAsset':
                fonts.append(font(o))
            elif cl == 'TextMeshProUGUI':
                text, p = string(b, 88)
                fontref = struct.unpack_from('<iq', b, p + 4)
                material = struct.unpack_from('<iq', b, p + 16)
                scalars = [dict(offset=k, u=struct.unpack_from('<I', b, p + k)[0], f=struct.unpack_from('<f', b, p + k)[0]) for k in range(160, min(360, len(b) - p), 4)]
                consumers.append(dict(file=fn, id=o.path_id, object=h.m_GameObject.deref_parse_as_object().m_Name, text=text, font=fontref, material=material, text_end=p, scalars=scalars, raw_hex=b.hex()))
            elif cl == 'Text':
                text, p = string(b, 144)
                legacy.append(dict(file=fn, id=o.path_id, object=h.m_GameObject.deref_parse_as_object().m_Name, text=text, font=struct.unpack_from('<iq', b, 88), size=struct.unpack_from('<I', b, 100)[0]))
    report = dict(fonts=fonts, consumers=consumers, materials=materials, legacy=legacy, font_files=fontfiles)
    (OUT / 'inventory.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=True), encoding='utf8')
    print('fonts', [(x['id'], x['name'], x['char_count'], x['post_chars']) for x in fonts])
    print('consumers', len(consumers), collections.Counter(((tuple(c['font']), tuple(c['material'])) for c in consumers)))
    for c in consumers:
        if c['object'] in ('MessageText', 'NameText', 'Placeholder'):
            print(c['file'], c['id'], c['object'], c['font'], c['material'], [(x['offset'], x['f']) for x in c['scalars'][:18]])
if __name__ == '__main__':
    main()
