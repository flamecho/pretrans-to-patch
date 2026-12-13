"""Build approved static TMP SDF fonts with native Switch stream encoding."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
import ctypes
import math
import pickle
import numpy as np
import freetype as ft
from scipy.ndimage import distance_transform_edt
from PIL import Image, ImageDraw, ImageFont
from rectpack import newPacker, SkylineBlWm, SORT_AREA
from fontTools.ttLib import TTFont
from UnityPy.helpers.ResourceReader import get_resource_data
from UnityPy.streams import EndianBinaryReader
sys.path.insert(0, str(SKILL / 'scripts'))
from switch_alpha8 import encode_alpha8
from switch_alpha8_readback import decode_alpha8
FONT = Path(_ptp_config.value('input_75c01d9565'))
FONTDIR = BUILD11 / 'fonts'
DELTA = BUILD11 / 'font_delta'

def required_chars():
    chars = set()
    for line in (BUILD11 / 'translation_frozen.jsonl').read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        for k, v in row.items():
            if k.startswith('projected_') and isinstance(v, str):
                chars.update(v)
    for row in json.loads((BUILD11 / 'ui_frozen.json').read_text(encoding='utf-8')):
        chars.update(row['translation'])
    for line in (WORK / 'metadata_ui_supplement.jsonl').read_text(encoding='utf-8').splitlines():
        r = json.loads(line)
        chars.update(r['translation'])
    for point in (0, 100, 200, 300):
        chars.update((BUILD11 / f'reword_zh_{point:03}.txt').read_text(encoding='utf-8'))
    return {ord(c) for c in chars if not c.isspace()}

def rasterize(cps, point, original, source_alpha):
    face = ft.Face.from_bytes(FONT.read_bytes())
    sampling = 4
    face.set_char_size(point * sampling * 64)
    originals = {c['m_Unicode']: c['m_GlyphIndex'] for c in original['m_CharacterTable']}
    oldglyphs = {g['m_Index']: g for g in original['m_GlyphTable']}
    cells = {}
    fallback = []
    for iteration, cp in enumerate(sorted(cps)):
        if iteration % 1000 == 0:
            print('Glyph', point, iteration, '/', len(cps), flush=True)
        idx = face.get_char_index(cp)
        if idx == 0:
            if cp not in originals:
                if chr(cp).isspace() or cp in (8203, 65279):
                    continue
                raise ValueError(f'Uncovered U+{cp:04X}')
            old = copy.deepcopy(oldglyphs[originals[cp]])
            rr = old['m_GlyphRect']
            x, y, w, h = [rr[k] for k in ('m_X', 'm_Y', 'm_Width', 'm_Height')]
            if not w or not h:
                continue
            bitmap = source_alpha.crop((x - 4, 4096 - y - h - 4, x + w + 4, 4096 - y + 4))
            cells[cp] = {'im': bitmap, 'metrics': old['m_Metrics'], 'border': 4, 'width': w, 'height': h}
            fallback.append(cp)
            continue
        face.load_char(chr(cp), ft.FT_LOAD_NO_HINTING | ft.FT_LOAD_NO_BITMAP)
        glyph = face.glyph
        advance = glyph.advance.x / (64 * sampling)
        if glyph.metrics.width == 0 or glyph.metrics.height == 0:
            cells[cp] = {'im': None, 'metrics': {'m_Width': 0.0, 'm_Height': 0.0, 'm_HorizontalBearingX': 0.0, 'm_HorizontalBearingY': 0.0, 'm_HorizontalAdvance': advance}, 'border': 0, 'width': 0, 'height': 0}
            continue
        glyph.render(ft.FT_RENDER_MODE_NORMAL)
        bm = glyph.bitmap
        alpha = np.asarray(bm.buffer, dtype=np.uint8).reshape(bm.rows, abs(bm.pitch))[:, :bm.width]
        if bm.pitch < 0:
            alpha = alpha[::-1]
        left = math.floor(glyph.bitmap_left / sampling)
        top = math.ceil(glyph.bitmap_top / sampling)
        right = math.ceil((glyph.bitmap_left + bm.width) / sampling)
        bottom = math.floor((glyph.bitmap_top - bm.rows) / sampling)
        w, h = (right - left, top - bottom)
        mask = np.zeros(((h + 10) * sampling, (w + 10) * sampling), dtype=np.uint8)
        px = glyph.bitmap_left - left * sampling + 5 * sampling
        py = top * sampling - glyph.bitmap_top + 5 * sampling
        mask[py:py + bm.rows, px:px + bm.width] = alpha
        ink = mask >= 128
        assert w > 0 and h > 0 and np.any(ink)
        signed = np.where(ink, distance_transform_edt(ink) - 0.5, -distance_transform_edt(~ink) + 0.5) / sampling
        sdf = np.clip(128 + signed * (127 / 5), 0, 255).astype(np.uint8)
        im = Image.fromarray(sdf).resize((w + 10, h + 10), Image.Resampling.LANCZOS)
        cells[cp] = {'im': im, 'border': 5, 'width': w, 'height': h, 'metrics': {'m_Width': float(w), 'm_Height': float(h), 'm_HorizontalBearingX': float(left), 'm_HorizontalBearingY': float(top), 'm_HorizontalAdvance': advance}}
    return (cells, fallback)

def make_atlas(cells):
    print('Pack cells', len(cells), 'area', sum(((c['im'].width + 1) * (c['im'].height + 1) for c in cells.values() if c['im'])), flush=True)
    pack = newPacker(rotation=False, pack_algo=SkylineBlWm, sort_algo=SORT_AREA)
    for cp, c in cells.items():
        if c['im']:
            pack.add_rect(c['im'].width + 1, c['im'].height + 1, rid=cp)
    pack.add_bin(4096, 4096)
    pack.pack()
    positions = {r[-1]: (r[1], r[2]) for r in pack.rect_list()}
    expected = sum((c['im'] is not None for c in cells.values()))
    assert len(positions) == expected, ('Atlas does not fit', len(positions), expected)
    atlas = Image.new('L', (4096, 4096))
    glyphs = []
    chars = []
    used = []
    for gid, (cp, c) in enumerate(sorted(cells.items()), 1):
        if c['im']:
            x, y = positions[cp]
            atlas.paste(c['im'], (x, y))
            b = c['border']
            rr = {'m_X': x + b, 'm_Y': 4096 - y - b - c['height'], 'm_Width': c['width'], 'm_Height': c['height']}
            used.append({'m_X': x, 'm_Y': 4096 - y - c['im'].height, 'm_Width': c['im'].width, 'm_Height': c['im'].height})
        else:
            rr = {'m_X': 0, 'm_Y': 0, 'm_Width': 0, 'm_Height': 0}
        glyphs.append({'m_Index': gid, 'm_Metrics': c['metrics'], 'm_GlyphRect': rr, 'm_Scale': 1.0, 'm_AtlasIndex': 0, 'm_ClassDefinitionType': 0})
        chars.append({'m_ElementType': 1, 'm_Unicode': cp, 'm_GlyphIndex': gid, 'm_Scale': 1.0})
    return (atlas, glyphs, chars, used)

def save_native(env, member, expected_changes):
    orig = UnityPy.load(str(SOURCE / member))
    a = stable_objects(orig)
    data = env.file.save(packer='original') if member.endswith('.bundle') else env.file.save()
    out = DELTA / member
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    reopened = UnityPy.load(str(out))
    b = stable_objects(reopened)
    assert a.keys() == b.keys()
    changed = []
    for key in a:
        if a[key].get_raw_data() != b[key].get_raw_data():
            changed.append(key[1])
    assert sorted(changed) == sorted(expected_changes), (member, changed, expected_changes)
    return (reopened, sha(data))

def main():
    assert sha(FONT.read_bytes()) == 'd033af54f96530476faed924ab5d5e9e6ef0833495670fd57bab9a7758398048'
    FONTDIR.mkdir(parents=True, exist_ok=True)
    cps = required_chars()
    cmap = TTFont(FONT, lazy=True).getBestCmap()
    missing = sorted((c for c in cps if c not in cmap))
    assert not missing, missing
    member = 'Data/StreamingAssets/aa/Switch/prefab_assets_all_62cef09ff6766fb58fdb546acc742f85.bundle'
    env = UnityPy.load(str(SOURCE / member))
    nodes = templates()
    generated = {}
    changes = []
    streams = {}
    report = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        tr = obj.read_typetree()
        if 'm_GlyphTable' not in tr:
            continue
        point = int(tr['m_FaceInfo']['m_PointSize'])
        texobj = obj.assets_file.objects[tr['m_AtlasTextures'][0]['m_PathID']]
        tex = texobj.read_typetree()
        st = tex['m_StreamData']
        raw = get_resource_data(st['path'], obj.assets_file, st['offset'], st['size'])
        decoded = decode_alpha8(raw, tex, 38)
        native = texobj.read().image.getchannel('A')
        assert decoded == native.tobytes(), 'Original decoder disagrees with UnityPy'
        assert encode_alpha8(decoded, tex, 38, expected_stream_size=st['size']) == raw
        allcps = cps | {r['m_Unicode'] for r in tr['m_CharacterTable'] if not 13312 <= r['m_Unicode'] <= 40959} | {32, 12288}
        print('Rasterize', point, len(allcps), flush=True)
        cache = FONTDIR / f'raster-{point}-4x-v2.pickle'
        if cache.exists():
            cached = pickle.loads(cache.read_bytes())
            assert allcps <= cached[0]
            cells = {cp: c for cp, c in cached[1].items() if cp in allcps}
            fallback = [cp for cp in cached[2] if cp in allcps]
        else:
            cells, fallback = rasterize(allcps, point, tr, native)
            cache.write_bytes(pickle.dumps((allcps, cells, fallback)))
        atlas, glyphs, chars, used = make_atlas(cells)
        atlas.save(FONTDIR / f'SourceHanSerifSC-Heavy-{point}-native.png')
        payload = encode_alpha8(atlas.tobytes(), tex, 38, expected_stream_size=st['size'])
        assert decode_alpha8(payload, tex, 38) == atlas.tobytes()
        streamname = st['path'].split('/')[-1]
        if streamname not in streams:
            rd = env.get_cab(streamname)
            rd.Position = 0
            streams[streamname] = bytearray(rd.read_bytes(rd.Length))
        streams[streamname][st['offset']:st['offset'] + st['size']] = payload
        tr['m_GlyphTable'] = glyphs
        tr['m_CharacterTable'] = chars
        tr['m_UsedGlyphRects'] = used
        tr['m_FreeGlyphRects'] = []
        tr['m_FaceInfo']['m_FamilyName'] = 'Source Han Serif SC'
        tr['m_FaceInfo']['m_StyleName'] = 'Heavy'
        for k, v in tr.get('m_FontFeatureTable', {}).items():
            if isinstance(v, list):
                tr['m_FontFeatureTable'][k] = []
        obj.save_typetree(tr)
        changes.append(obj.path_id)
        generated[point] = {'tree': tr, 'payload': payload, 'atlas': atlas, 'texture': tex}
        save_json(FONTDIR / f'font-{point}.json', tr)
        report.append({'point': point, 'characters': len(chars), 'required_characters': len(cps), 'missing': [], 'source_only_symbol_fallbacks': [f'U+{c:04X}' for c in fallback], 'atlas_sha256': sha(atlas.tobytes())})
    for name, data in streams.items():
        stream = EndianBinaryReader(bytes(data))
        stream.flags = env.file.files[name].flags
        env.file.files[name] = stream
    reopened, digest = save_native(env, member, changes)
    for obj in reopened.objects:
        if obj.type.name != 'Texture2D':
            continue
        tex = obj.read_typetree()
        st = tex['m_StreamData']
        raw = get_resource_data(st['path'], obj.assets_file, st['offset'], st['size'])
        point = 38 if 'Ryumin' in tex['m_Name'] else 40
        assert decode_alpha8(raw, tex, 38) == generated[point]['atlas'].tobytes()
    print('Bundle font readback passed', digest, flush=True)
    for member, fontid, texid, point in (('Data/sharedassets1.assets', 23, 6, 40), ('Data/sharedassets10.assets', 239, 7, 38)):
        env = UnityPy.load(str(SOURCE / member))
        obj = env.file.objects[fontid]
        node = nodes[obj.serialized_type.script_id]
        old = obj.read_typetree(nodes=node)
        new = copy.deepcopy(old)
        baked = generated[point]['tree']
        for key in ('m_GlyphTable', 'm_CharacterTable', 'm_UsedGlyphRects', 'm_FreeGlyphRects', 'm_FontFeatureTable', 'm_FaceInfo'):
            new[key] = copy.deepcopy(baked[key])
        obj.save_typetree(new, nodes=node)
        texobj = env.file.objects[texid]
        tex = texobj.read_typetree()
        st = tex['m_StreamData']
        streampath = SOURCE / (member + '.resS')
        if not streampath.exists():
            mounted = mounted_source()
            _, _, view, files, _ = mounted['update']
            stage_source(member + '.resS', view, files)
            for pkg, *_ in mounted.values():
                pkg.f.close()
        raw = streampath.read_bytes()
        payload = encode_alpha8(generated[point]['atlas'].tobytes(), tex, 38, expected_stream_size=st['size'])
        final = raw[:st['offset']] + payload + raw[st['offset'] + st['size']:]
        out = DELTA / (member + '.resS')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(final)
        assert raw[:st['offset']] == final[:st['offset']] and raw[st['offset'] + st['size']:] == final[st['offset'] + st['size']:]
        reopened, digest = save_native(env, member, [fontid])
        obj = reopened.file.objects[texid]
        t = obj.read_typetree()
        s = t['m_StreamData']
        assert decode_alpha8(final[s['offset']:s['offset'] + s['size']], t, 38) == generated[point]['atlas'].tobytes()
        print('Builtin font readback passed', member, flush=True)
    save_json(FONTDIR / 'verification.json', {'approved_font_sha256': sha(FONT.read_bytes()), 'font_coverage': report, 'runtime_tested': False, 'native_copies_patched': 4})
if __name__ == '__main__':
    main()
