"""Read emitted TMP3 font bytes, native untiled atlas and TTFs independently."""
from pathlib import Path
import gc, hashlib, io, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from fontTools.ttLib import TTFont
from PIL import Image
import UnityPy
OUT = ROOT / 'font_layout'
DATA = ROOT / 'romfs_v101/Data'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def string(raw, p):
    n, = struct.unpack_from('<I', raw, p)
    end = p + 4 + n + 3 & ~3
    assert p + 4 + n <= len(raw) and (not any(raw[p + 4 + n:end]))
    return (raw[p + 4:p + 4 + n].decode('utf8'), end)

def parse_face(raw):
    """No writer offsets/parser imports; follow target's serialized TMP3 order."""
    name, p = string(raw, 28)
    hashes = raw[p:p + 20]
    material = struct.unpack_from('<iq', raw, p + 4)
    version, p = string(raw, p + 20)
    guid, p = string(raw, p)
    assert version == '1.1.0'
    source = struct.unpack_from('<iq', raw, p)
    mode = struct.unpack_from('<I', raw, p + 12)[0]
    face_start = p + 16
    _, p = string(raw, p + 20)
    _, p = string(raw, p)
    point, scale, upem = struct.unpack_from('<IfI', raw, p)
    p += 72
    face_info = raw[face_start:p]
    n, = struct.unpack_from('<I', raw, p)
    p += 4
    glyphs = {}
    for _ in range(n):
        gid, w, h, left, top, advance, x, y, rw, rh, gscale, atlas, cls = struct.unpack_from('<I5f4if2i', raw, p)
        assert gid not in glyphs and gscale == 1 and (atlas == 0)
        glyphs[gid] = dict(width=w, height=h, left=left, top=top, advance=advance, rect=[x, y, rw, rh])
        p += 52
    n, = struct.unpack_from('<I', raw, p)
    p += 4
    chars = {}
    for _ in range(n):
        kind, u, gid, cscale = struct.unpack_from('<IIIf', raw, p)
        assert kind == 1 and gid in glyphs and (u not in chars) and (cscale == 1)
        chars[u] = gid
        p += 16
    n, = struct.unpack_from('<I', raw, p)
    p += 4
    assert n == 1
    texture = struct.unpack_from('<iq', raw, p)
    p += 12
    index, multi, clear = struct.unpack_from('<3I', raw, p)
    p += 12
    n, = struct.unpack_from('<I', raw, p)
    p += 4
    used = [struct.unpack_from('<4i', raw, p + i * 16) for i in range(n)]
    p += n * 16
    n, = struct.unpack_from('<I', raw, p)
    p += 4
    free = [struct.unpack_from('<4i', raw, p + i * 16) for i in range(n)]
    p += n * 16
    assert raw[p:p + 96] == bytes(96)
    legacy = raw[p:p + 96]
    p += 96
    width, height, padding, render = struct.unpack_from('<4I', raw, p)
    p += 16
    assert raw[p:p + 16] == bytes(16)
    p += 16
    n, = struct.unpack_from('<I', raw, p)
    p += 4
    fallbacks = [struct.unpack_from('<iq', raw, p + i * 12) for i in range(n)]
    p += n * 12
    creation_start = p
    _, p = string(raw, p)
    _, p = string(raw, p)
    creation_numbers = struct.unpack_from('<7I', raw, p)
    return dict(name=name, hashes=hashes, version=version, guid=guid, material=material, source=source, mode=mode, face_info=face_info, point=point, scale=scale, upem=upem, glyphs=glyphs, chars=chars, texture=texture, index=index, multi=multi, clear=clear, used=used, free=free, width=width, height=height, padding=padding, render=render, fallbacks=fallbacks, legacy=legacy, creation_start=creation_start, creation_numbers=creation_numbers)

def verify(candidate, output_path=None):
    candidate = Path(candidate)
    report = json.loads((OUT / 'font_build_report.json').read_text('utf8'))
    original = {o.path_id: o for o in UnityPy.load(str(DATA / 'resources.assets')).objects}
    patched = {o.path_id: o for o in UnityPy.load(str(candidate / 'resources.assets')).objects}
    assert original.keys() == patched.keys()
    changed = set(report['modified_objects'])
    unchanged = 0
    for pid in original:
        if pid not in changed:
            assert original[pid].get_raw_data() == patched[pid].get_raw_data(), ('nonfont object modified', pid)
            unchanged += 1
    final = set(report['required_characters'])
    assert sha(''.join(sorted(final)).encode('utf8')) == report['required_characters_sha256']
    parsed = {row['font_id']: parse_face(patched[row['font_id']].get_raw_data()) for row in report['fonts']}
    tables = []
    textures = []
    sources = []
    for row in report['fonts']:
        pid = row['font_id']
        old = parse_face(original[pid].get_raw_data())
        new = parsed[pid]
        assert new['face_info'] == old['face_info'], pid
        assert new['name'] == old['name'] and new['hashes'] == old['hashes'] and (new['guid'] == old['guid']), pid
        assert new['material'] == old['material'] and new['fallbacks'] == old['fallbacks'], pid
        assert new['mode'] == row['target_mode'] and new['source'] == (0, row['source_font_id'] if new['mode'] else 0), pid
        assert new['multi'] == int(row['multi_atlas']) and new['index'] == old['index'] and (new['clear'] == old['clear'])
        assert new['padding'] == old['padding'] == 3 and new['render'] == old['render'] == 4165
        assert (new['width'], new['height']) == (row['width'], row['height'])
        assert new['creation_numbers'][4:6] == (row['width'], row['height'])
        assert len(new['chars']) == row['character_count'] and len(new['glyphs']) == row['glyph_count']
        assert {chr(u) for u in new['chars']} == set(row['glyphs'])
        assert set(old['chars']) <= set(new['chars'])
        for char, glyph in row['glyphs'].items():
            actual = new['glyphs'][new['chars'][ord(char)]]
            assert new['chars'][ord(char)] == glyph['gid']
            assert actual['advance'] == glyph['advance'] and actual['rect'] == glyph['rect']
        resolved = set(new['chars'])
        for file_id, fallback in new['fallbacks']:
            assert file_id == 0
            resolved.update(parsed[fallback]['chars'])
        missing = {ord(c) for c in final} - resolved
        if pid != 66:
            assert not missing, (pid, missing)
        else:
            assert len(new['chars']) == 3 and new['mode'] == 0
            inv = json.loads((OUT / 'inventory.json').read_text('utf8'))
            assert not any((x['font'][1] == 66 for x in inv['consumers']))
        texture_id = new['texture'][1]
        tree = patched[texture_id].read_typetree()
        before = original[texture_id].read_typetree()
        assert tree['m_StreamData'] == dict(offset=row['stream_offset'], size=row['stream_size'], path='resources.assets.resS')
        for key in ('m_TextureFormat', 'm_IsPreProcessed', 'm_MipCount', 'm_ImageCount', 'm_TextureDimension', 'm_IsReadable'):
            assert tree[key] == before[key], (pid, key)
        expected = Image.open(OUT / f"atlas_{pid}_{row['target_weight']}.png").convert('L')
        actual = patched[texture_id].read().image.convert('RGBA').getchannel('A')
        assert actual.size == expected.size == (new['width'], new['height'])
        assert actual.tobytes() == expected.tobytes() and sha(actual.tobytes()) == row['alpha_sha256']
        cache = json.loads((OUT / f"glyphs_{row['target_weight']}/glyphs.json").read_text('utf8'))
        sampled = 0
        for gid, g in new['glyphs'].items():
            c = cache[str(gid)]
            x, y, w, h = g['rect']
            if not c['visible']:
                assert (x, y, w, h) == (0, 0, 0, 0)
                continue
            pad = 5
            assert x >= pad and y >= pad and (x + w + pad <= actual.width) and (y + h + pad <= actual.height)
            crop = actual.crop((x - pad, actual.height - y - h - pad, x + w + pad, actual.height - y + pad))
            expected_hash = row.get('compact_zero_margin_tiles', {}).get(str(gid), {}).get('image_sha256', c['image_sha256'])
            assert sha(crop.tobytes()) == expected_hash, (pid, gid)
            assert crop.getextrema()[1] > 128
            crop.close()
            sampled += 1
        for x, y, w, h in new['used'] + new['free']:
            assert x >= 0 and y >= 0 and (w > 0) and (h > 0) and (x + w <= new['width']) and (y + h <= new['height'])
        textures.append(dict(font_id=pid, texture_id=texture_id, dimensions=actual.size, decoded_alpha_sha256=sha(actual.tobytes()), glyphs_individually_verified=sampled, native_unity_decoder=True, source_texture_contract_preserved=actual.size == (before['m_Width'], before['m_Height']), platform_blob=list(tree['m_PlatformBlob'])))
        tables.append(dict(font_id=pid, characters=len(new['chars']), glyphs=len(new['glyphs']), face_info_exact=True, source=new['source'], mode=new['mode'], fallbacks=new['fallbacks'], final_characters_resolve=not missing, unused_auxiliary_symbols_only=pid == 66))
        actual.close()
        expected.close()
        del actual, expected, tree
        gc.collect()
    for weight, source in report['sources'].items():
        raw = (OUT / f'WenKai-{weight}-BMP.ttf').read_bytes()
        assert sha(raw) == source['sha256']
        tt = TTFont(io.BytesIO(raw), lazy=True)
        cmap = tt.getBestCmap()
        assert len(cmap) == source['bmp_characters'] and max(cmap) <= 65535
        names = {n.nameID: n.toUnicode() for n in tt['name'].names}
        assert names[1] == names[16] == 'SideA WenKai' and names[2] == names[17] == weight
        assert names[6] == f'SideAWenKai-{weight}'
        assert not any((any((term in n.toUnicode() for term in ('LXGW', '霞鹜', '霞鶩', '落霞孤鹜', '落霞孤鶩'))) for n in tt['name'].names if n.nameID in (1, 2, 3, 4, 6, 16, 17, 18, 21, 22, 25)))
        assert all((ord(c) in cmap and tt.getGlyphID(cmap[ord(c)]) > 0 for c in final))
        for row in report['fonts']:
            if row['target_weight'] != weight:
                continue
            for u, gid in parsed[row['font_id']]['chars'].items():
                assert u in cmap and tt.getGlyphID(cmap[u]) == gid, (row['font_id'], hex(u), gid)
        for info in source['objects']:
            pid = info['id']
            old = original[pid].get_raw_data()
            new = patched[pid].get_raw_data()
            p = info['raw_font_data_offset']
            oldlen = struct.unpack_from('<I', old, p - 4)[0]
            newlen = struct.unpack_from('<I', new, p - 4)[0]
            assert newlen == len(raw) and new[p:p + newlen] == raw
            oldend = p + oldlen + 3 & ~3
            newend = p + newlen + 3 & ~3
            assert old[:p - 4] == new[:p - 4] and old[oldend:] == new[newend:]
        sources.append(dict(weight=weight, bmp_characters=len(cmap), family=names[1], all_glyph_ids_verified=True, embedded_font_ids=[x['id'] for x in source['objects']], sha256=sha(raw), legal_names_preserved=source['derived_name_evidence']['legal_name_records_preserved']))
        tt.close()
        del raw, tt, cmap
        gc.collect()
    for row in report['materials']:
        pid = row['material']
        old = original[pid].read_typetree()
        new = patched[pid].read_typetree()
        values = dict(new['m_SavedProperties']['m_Floats'])
        assert new['m_Name'] == old['m_Name']
        assert new['m_SavedProperties']['m_Colors'] == old['m_SavedProperties']['m_Colors']
        assert new['m_SavedProperties']['m_TexEnvs'] == old['m_SavedProperties']['m_TexEnvs']
        for key, value in row['stored_updates'].items():
            assert abs(values[key] - value) < 1e-06
        for key, value in old['m_SavedProperties']['m_Floats']:
            if key not in row['stored_updates']:
                assert values[key] == value
    old_stream = (DATA / 'resources.assets.resS').read_bytes()
    new_stream = (candidate / 'resources.assets.resS').read_bytes()
    assert len(old_stream) == report['original_stream_bytes'] and len(new_stream) == report['candidate_stream_bytes']
    extents = sorted(((r['stream_offset'], r['stream_offset'] + r['stream_size']) for r in report['fonts']))
    cursor = 0
    for start, end in extents:
        assert start >= cursor and end <= len(new_stream)
        assert old_stream[cursor:min(start, len(old_stream))] == new_stream[cursor:min(start, len(old_stream))]
        cursor = end
    if cursor < len(old_stream):
        assert old_stream[cursor:] == new_stream[cursor:len(old_stream)]
    result = dict(status='PASS', candidate=str(candidate), runtime_tested=False, final_characters=len(final), required_characters_sha256=report['required_characters_sha256'], font_tables=tables, textures=textures, font_sources=sources, materials_verified=len(report['materials']), non_target_objects_identical=unchanged, changed_objects=sorted(changed), stream_non_target_bytes_identical=True, resources_sha256=sha((candidate / 'resources.assets').read_bytes()), stream_sha256=sha(new_stream))
    path = Path(output_path) if output_path else OUT / 'font_acceptance.json'
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('PASS', len(tables), 'fonts', len(textures), 'independent atlases', len(final), 'frozen chars', unchanged, 'untouched objects', flush=True)
    return result
if __name__ == '__main__':
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / 'candidate', Path(sys.argv[2]) if len(sys.argv) > 2 else None)
