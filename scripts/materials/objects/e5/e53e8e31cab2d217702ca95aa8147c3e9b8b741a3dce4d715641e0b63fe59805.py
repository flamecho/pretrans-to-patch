"""Build only sideA v1.0.1 TMP3/Unity2022 native font resources."""
from pathlib import Path
import argparse, collections, gc, hashlib, io, json, math, re, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'font_layout')]
from source_inventory import ROOT, SKILL
sys.path.insert(0, str(SKILL / 'pretrans-to-patch/scripts'))
from font_preview import target_sample as raster_glyph, POINT, PAD, SCALE
from inventory import font as read_font
from font_struct import locations
from switch_alpha8 import encode_alpha8
from PIL import Image, ImageFont
from fontTools import subset
from fontTools.ttLib import TTFont
import UnityPy
OUT = ROOT / 'font_layout'
DATA = ROOT / 'romfs_v101/Data'
WEIGHTS = {63: 'Medium', 64: 'Regular', 65: 'Light', 66: 'Regular', 67: 'Medium', 68: 'Regular', 72: 'Regular'}
SOURCES = {63: 60, 64: 60, 65: 59, 66: 58, 67: 62, 68: 61, 72: 58}
SOURCE_WEIGHTS = {58: 'Regular', 59: 'Light', 60: 'Medium', 61: 'Regular', 62: 'Medium'}
MATERIAL_WEIGHTS = {1: 'Regular', 2: 'Medium', 3: 'Regular', 4: 'Medium', 5: 'Regular', 6: 'Light', 7: 'Medium', 8: 'Medium', 9: 'Medium', 10: 'Light', 11: 'Light', 13: 'Regular', 14: 'Regular', 21: 'Regular'}
MATERIAL_SIZES = {m: 64 if m in (2, 3, 5, 7, 8, 9) else 4096 for m in MATERIAL_WEIGHTS}
DYNAMIC_FACES = {65, 67, 68, 72}
ATLAS_SIZE = 4096
DERIVED_FAMILY = 'SideA WenKai'
DERIVED_NAME_POLICY = 'game-embedded BMP subset; name table renamed without reserved family names'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def savejson(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def derive_internal_names(raw, weight):
    """Only rename the SFNT name table; preserve outlines and all layout tables."""
    values = {1: DERIVED_FAMILY, 2: weight, 3: f'{DERIVED_FAMILY} {weight};20261202;BMP', 4: f'{DERIVED_FAMILY} {weight}', 6: f'SideAWenKai-{weight}', 16: DERIVED_FAMILY, 17: weight, 18: f'{DERIVED_FAMILY} {weight}', 21: DERIVED_FAMILY, 22: weight, 25: 'SideAWenKai'}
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
        font = TTFont(path, recalcTimestamp=False)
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
        if x + w > size:
            if x < size:
                free.append((x, y, size - x, row_h))
            x = 0
            y += row_h
            row_h = 0
        if y + h > size:
            raise ValueError('Native font atlas capacity exceeded')
        with Image.open(path) as image:
            atlas.paste(image, (x, size - y - h))
        rects[gid] = (x + PAD, y + PAD, w - 2 * PAD, h - 2 * PAD)
        used.append((x, y, w, h))
        row_h = max(row_h, h)
        x += w
    if x < size:
        free.append((x, y, size - x, row_h))
    if y + row_h < size:
        free.append((0, y + row_h, size, size - y - row_h))
    assert all((w > 0 and h > 0 for _, _, w, h in free))
    for gid, (im, l, t, adv) in glyphs.items():
        if im is None:
            rects[gid] = (0, 0, 0, 0)
    return (atlas, rects, used, free)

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

def visible(text):
    text = re.sub('<param=(?:name|familyName)>', '雏有村', text)
    text = re.sub('<[^>]+>', '', text)
    return text.replace('\\n', '').replace('\\r', '')

def final_chars(texts):
    result = {c for text in texts for c in visible(text) if c.isprintable()}
    result.update(map(chr, range(32, 127)))
    result.update('雏有村')
    for rel in ('story_intake/glyphs.txt', 'rich_text/glyphs.txt', 'native_ui/extra_glyphs.txt'):
        p = ROOT / rel
        if p.exists():
            result.update((c for c in p.read_text('utf8') if c.isprintable()))
    return result

def collect():
    texts = []
    inputs = []
    story = ROOT / 'story_final.jsonl'
    if not story.exists():
        story = ROOT / 'story_intake/story_ledger.jsonl'
    if not story.exists():
        story = ROOT / 'story_intake/matching_candidates.jsonl'
    for rel in (story, ROOT / 'native_ui/ui_ledger.jsonl', ROOT / 'native_ui/static_widget_candidates.json'):
        if not rel.exists():
            continue
        raw = rel.read_bytes()
        inputs.append(dict(path=str(rel), sha256=sha(raw)))
        if rel.suffix == '.jsonl':
            rows = [json.loads(line) for line in raw.decode('utf8').splitlines() if line.strip()]
        else:
            obj = json.loads(raw)
            rows = obj if isinstance(obj, list) else []
        for row in rows:
            if isinstance(row.get('target'), str):
                texts.append(row['target'])
            elif row.get('candidates'):
                texts.extend((x['target'] for x in row['candidates'] if x.get('target')))
            elif isinstance(row.get('source'), str):
                texts.append(row['source'])
    savejson(OUT / 'input_text_snapshot.json', dict(inputs=inputs, story_final=story.name == 'story_final.jsonl', story_approved=story.name == 'story_ledger.jsonl'))
    return texts

def rewrite_font(original, source, glyphs, mapping, rects, used, free, size, dynamic):
    q = locations(original)
    header = bytearray(original[:q['glyphs']])
    assert struct.unpack_from('<iq', header, q['source']) == (0, 0)
    assert struct.unpack_from('<I', header, q['mode'])[0] == 0
    struct.pack_into('<iq', header, q['source'], 0, source if dynamic else 0)
    struct.pack_into('<I', header, q['mode'], int(dynamic))
    table = bytearray(struct.pack('<I', len(glyphs)))
    for gid, (image, left, top, advance) in sorted(glyphs.items()):
        if image is None:
            w = h = bx = by = 0.0
        else:
            with Image.open(image) as im:
                w = im.width - 2 * PAD
                h = im.height - 2 * PAD
            bx = left + PAD
            by = -top - PAD
        x, y, rw, rh = rects[gid]
        table.extend(struct.pack('<I5f4if2i', gid, w, h, bx, by, advance, x, y, rw, rh, 1.0, 0, 0))
    table.extend(struct.pack('<I', len(mapping)))
    for char, gid in sorted(mapping.items(), key=lambda row: ord(row[0])):
        table.extend(struct.pack('<IIIf', 1, ord(char), gid, 1.0))
    refs = original[q['atlases']:q['suffix']]
    suffix = bytearray(original[q['suffix']:q['used']])
    assert len(suffix) == 12
    struct.pack_into('<I', suffix, 4, int(dynamic))
    suffix.extend(struct.pack('<I', len(used)))
    for rect in used:
        suffix.extend(struct.pack('<4i', *rect))
    suffix.extend(struct.pack('<I', len(free)))
    for rect in free:
        suffix.extend(struct.pack('<4i', *rect))
    remainder = bytearray(original[q['legacy']:])
    struct.pack_into('<II', remainder, q['dimensions'] - q['legacy'], size, size)
    cs = q['creation_numbers'] - q['legacy']
    struct.pack_into('<II', remainder, cs + 16, size, size)
    return bytes(header + table + refs + suffix + remainder)

def build_fonts(env, texts):
    """Modify caller's resources env and return streamed texture bytes plus evidence."""
    OUT.mkdir(exist_ok=True)
    source_raw, source_report = font_sources()
    obs = {o.path_id: o for o in env.objects}
    codes = final_chars(texts)
    by_weight = collections.defaultdict(set)
    for fid, weight in WEIGHTS.items():
        by_weight[weight].update(codes)
        by_weight[weight].update(read_font(obs[fid])['chars'])
    cache = {}
    for weight, required in by_weight.items():
        cache[weight] = make_glyph_cache(weight, required)
        print('cache complete', weight, len(cache[weight][0]), flush=True)
    original_stream = (DATA / 'resources.assets.resS').read_bytes()
    stream = bytearray(original_stream)
    fonts = []
    modified = set()
    for fid, weight in WEIGHTS.items():
        obj = obs[fid]
        old = obj.get_raw_data()
        face = read_font(obj)
        q = locations(old)
        dynamic = fid in DYNAMIC_FACES
        size = ATLAS_SIZE if dynamic else face['atlas_width']
        individual = set(face['chars'])
        if dynamic:
            individual.update(codes)
        cached, mapped = cache[weight]
        mapping = {c: mapped[c] for c in individual}
        glyphs = {gid: cached[gid] for gid in set(mapping.values())}
        tight_tiles = {}
        if fid == 66:
            tight_dir = OUT / 'auxiliary66_tiles'
            tight_dir.mkdir(exist_ok=True)
            compact = {}
            for gid, (path, left, top, advance) in glyphs.items():
                with Image.open(path) as image:
                    x0, y0, x1, y1 = image.getbbox()
                    bounds = (max(0, x0 - 2), max(0, y0 - 2), min(image.width, x1 + 2), min(image.height, y1 + 2))
                    tile = image.crop(bounds)
                assert tile.width > 2 * PAD and tile.height > 2 * PAD
                tile_path = tight_dir / f'{gid}.png'
                tile.save(tile_path)
                compact[gid] = (tile_path, left + bounds[0], top + bounds[1], advance)
                tight_tiles[str(gid)] = dict(bounds=bounds, left=left + bounds[0], top=top + bounds[1], image_sha256=sha(tile.tobytes()))
                tile.close()
            glyphs = compact
        atlas, rects, used, free = pack_atlas(glyphs, size)
        intended = atlas.tobytes()
        tex = obs[face['texture_id']]
        tree = tex.read_typetree()
        old_stream = tree['m_StreamData'].copy()
        assert tree['m_TextureFormat'] == 1 and tree['m_MipCount'] == 1
        assert tree['m_Height'] == tree['m_Width'] == face['atlas_width']
        assert old_stream['path'] == 'resources.assets.resS'
        start = old_stream['offset']
        old_blob = original_stream[start:start + old_stream['size']]
        if size != tree['m_Width']:
            template = obs[29].read_typetree()
            assert template['m_Width'] == template['m_Height'] == 4096
            tree['m_Width'] = tree['m_Height'] = size
            tree['m_CompleteImageSize'] = size * size
            tree['m_PlatformBlob'] = template['m_PlatformBlob'].copy()
            start = len(stream)
            assert start % 16 == 0
            tree['m_StreamData'] = dict(offset=start, size=size * size, path='resources.assets.resS')
        blob = encode_alpha8(intended, tree, int(obj.assets_file.target_platform), expected_stream_size=len(intended))
        if start == len(stream):
            stream.extend(blob)
        else:
            assert old_stream['size'] == len(blob)
            stream[start:start + len(blob)] = blob
        tex.save_typetree(tree)
        candidate = rewrite_font(old, SOURCES[fid], glyphs, mapping, rects, used, free, size, dynamic)
        obj.set_raw_data(candidate)
        atlas.save(OUT / f'atlas_{fid}_{weight}.png', optimize=True)
        fonts.append(dict(font_id=fid, original_name=face['name'], target_weight=weight, source_font_id=SOURCES[fid], target_mode=int(dynamic), multi_atlas=dynamic, original_fallbacks=face['fallbacks'], original_faceinfo_sha256=sha(old[q['face']:q['glyphs']]), texture_id=face['texture_id'], original_stream=old_stream, stream_offset=start, stream_size=len(blob), width=size, height=size, original_atlas_sha256=sha(old_blob), alpha_sha256=sha(intended), encoded_sha256=sha(blob), source_object_sha256=sha(old), candidate_object_sha256=sha(candidate), compact_zero_margin_tiles=tight_tiles, character_count=len(mapping), glyph_count=len(glyphs), required_final_characters=len(codes), glyphs={c: dict(gid=mapping[c], advance=glyphs[mapping[c]][3], rect=rects[mapping[c]]) for c in sorted(mapping)}))
        modified.update((fid, face['texture_id']))
        atlas.close()
        del atlas, intended, blob, tree
        gc.collect()
        print('font complete', fid, weight, len(mapping), len(glyphs), flush=True)
    for fid, weight in SOURCE_WEIGHTS.items():
        info = replace_font_source(obs[fid], source_raw[weight])
        source_report[weight].setdefault('objects', []).append(info)
        modified.add(fid)
    materials = [update_material(obs[mid], weight) for mid, weight in MATERIAL_WEIGHTS.items()]
    modified.update(MATERIAL_WEIGHTS)
    report = dict(fonts=fonts, sources=source_report, materials=materials, modified_objects=sorted(modified), required_characters=''.join(sorted(codes)), required_characters_sha256=sha(''.join(sorted(codes)).encode('utf8')), runtime_tested=False, original_stream_bytes=len(original_stream), candidate_stream_bytes=len(stream), face_metric_policy='all original TMP3 FaceInfo preserved;63/64 sparse Static so real CJK uses original67/68 fallback metrics', auxiliary66_policy='keep original three symbols static;only reached after full character67/68 fallback and has no direct widget consumer', input_name_policy='67/68/72 dynamic with completeBMP source;63/64 static fallback chain;65 dynamic Light;all seven original glyph sets replaced')
    savejson(OUT / 'font_build_report.json', report)
    return (bytes(stream), report)

def main():
    env = UnityPy.load(str(DATA / 'resources.assets'))
    stream, report = build_fonts(env, collect())
    candidate = OUT / 'candidate'
    candidate.mkdir(exist_ok=True)
    (candidate / 'resources.assets.resS').write_bytes(stream)
    (candidate / 'resources.assets').write_bytes(env.file.save())
    savejson(OUT / 'candidate_hashes.json', dict(files=[dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p.read_bytes())) for p in sorted(candidate.iterdir()) if p.is_file()], required_characters_sha256=report['required_characters_sha256'], runtime_tested=False))
    print('saved', candidate, flush=True)
if __name__ == '__main__':
    main()
