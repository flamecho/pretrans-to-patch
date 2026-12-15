"""Build target TMP glyph tables, native SDF atlases and font sources.

Only this title's seven proven TMP assets and their material/texture references
are edited. Runtime resource names, face metrics and component layouts survive.
"""
from pathlib import Path
import argparse, collections, gc, hashlib, io, json, math, re, struct, sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT, SKILL
sys.path.insert(0, str(SKILL / 'pretrans-to-patch/scripts'))
from font_preview import raster_glyph, POINT, PAD, SCALE, read_font
from font_struct import locations
from switch_alpha8 import encode_alpha8
from PIL import Image, ImageFont
from fontTools import subset
from fontTools.ttLib import TTFont
import UnityPy
OUT = ROOT / 'font_layout'
DATA = ROOT / 'romfs_v102/Data'
WEIGHTS = {66: 'Medium', 67: 'Regular', 68: 'Light', 69: 'Regular', 70: 'Medium', 71: 'Regular', 75: 'Regular'}
SOURCES = {66: 63, 67: 64, 68: 62, 69: 61, 70: 65, 71: 64, 75: 61}
SOURCE_WEIGHTS = {61: 'Regular', 62: 'Light', 63: 'Medium', 64: 'Regular', 65: 'Medium'}
MATERIAL_WEIGHTS = {1: 'Regular', 2: 'Medium', 3: 'Regular', 4: 'Medium', 5: 'Regular', 6: 'Light', 7: 'Medium', 8: 'Medium', 9: 'Medium', 10: 'Medium', 11: 'Light', 12: 'Light', 22: 'Regular'}
MATERIAL_SIZES = {mid: 64 if mid in (2, 3, 7, 8, 9, 10) else 4096 for mid in MATERIAL_WEIGHTS}
DYNAMIC_FACES = {68, 69, 70, 71, 75}
ATLAS_SIZE = 4096
DERIVED_FAMILY = 'SideZ WenKai'
DERIVED_NAME_POLICY = 'game-embedded BMP subset; name table renamed without reserved family names'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def savejson(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def derive_internal_names(raw, weight):
    """Only rename the SFNT name table; preserve outlines and all layout tables."""
    values = {1: DERIVED_FAMILY, 2: weight, 3: f'{DERIVED_FAMILY} {weight};20261202;BMP', 4: f'{DERIVED_FAMILY} {weight}', 6: f'SideZWenKai-{weight}', 16: DERIVED_FAMILY, 17: weight, 18: f'{DERIVED_FAMILY} {weight}', 21: DERIVED_FAMILY, 22: weight, 25: 'SideZWenKai'}
    font = TTFont(io.BytesIO(raw), lazy=True, recalcTimestamp=False)
    table = font['name']
    before = [dict(id=n.nameID, platform=n.platformID, encoding=n.platEncID, language=n.langID, text=n.toUnicode()) for n in table.names]
    locations = {(n.platformID, n.platEncID, n.langID) for n in table.names if n.nameID in values}
    locations.update(((3, 1, 1033), (0, 4, 0), (1, 0, 0)))
    table.names[:] = [n for n in table.names if n.nameID not in values]
    for platform, encoding, language in sorted(locations):
        for name_id, text in values.items():
            table.setName(text, name_id, platform, encoding, language)
    sink = io.BytesIO()
    font.save(sink, reorderTables=False)
    new = sink.getvalue()
    font.close()
    original = TTFont(io.BytesIO(raw), lazy=True, recalcTimestamp=False)
    candidate = TTFont(io.BytesIO(new), lazy=True, recalcTimestamp=False)
    assert set(original.reader.tables) == set(candidate.reader.tables)
    preserved = {}
    for tag in original.reader.tables:
        old = original.reader[tag]
        after = candidate.reader[tag]
        if tag == 'name':
            continue
        if tag == 'head':
            assert old[:8] == after[:8] and old[12:] == after[12:]
        else:
            assert old == after, (weight, tag)
        preserved[str(tag)] = sha(old if tag != 'head' else old[:8] + old[12:])
    old_legal = [n for n in before if n['id'] not in values]
    after_names = [dict(id=n.nameID, platform=n.platformID, encoding=n.platEncID, language=n.langID, text=n.toUnicode()) for n in candidate['name'].names]
    assert sorted(old_legal, key=lambda n: (n['id'], n['platform'], n['encoding'], n['language'], n['text'])) == sorted([n for n in after_names if n['id'] not in values], key=lambda n: (n['id'], n['platform'], n['encoding'], n['language'], n['text']))
    for n in after_names:
        if n['id'] in values:
            assert n['text'] == values[n['id']]
            assert not any((reserved in n['text'] for reserved in ('LXGW', '霞鹜', '霞鶩', '落霞孤鹜', '落霞孤鶩')))
    original.close()
    candidate.close()
    return (new, dict(internal_family=DERIVED_FAMILY, style=weight, postscript_name=values[6], name_policy=DERIVED_NAME_POLICY, changed_name_ids=sorted(values), preserved_non_name_table_hashes=preserved, head_checksum_adjustment_only=True, legal_name_records_preserved=True, old_sha256=sha(raw), new_sha256=sha(new)))

def visible(text):
    text = re.sub('<param=(?:Name|familyName)>', '亚麻乃雏', text)
    text = re.sub('<[^>]+>', '', text)
    text = text.replace('\\n', '').replace('\\r', '')
    return text

def final_chars(texts):
    result = {c for t in texts for c in visible(t) if c.isprintable()}
    result.update(map(chr, range(32, 127)))
    result.update('亚麻乃雏')
    p = ROOT / 'rich_text/glyphs.txt'
    if p.exists():
        result.update((c for c in p.read_text('utf8') if c.isprintable()))
    return result

def collect():
    out = []
    scenario = ROOT / 'story_final.jsonl'
    if not scenario.exists():
        raise ValueError('Final story reflow is required')
    with scenario.open(encoding='utf8') as f:
        out.extend((json.loads(l)['target'] for l in f if l.strip()))
    p = ROOT / 'native_ui/ui_ledger.jsonl'
    if p.exists():
        with p.open(encoding='utf8') as f:
            out.extend((json.loads(l).get('target', '') for l in f if l.strip()))
    else:
        p = ROOT / 'ui.jsonl'
        out.extend((json.loads(l)['source'] for l in p.read_text('utf8').splitlines()))
    return out

def font_sources():
    """Retain the entire BMP cmap for dynamic custom names, not just story Han."""
    record_path = OUT / 'source_fonts.json'
    if record_path.exists():
        reports = json.loads(record_path.read_text('utf8'))
        out = {}
        for weight in ('Light', 'Regular', 'Medium'):
            path = OUT / f'WenKai-{weight}-BMP.ttf'
            source = ROOT.parent / 'resources/fonts' / f'LXGWWenKai-{weight}.ttf'
            if not path.exists() or reports[weight]['source_sha256'] != sha(source.read_bytes()):
                break
            raw = path.read_bytes()
            if sha(raw) != reports[weight]['sha256']:
                break
            if reports[weight].get('internal_family') != DERIVED_FAMILY:
                raw, name_evidence = derive_internal_names(raw, weight)
                path.write_bytes(raw)
                reports[weight].update(bytes=len(raw), sha256=sha(raw), internal_family=DERIVED_FAMILY, internal_style=weight, derived_name_evidence=name_evidence)
            reports[weight].pop('objects', None)
            out[weight] = raw
        else:
            savejson(record_path, reports)
            return (out, reports)
    out = {}
    reports = {}
    for weight in ('Light', 'Regular', 'Medium'):
        path = ROOT.parent / 'resources/fonts' / f'LXGWWenKai-{weight}.ttf'
        font = TTFont(path)
        cmap = font.getBestCmap()
        keep = {u for u in cmap if 0 <= u <= 65535}
        opts = subset.Options()
        opts.notdef_glyph = True
        opts.notdef_outline = True
        opts.recommended_glyphs = True
        opts.layout_features = ['*']
        sub = subset.Subsetter(options=opts)
        sub.populate(unicodes=keep)
        sub.subset(font)
        sink = io.BytesIO()
        font.save(sink)
        raw = sink.getvalue()
        raw, name_evidence = derive_internal_names(raw, weight)
        candidate = TTFont(io.BytesIO(raw))
        actual = candidate.getBestCmap()
        assert set(actual) == keep
        assert all((candidate.getGlyphID(name) > 0 for name in actual.values()))
        out[weight] = raw
        reports[weight] = dict(source=str(path), source_sha256=sha(path.read_bytes()), bytes=len(raw), sha256=sha(raw), bmp_characters=len(actual), bmp_cjk=sum((13312 <= u <= 40959 for u in actual)), full_font_source=False, subset_policy='all original BMP cmap; no supplementary-plane glyphs', internal_family=DERIVED_FAMILY, internal_style=weight, derived_name_evidence=name_evidence)
        (OUT / f'WenKai-{weight}-BMP.ttf').write_bytes(raw)
        print('TTF', weight, len(raw), len(actual), flush=True)
    savejson(OUT / 'source_fonts.json', reports)
    return (out, reports)

def make_glyph_cache(weight, codes):
    path = OUT / f'WenKai-{weight}-BMP.ttf'
    tt = TTFont(path)
    cmap = tt.getBestCmap()
    font = ImageFont.truetype(str(path), POINT * SCALE)
    representatives = {}
    mapping = {}
    for c in sorted(codes):
        if ord(c) not in cmap:
            raise ValueError(f'WenKai {weight} has no {c!r} U+{ord(c):04X}')
        gid = tt.getGlyphID(cmap[ord(c)])
        assert gid > 0
        mapping[c] = gid
        representatives.setdefault(gid, c)
    tt.close()
    del tt, cmap
    gc.collect()
    cache_dir = OUT / f'glyphs_{weight}'
    cache_dir.mkdir(exist_ok=True)
    data_path = cache_dir / 'glyphs.json'
    cached = json.loads(data_path.read_text('utf8')) if data_path.exists() else {}
    result = {}
    for number, (gid, c) in enumerate(representatives.items(), 1):
        key = str(gid)
        if key in cached:
            row = cached[key]
            image = cache_dir / f'{gid}.png' if row['visible'] else None
            if image is not None:
                assert image.exists(), image
            result[gid] = (image, row['left'], row['top'], row['advance'])
            continue
        if not font.getmask(c, mode='L').getbbox():
            image = None
            l = t = 0.0
            adv = float(font.getlength(c) / SCALE)
        else:
            image, l, t, adv = raster_glyph(font, c)
            image.save(cache_dir / f'{gid}.png')
        cached[key] = dict(character=c, visible=image is not None, left=l, top=t, advance=adv, image_sha256=sha(image.tobytes()) if image else None)
        result[gid] = (cache_dir / f'{gid}.png' if image else None, l, t, adv)
        if image:
            image.close()
        if number % 400 == 0:
            savejson(data_path, cached)
            print('glyph', weight, number, '/', len(representatives), flush=True)
    savejson(data_path, cached)
    del font
    gc.collect()
    return (result, mapping)

def pack_atlas(glyphs, size=ATLAS_SIZE):
    atlas = Image.new('L', (size, size))
    x = y = row_h = 0
    rects = {}
    used = []
    free = []
    ordering = []
    for gid, (path, l, t, adv) in glyphs.items():
        if path is not None:
            with Image.open(path) as image:
                w, h = image.size
            ordering.append((gid, path, l, t, adv, w, h))
    ordering.sort(key=lambda row: (-row[-1], -row[-2], row[0]))
    for gid, path, l, t, adv, w, h in ordering:
        assert 0 < w < 90 and 0 < h < 90
        if x + w > size - 1:
            if x < size - 1:
                free.append((x, y, size - 1 - x, row_h))
            x = 0
            y += row_h
            row_h = 0
        if y + h > size - 1:
            raise ValueError('Native font atlas capacity exceeded')
        with Image.open(path) as image:
            atlas.paste(image, (x, size - y - h))
        rects[gid] = (x + PAD, y + PAD, w - 2 * PAD, h - 2 * PAD)
        used.append((x, y, w, h))
        row_h = max(row_h, h)
        x += w
    if x < size - 1:
        free.append((x, y, size - 1 - x, row_h))
    if y + row_h < size - 1:
        free.append((0, y + row_h, size - 1, size - 1 - y - row_h))
    assert all((w > 0 and h > 0 for _, _, w, h in free))
    for gid, (im, l, t, adv) in glyphs.items():
        if im is None:
            rects[gid] = (0, 0, 0, 0)
    return (atlas, rects, used, free)

def rewrite_font(original, source, glyphs, mapping, rects, used, free, size=ATLAS_SIZE, dynamic=True, fallback_override=None):
    q = locations(original)
    header = bytearray(original[:q['glyphs']])
    struct.pack_into('<II', header, q['cs'] + 24, size, size)
    assert struct.unpack_from('<iq', header, q['post'] + 24) == (0, 0)
    assert struct.unpack_from('<I', header, q['post'] + 40)[0] == 0
    struct.pack_into('<iq', header, q['post'] + 24, 0, source if dynamic else 0)
    struct.pack_into('<I', header, q['post'] + 40, 1 if dynamic else 0)
    gt = bytearray(struct.pack('<I', len(glyphs)))
    for gid, (im, l, t, adv) in sorted(glyphs.items()):
        if im is None:
            w = h = bx = by = 0.0
        else:
            with Image.open(im) as image:
                w = image.width - 2 * PAD
                h = image.height - 2 * PAD
            bx = l + PAD
            by = -t - PAD
        x, y, rw, rh = rects[gid]
        gt.extend(struct.pack('<I5f4if2i', gid, w, h, bx, by, adv, x, y, rw, rh, 1.0, 0, 0))
    ct = bytearray(struct.pack('<I', len(mapping)))
    for c, gid in sorted(mapping.items(), key=lambda row: ord(row[0])):
        ct.extend(struct.pack('<IIIf', 1, ord(c), gid, 1.0))
    atlas_refs = original[q['atlases']:q['suffix']]
    assert struct.unpack_from('<I', atlas_refs)[0] == 1
    suffix = bytearray(original[q['suffix']:q['used']])
    assert len(suffix) == 32
    struct.pack_into('<I', suffix, 4, 1 if dynamic else 0)
    struct.pack_into('<II', suffix, 16, size, size)
    assert struct.unpack_from('<II', suffix, 24) == (3, 4165)
    suffix.extend(struct.pack('<I', len(used)))
    for r in used:
        suffix.extend(struct.pack('<4i', *r))
    suffix.extend(struct.pack('<I', len(free)))
    for r in free:
        suffix.extend(struct.pack('<4i', *r))
    assert original[q['feature']:q['feature'] + 24] == bytes(24)
    rest = bytearray(original[q['feature']:])
    if fallback_override is not None:
        old_count = struct.unpack_from('<I', rest, 24)[0]
        assert old_count == len(fallback_override)
        for index, fid in enumerate(fallback_override):
            struct.pack_into('<iq', rest, 28 + index * 12, 0, fid)
    suffix.extend(rest)
    return bytes(header + gt + ct + atlas_refs + suffix)

def update_material(obj, weight):
    tree = obj.read_typetree()
    props = tree['m_SavedProperties']
    floats = dict(props['m_Floats'])
    colors = dict(props['m_Colors'])
    grad = floats['_GradientScale']
    ratio = floats['_ScaleRatioA']
    assert grad == 4 and ratio > 0
    old_dilate = floats['_FaceDilate'] * ratio * grad * 0.5
    old_stroke = floats['_OutlineWidth'] * ratio * grad
    stroke = max(old_stroke, 0.58)
    bold = {'Medium': 0.27, 'Regular': 0.28, 'Light': 0.14}[weight] + (stroke - old_stroke) * 0.5
    replacements = dict(_FaceDilate=(old_dilate + bold) / (ratio * grad * 0.5), _OutlineWidth=stroke / (ratio * grad), _TextureWidth=float(MATERIAL_SIZES[obj.path_id]), _TextureHeight=float(MATERIAL_SIZES[obj.path_id]))
    props['m_Floats'] = [(k, replacements.get(k, v)) for k, v in props['m_Floats']]
    obj.save_typetree(tree)
    return dict(material=obj.path_id, name=tree['m_Name'], weight=weight, gradient=grad, scale_ratio=ratio, original_dilate_at_30=old_dilate, original_stroke_at_30=old_stroke, extra_bold_at_30=bold, target_stroke_at_30=stroke, stored_updates=replacements)

def replace_font_source(obj, replacement):
    """Patch only Font.m_FontData, avoiding a 23 MB Python integer array."""
    original = obj.get_raw_data()
    tree = obj.read_typetree()
    old = bytes(tree['m_FontData'])
    pos = original.find(old)
    assert pos >= 4 and original.find(old, pos + 1) < 0
    assert struct.unpack_from('<I', original, pos - 4)[0] == len(old)
    old_end = pos + len(old) + 3 & ~3
    assert not any(original[pos + len(old):old_end])
    new = original[:pos - 4] + struct.pack('<I', len(replacement)) + replacement + b'\x00' * (-len(replacement) % 4) + original[old_end:]
    new_end = pos + len(replacement) + -len(replacement) % 4
    assert new[:pos - 4] == original[:pos - 4] and new[new_end:] == original[old_end:]
    obj.set_raw_data(new)
    report = dict(id=obj.path_id, old_font_sha256=sha(old), new_font_sha256=sha(replacement), raw_font_data_offset=pos, old_data_bytes=len(old), new_data_bytes=len(replacement), unrelated_prefix_suffix_unchanged=True)
    del tree, old, original
    gc.collect()
    return report

def build_fonts(env, texts):
    """Mutate a caller-owned resources.assets env; return independent stream bytes/report."""
    OUT.mkdir(exist_ok=True)
    source_raw, source_report = font_sources()
    obs = {o.path_id: o for o in env.objects}
    codes = final_chars(texts)
    by_weight = collections.defaultdict(set)
    for fid, w in WEIGHTS.items():
        by_weight[w].update(codes)
        by_weight[w].update((c for c in read_font(obs[fid])['chars'] if c.isprintable()))
    caches = {}
    for weight, required in by_weight.items():
        caches[weight] = make_glyph_cache(weight, required)
        print('cache complete', weight, len(caches[weight][0]), flush=True)
    stream = bytearray((DATA / 'resources.assets.resS').read_bytes())
    initial_stream = bytes(stream)
    fonts_report = []
    modified = set()
    for fid, weight in WEIGHTS.items():
        obj = obs[fid]
        original = obj.get_raw_data()
        f = read_font(obj)
        q = locations(original)
        dynamic = fid in DYNAMIC_FACES
        size = ATLAS_SIZE if dynamic else 64
        individual = {*(c for c in f['chars'] if c.isprintable())}
        if dynamic:
            individual.update(codes)
        full_cache, full_map = caches[weight]
        mapping = {c: full_map[c] for c in individual}
        glyphs = {gid: full_cache[gid] for gid in set(mapping.values())}
        atlas, rects, used, free = pack_atlas(glyphs, size)
        intended = atlas.tobytes()
        texture = obs[f['texture_id']]
        tree = texture.read_typetree()
        old_stream = tree['m_StreamData'].copy()
        assert old_stream['path'] == 'resources.assets.resS'
        old_data = initial_stream[old_stream['offset']:old_stream['offset'] + old_stream['size']]
        assert tree['m_TextureFormat'] == 1 and tree['m_MipCount'] == 1
        if tree['m_Width'] == size:
            assert tree['m_Height'] == size and old_stream['size'] == len(intended)
            blob = encode_alpha8(intended, tree, int(obj.assets_file.target_platform), expected_stream_size=len(intended))
            start = old_stream['offset']
            stream[start:start + len(blob)] = blob
        else:
            template = obs[30].read_typetree()
            tree['m_Width'] = tree['m_Height'] = size
            tree['m_CompleteImageSize'] = size * size
            tree['m_PlatformBlob'] = template['m_PlatformBlob'].copy()
            blob = encode_alpha8(intended, tree, int(obj.assets_file.target_platform), expected_stream_size=len(intended))
            start = len(stream)
            assert start % 16 == 0
            stream.extend(blob)
            tree['m_StreamData'] = dict(offset=start, size=len(blob), path='resources.assets.resS')
        texture.save_typetree(tree)
        old_fallback_count = struct.unpack_from('<I', original, q['feature'] + 24)[0]
        old_fallbacks = [struct.unpack_from('<q', original, q['feature'] + 32 + i * 12)[0] for i in range(old_fallback_count)]
        fallback_override = None
        if fid == 67:
            assert old_fallback_count == 2
            fallback_override = [71, 69]
        candidate = rewrite_font(original, SOURCES[fid], glyphs, mapping, rects, used, free, size=size, dynamic=dynamic, fallback_override=fallback_override)
        obj.set_raw_data(candidate)
        atlas.save(OUT / f'atlas_{fid}_{weight}.png', optimize=True)
        fonts_report.append(dict(font_id=fid, old_name=f['name'], target_weight=weight, source_font_id=SOURCES[fid], original_mode=struct.unpack_from('<I', original, q['post'] + 40)[0], target_mode=1 if dynamic else 0, multi_atlas=dynamic, original_fallbacks=old_fallbacks, target_fallbacks=fallback_override if fallback_override is not None else old_fallbacks, final_character_coverage='direct atlas and dynamic BMP TTF' if dynamic else 'source fallback 70/69' if fid == 66 else 'Regular fallback 71/69', original_source_font=struct.unpack_from('<iq', original, q['post'] + 24), texture_id=f['texture_id'], original_stream=old_stream, stream_offset=start, stream_size=len(blob), original_atlas_sha256=sha(old_data), alpha_sha256=sha(intended), encoded_sha256=sha(blob), source_object_sha256=sha(original), candidate_object_sha256=sha(candidate), character_count=len(mapping), glyph_count=len(glyphs), required_final_characters=len(codes), glyphs={c: dict(gid=mapping[c], advance=glyphs[mapping[c]][3], rect=rects[mapping[c]]) for c in sorted(mapping)}))
        modified.update((fid, f['texture_id']))
        print('font complete', fid, weight, len(mapping), len(glyphs), flush=True)
        atlas.close()
        del atlas, intended, blob, tree
        gc.collect()
    for fid, weight in SOURCE_WEIGHTS.items():
        obj = obs[fid]
        source_info = replace_font_source(obj, source_raw[weight])
        modified.add(fid)
        source_report[weight].setdefault('objects', []).append(source_info)
    materials = [update_material(obs[mid], w) for mid, w in MATERIAL_WEIGHTS.items()]
    modified.update(MATERIAL_WEIGHTS)
    report = dict(fonts=fonts_report, sources=source_report, materials=materials, modified_objects=sorted(modified), required_characters=''.join(sorted(codes)), runtime_tested=False, face_metric_policy='all original stored TMP FaceInfo numeric metrics retained; 66/67 keep sparse primary caches to preserve actual fallback line metrics', input_name_policy='66 stays Static with original 70/69 fallbacks; 70 Dynamic source TTF retains every original BMP cmap glyph', original_stream_bytes=len(initial_stream), candidate_stream_bytes=len(stream), preview_correction='CreationSettings sampling mode was previously labelled as atlas population mode; all source TMP assets are Static and have null Font source pointers. Original IBM CJK uses ZenKaku font 70 fallback. Approved original preview is retained as history.')
    savejson(OUT / 'font_build_report.json', report)
    return (bytes(stream), report)

def main():
    env = UnityPy.load(str(DATA / 'resources.assets'))
    stream, report = build_fonts(env, collect())
    candidate = OUT / 'candidate'
    candidate.mkdir(exist_ok=True)
    (candidate / 'resources.assets.resS').write_bytes(stream)
    (candidate / 'resources.assets').write_bytes(env.file.save())
    print('saved', candidate, flush=True)
if __name__ == '__main__':
    main()
