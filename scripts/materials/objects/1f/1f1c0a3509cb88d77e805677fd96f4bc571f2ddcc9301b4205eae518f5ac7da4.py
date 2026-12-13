"""Independently reopen serialized TMP tables, TTF cmap and Unity alpha decoder."""
from pathlib import Path
import gc, hashlib, io, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from font_preview import aligned_string
from fontTools.ttLib import TTFont
from PIL import Image
import UnityPy
OUT = ROOT / 'font_layout'
DATA = ROOT / 'romfs_v102/Data'
FACES = (66, 67, 68, 69, 70, 71, 75)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def parse_face(raw):
    """Independent binary traversal with no dependence on writer locations()."""
    name, p = aligned_string(raw, 28)
    version, p = aligned_string(raw, p)
    assert version == '1.1.0'
    face_index, = struct.unpack_from('<I', raw, p)
    family, p = aligned_string(raw, p + 4)
    style, p = aligned_string(raw, p)
    face_info = raw[p:p + 84]
    point, scale, upem = struct.unpack_from('<ffI', raw, p)
    material = struct.unpack_from('<iq', raw, p + 72)
    _, p = aligned_string(raw, p + 84)
    _, p = aligned_string(raw, p + 4)
    creation_start = p
    _, p = aligned_string(raw, p + 36)
    post_start = p
    source = struct.unpack_from('<iq', raw, p + 24)
    mode, = struct.unpack_from('<I', raw, p + 40)
    p += 48
    n, = struct.unpack_from('<I', raw, p)
    p += 4
    glyphs = {}
    for _ in range(n):
        gid, w, h, bx, by, adv, x, y, rw, rh, gs, atlas, cls = struct.unpack_from('<I5f4if2i', raw, p)
        assert gid not in glyphs and gs == 1 and (atlas == 0)
        glyphs[gid] = dict(width=w, height=h, left=bx, top=by, advance=adv, rect=[x, y, rw, rh])
        p += 52
    n, = struct.unpack_from('<I', raw, p)
    p += 4
    chars = {}
    for _ in range(n):
        kind, u, gid, cs = struct.unpack_from('<IIIf', raw, p)
        assert kind == 1 and gid in glyphs and (u not in chars) and (cs == 1)
        chars[u] = gid
        p += 16
    n, = struct.unpack_from('<I', raw, p)
    p += 4
    assert n == 1
    texture = struct.unpack_from('<iq', raw, p)
    p += 12
    index, multi, clear, readable, width, height, padding, render = struct.unpack_from('<8I', raw, p)
    p += 32
    used_count, = struct.unpack_from('<I', raw, p)
    p += 4
    used = [struct.unpack_from('<4i', raw, p + i * 16) for i in range(used_count)]
    p += used_count * 16
    free_count, = struct.unpack_from('<I', raw, p)
    p += 4
    free = [struct.unpack_from('<4i', raw, p + i * 16) for i in range(free_count)]
    p += free_count * 16
    assert raw[p:p + 24] == bytes(24)
    p += 24
    nf, = struct.unpack_from('<I', raw, p)
    p += 4
    fallbacks = [struct.unpack_from('<iq', raw, p + i * 12) for i in range(nf)]
    return dict(name=name, family=family, style=style, face_info=face_info, point=point, scale=scale, upem=upem, material=material, source=source, mode=mode, glyphs=glyphs, chars=chars, texture=texture, multi=multi, width=width, height=height, padding=padding, render=render, used=used, free=free, fallbacks=fallbacks)

def required_chars():
    import re
    chars = set()
    for filename, key in (('story_final.jsonl', 'target'), ('native_ui/ui_ledger.jsonl', 'target')):
        path = ROOT / filename
        if not path.exists():
            continue
        with path.open(encoding='utf8') as f:
            for line in f:
                if not line.strip():
                    continue
                t = json.loads(line).get(key, '')
                t = re.sub('<param=(?:Name|familyName)>', '亚麻乃雏', t)
                t = re.sub('<[^>]*>', '', t)
                t = t.replace('\\n', '').replace('\\r', '')
                chars.update((c for c in t if c.isprintable()))
    chars.update((c for c in (ROOT / 'rich_text/glyphs.txt').read_text('utf8') if c.isprintable()))
    chars.update(map(chr, range(32, 127)))
    return chars

def verify(candidate, output_path=None):
    report = json.loads((OUT / 'font_build_report.json').read_text('utf8'))
    source = UnityPy.load(str(DATA / 'resources.assets'))
    target = UnityPy.load(str(candidate / 'resources.assets'))
    original = {o.path_id: o for o in source.objects}
    patched = {o.path_id: o for o in target.objects}
    assert original.keys() == patched.keys()
    changed = set(report['modified_objects'])
    unchanged = 0
    for oid in original:
        if oid not in changed:
            assert original[oid].get_raw_data() == patched[oid].get_raw_data(), oid
            unchanged += 1
    final = required_chars()
    coverage = []
    textures = []
    sources = []
    for f in report['fonts']:
        oid = f['font_id']
        old = parse_face(original[oid].get_raw_data())
        new = parse_face(patched[oid].get_raw_data())
        assert new['face_info'] == old['face_info'], oid
        assert new['name'] == old['name'] and new['material'] == old['material'], oid
        assert new['mode'] == f['target_mode'] and new['source'] == (0, f['source_font_id'] if new['mode'] else 0), oid
        assert new['padding'] == old['padding'] == 3 and new['render'] == old['render'] == 4165, oid
        assert new['multi'] == int(f['multi_atlas']), oid
        assert [pid for fid, pid in new['fallbacks']] == f['target_fallbacks'], oid
        assert all((fid == 0 for fid, pid in new['fallbacks']))
        assert len(new['chars']) == f['character_count'] and len(new['glyphs']) == f['glyph_count']
        assert {chr(u) for u in new['chars']} == set(f['glyphs']), oid
        for c, d in f['glyphs'].items():
            gid = new['chars'][ord(c)]
            assert gid == d['gid'] and new['glyphs'][gid]['advance'] == d['advance']
            assert new['glyphs'][gid]['rect'] == d['rect']
        for x, y, w, h in (*new['used'], *new['free']):
            assert x >= 0 and y >= 0 and (w > 0) and (h > 0) and (x + w < new['width'] + 1) and (y + h < new['height'] + 1)
        missing = set(final) - {chr(u) for u in new['chars']}
        if new['mode']:
            assert not missing, (oid, missing)
        else:
            found = set(new['chars'])
            for fid, pid in new['fallbacks']:
                found.update(parse_face(patched[pid].get_raw_data())['chars'])
            assert not {ord(c) for c in final} - found, oid
        coverage.append(dict(font_id=oid, chars=len(new['chars']), glyphs=len(new['glyphs']), all_final_chars=len(final), direct_missing=len(missing), fallback_resolves_all=True, face_info_exact=True, dynamic=new['mode'] == 1, dynamic_source_pointer=new['source'], fallbacks=new['fallbacks']))
        tex_id = new['texture'][1]
        tex = patched[tex_id].read()
        tree = patched[tex_id].read_typetree()
        old_tree = original[tex_id].read_typetree()
        expected = Image.open(OUT / f"atlas_{oid}_{f['target_weight']}.png").convert('L')
        actual = tex.image.convert('RGBA').getchannel('A')
        assert actual.size == expected.size == (new['width'], new['height'])
        assert actual.tobytes() == expected.tobytes(), oid
        assert sha(actual.tobytes()) == f['alpha_sha256'], oid
        assert tree['m_StreamData'] == dict(offset=f['stream_offset'], size=f['stream_size'], path='resources.assets.resS')
        for k in ('m_TextureFormat', 'm_IsPreProcessed', 'm_MipCount', 'm_ImageCount', 'm_TextureDimension'):
            assert tree[k] == old_tree[k], (oid, k)
        textures.append(dict(font_id=oid, texture_id=tex_id, dimensions=actual.size, alpha_sha256=sha(actual.tobytes()), independent_unity_decoder=True, native_swizzle_and_orientation_pass=True, platform_blob=list(tree['m_PlatformBlob'])))
        actual.close()
        expected.close()
        del tex, tree
        gc.collect()
    for weight, src in report['sources'].items():
        raw = (OUT / f'WenKai-{weight}-BMP.ttf').read_bytes()
        assert sha(raw) == src['sha256']
        tt = TTFont(io.BytesIO(raw))
        cmap = tt.getBestCmap()
        assert len(cmap) == src['bmp_characters'] and max(cmap) <= 65535
        named = {n.nameID: n.toUnicode() for n in tt['name'].names}
        assert named[1] == named[16] == src['internal_family'] == 'SideZ WenKai'
        assert named[2] == named[17] == weight
        assert named[6] == f'SideZWenKai-{weight}'
        assert all((not any((reserved in n.toUnicode() for reserved in ('LXGW', '霞鹜', '霞鶩', '落霞孤鹜', '落霞孤鶩'))) for n in tt['name'].names if n.nameID in (1, 2, 3, 4, 6, 16, 17, 18, 21, 22, 25)))
        assert all((ord(c) in cmap for c in final))
        for f in report['fonts']:
            if f['target_weight'] != weight:
                continue
            parsed = parse_face(patched[f['font_id']].get_raw_data())
            for u, gid in parsed['chars'].items():
                assert u in cmap and tt.getGlyphID(cmap[u]) == gid, (f['font_id'], hex(u), gid)
        for objinfo in src['objects']:
            oid = objinfo['id']
            old = original[oid].get_raw_data()
            new = patched[oid].get_raw_data()
            p = objinfo['raw_font_data_offset']
            old_len = struct.unpack_from('<I', old, p - 4)[0]
            n = struct.unpack_from('<I', new, p - 4)[0]
            assert n == len(raw) and new[p:p + n] == raw
            oldend = p + old_len + 3 & ~3
            newend = p + n + 3 & ~3
            assert new[:p - 4] == old[:p - 4] and new[newend:] == old[oldend:]
        sources.append(dict(weight=weight, cmap_size=len(cmap), all_final_chars_present=True, no_supplementary_codepoints=True, sha256=sha(raw), objects=src['objects'], internal_family=named[1], internal_style=named[2], postscript_name=named[6], copyright_and_license_records_preserved=src['derived_name_evidence']['legal_name_records_preserved']))
        tt.close()
        del raw, tt, cmap
        gc.collect()
    old_stream = (DATA / 'resources.assets.resS').read_bytes()
    new_stream = (candidate / 'resources.assets.resS').read_bytes()
    assert len(old_stream) == report['original_stream_bytes'] and len(new_stream) == report['candidate_stream_bytes']
    extents = sorted(((f['stream_offset'], f['stream_offset'] + f['stream_size']) for f in report['fonts']))
    cursor = 0
    preserved = 0
    for start, stop in extents:
        assert start >= cursor, 'overlapping font extents'
        if start < len(old_stream):
            assert old_stream[cursor:start] == new_stream[cursor:start]
            preserved += start - cursor
        cursor = stop
    if cursor < len(old_stream):
        assert old_stream[cursor:] == new_stream[cursor:len(old_stream)]
        preserved += len(old_stream) - cursor
    original_end = 0
    for start, stop in extents:
        if start >= len(old_stream):
            break
        original_end = stop
    if original_end < len(old_stream):
        assert old_stream[original_end:] == new_stream[original_end:len(old_stream)]
    result = dict(status='PASS', candidate=str(candidate), runtime_tested=False, final_characters=len(final), font_tables=coverage, textures=textures, font_sources=sources, non_target_objects_identical=unchanged, changed_objects=sorted(changed), stream_non_target_bytes_identical=True, original_stream_bytes=len(old_stream), candidate_stream_bytes=len(new_stream), resources_sha256=sha((candidate / 'resources.assets').read_bytes()), stream_sha256=sha(new_stream))
    output_path = Path(output_path) if output_path is not None else OUT / 'font_acceptance.json'
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('PASS', len(coverage), 'fonts;', len(textures), 'independently decoded atlases;', unchanged, 'untouched objects;', len(final), 'final visible characters')
    return result
if __name__ == '__main__':
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / 'candidate', Path(sys.argv[2]) if len(sys.argv) > 2 else None)
