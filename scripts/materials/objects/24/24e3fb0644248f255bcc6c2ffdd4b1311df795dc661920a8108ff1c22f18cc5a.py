"""Bake approved five native faces. Keep unused original glyphs as explicit fallback."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
import json
import struct
import math
import hashlib
from functools import lru_cache
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from PIL import Image, ImageFont, ImageDraw
from fontTools.ttLib import TTFont
import yamiiro_cz_font as cz
from yamiiro_repack_proof import repack
from build_font_preview import FACES, SAMPLE, SCALE, disk_erode
from native_supplements import SUPPLEMENTS
from progress import log
OUT = WORK / 'fonts_ready'
ROOT = WORK / 'resources/font_switch_1920'

def sha(data):
    return hashlib.sha256(data).hexdigest()

@lru_cache(maxsize=96)
def font_for(face, size):
    return ImageFont.truetype(str(FACES[face]['font']), round(size * FACES[face]['raster_ratio'] * SCALE))

def raw_mask(char, size, face):
    spec = FACES[face]
    margin = size
    canvas = Image.new('L', (size * 3 * SCALE, size * 3 * SCALE))
    ImageDraw.Draw(canvas).text((margin * SCALE, (margin + size * spec['baseline_ratio']) * SCALE), char, font=font_for(face, size), fill=255, anchor='ls', stroke_width=round(size * spec['stroke_ratio'] * SCALE), stroke_fill=255)
    if spec['x_scale'] != 1:
        xs = spec['x_scale']
        bounds = canvas.getbbox()
        if bounds:
            origin = margin * SCALE
            roi = (max(0, math.floor(origin + (bounds[0] - origin) * xs) - 3), max(0, bounds[1] - 3), min(canvas.width, math.ceil(origin + (bounds[2] - origin) * xs) + 3), min(canvas.height, bounds[3] + 3))
            transformed = canvas.transform((roi[2] - roi[0], roi[3] - roi[1]), Image.Transform.AFFINE, (1 / xs, 0, origin * (1 - 1 / xs) + roi[0] / xs, 0, 1, roi[1]), resample=Image.Resampling.BICUBIC)
            canvas = Image.new('L', canvas.size)
            canvas.paste(transformed, roi[:2])
    if spec['erode_ratio']:
        radius = size * spec['erode_ratio'] * SCALE
        bounds = canvas.getbbox()
        if bounds:
            pad = math.ceil(radius) + 1
            roi = (max(0, bounds[0] - pad), max(0, bounds[1] - pad), min(canvas.width, bounds[2] + pad), min(canvas.height, bounds[3] + pad))
            ink = disk_erode(canvas.crop(roi), radius)
            canvas = Image.new('L', canvas.size)
            canvas.paste(ink, roi[:2])
    dx = round(size * spec['x_origin_ratio'] * SCALE)
    return (canvas, margin * SCALE - dx, margin * SCALE)

def build_size(size, info_raw, required, cmaps):
    nominal, old_cell, old_count, shape, draw, indexes, metrics = cz.read_info(info_raw)
    assert nominal == size and shape == 8
    sources = {}
    for face in FACES:
        filename = f'FONT_{face}.PAK'
        raw = (ROOT / filename).read_bytes()
        directory = cz.pak(raw)
        member = next((n for n in directory['names'] if n.endswith(str(size))))
        prefix, image, chunks = cz.read_cz(cz.member(ROOT / filename, member))
        sources[face] = (member, prefix, image, chunks)
    available = set.intersection(*(set((chr(c) for c in cmap)) for cmap in cmaps.values()))
    missing = required - available
    assert all((indexes[ord(c)] for c in missing)), ''.join(sorted(missing))
    replace = sorted((c for c in required & available if not c.isspace()))
    added = [c for c in replace if not indexes[ord(c)]]
    count = old_count + len(added)
    assert count < 32768
    for i, char in enumerate(added, old_count):
        indexes[ord(char)] = i
        draw.extend(bytes(3))
    tile_cell = max(old_cell, math.ceil(size * 1.7) + 2)
    width = 100 * tile_cell
    height = math.ceil(count / 100) * tile_cell + 2
    atlases = {f: Image.new('L', (width, height)) for f in FACES}
    for face, (_, prefix, old_image, _) in sources.items():
        for i in range(old_count):
            tile = old_image.crop((i % 100 * old_cell, i // 100 * old_cell, i % 100 * old_cell + old_cell, i // 100 * old_cell + old_cell))
            atlases[face].paste(tile, (i % 100 * tile_cell, i // 100 * tile_cell))
    quantizers = {}
    for face, (_, prefix, _, _) in sources.items():
        alpha = list(prefix[-1021::4])
        assert alpha == sorted(alpha) and alpha[0] == 0 and (alpha[-1] == 255)
        quantizers[face] = [min(range(256), key=lambda i: abs(alpha[i] - v)) for v in range(256)]
    clipping = []
    geometry = {}
    for ordinal, char in enumerate(replace):
        masks = {face: raw_mask(char, size, face) for face in FACES}
        bounds = []
        for face, (mask, ox, oy) in masks.items():
            box = mask.getbbox()
            if box:
                bounds.append((face, (box[0] - ox) / SCALE, (box[1] - oy) / SCALE, (box[2] - ox) / SCALE, (box[3] - oy) / SCALE))
        if not bounds:
            assert char in '\u3000\xa0', (char, 'empty raster')
            continue
        low_x = min((b[1] for b in bounds))
        high_x = max((b[3] for b in bounds))
        low_y = min((b[2] for b in bounds))
        high_y = max((b[4] for b in bounds))
        left = min(0, math.floor(low_x))
        guard = math.ceil(size * 0.25)
        approved_char = char in SAMPLE and size in (24, 48)
        dy = 0 if approved_char else -guard
        frame_y = dy
        sample_height = tile_cell - 1
        assert low_y >= frame_y and high_y <= frame_y + sample_height, (char, size, low_y, high_y)
        original_index = indexes[ord(char)]
        old_advance = draw[original_index * 3 + 1] if original_index < old_count else 0
        cjk = ord(char) >= 11904 or char in SAMPLE
        if cjk:
            advance = max(size, math.ceil(high_x - left))
        else:
            lengths = [font_for(face, size).getlength(char) / SCALE * FACES[face]['x_scale'] for face in FACES]
            advance = max(math.ceil(max(lengths)), math.ceil(high_x - left))
        assert 0 < advance < 128 and advance + 1 < tile_cell and (-128 < dy < 128)
        if approved_char:
            assert left == 0 and dy == 0 and (advance == size)
        draw[original_index * 3:original_index * 3 + 3] = bytes((0, advance, dy % 256))
        metrics[ord(char) * 2 + 1] = advance
        geometry[char] = {'advance': advance, 'dy': dy, 'x_frame': left}
        for face, (mask, ox, oy) in masks.items():
            box = (ox + left * SCALE, round(oy + frame_y * SCALE), ox + (left + advance) * SCALE, round(oy + (frame_y + sample_height) * SCALE))
            tile = mask.crop(box).resize((advance, sample_height), Image.Resampling.LANCZOS).point(quantizers[face])
            if approved_char:
                from build_font_preview import raster
                approved_mask, outside = raster(char, size, FACES[face])
                assert not outside
                tile = Image.new('L', (advance, sample_height))
                tile.paste(approved_mask.point(quantizers[face]), (0, 0))
            x, y = (original_index % 100 * tile_cell, original_index // 100 * tile_cell)
            atlases[face].paste(0, (x, y, x + tile_cell, y + tile_cell))
            atlases[face].paste(tile, (x + 1, y + 1))
        if ordinal % 600 == 0:
            print('RASTER', size, ordinal, len(replace), flush=True)
    header = struct.pack('<4H', size, tile_cell, 100, count)
    new_info = header + bytes(draw) + struct.pack('<65536H', *indexes) + bytes(metrics)
    assert cz.read_info(new_info)[5] == indexes
    out_size = OUT / f'size{size}'
    out_size.mkdir(exist_ok=True)
    (out_size / f'info{size}').write_bytes(new_info)
    samples = []
    approved = json.loads((WORK / 'font_preview_v2/font_preview_manifest.json').read_text('utf-8'))
    for face, (member, prefix, _, chunks) in sources.items():
        raw = cz.write_cz(prefix, atlases[face], chunks)
        (out_size / f'{face}.cz2').write_bytes(raw)
        _, actual, _ = cz.read_cz(raw)
        assert actual.tobytes() == atlases[face].tobytes()
        if size in (24, 48):
            record = next((r for r in approved['native_samples'] if r['face'] == face and r['size'] == size))
            alpha = list(prefix[-1021::4])
            for char_record in record['candidate_records']:
                char = char_record['char']
                i = indexes[ord(char)]
                x, y = (i % 100 * tile_cell + 1, i // 100 * tile_cell + 1)
                tile = actual.crop((x, y, x + size, y + size)).point(alpha)
                assert sha(tile.tobytes()) == char_record['alpha_sha256'], (face, size, char)
                assert list(draw[i * 3:i * 3 + 3]) == char_record['draw']
                samples.append({'face': face, 'size': size, 'char': char, 'alpha_sha256': sha(tile.tobytes())})
    result = {'sampler_revision': 2, 'size': size, 'cell': tile_cell, 'count': count, 'added': len(added), 'required': len(required), 'rendered': len(geometry), 'retained_native_exceptions': clipping, 'original_for_cmap_gaps': ''.join(sorted(missing)), 'samples': samples, 'geometry': geometry, 'members': {f: s[0] for f, s in sources.items()}}
    (out_size / 'proof.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    log(f'完整字库已生成并回读{size}档五套字体；所需{len(required)}字符，新增{len(added)}字形。')
    return result
if __name__ == '__main__':
    assert json.loads((WORK / 'font_approval.json').read_text('utf-8'))['approved']
    OUT.mkdir(exist_ok=True)
    cz.load_codec(WORK / 'cz2_codec.dll')
    required = set((WORK / 'text_audit/required_preflight_chars.txt').read_text('utf-8')) - {'�'}
    required.update((c for s in SUPPLEMENTS.values() for c in s if ord(c) >= 32))
    required.update('从序章开始菲恩第三章开始莉卡')
    required.discard('\u200b')
    assert all((32 <= ord(c) < 65536 for c in required))
    cmaps = {}
    for face, spec in FACES.items():
        with TTFont(spec['font']) as font:
            cmaps[face] = font.getBestCmap()
    info_pak = (ROOT / 'FONT__INFO.PAK').read_bytes()
    results = []
    for member in cz.pak(info_pak)['names']:
        size = int(member[4:])
        if len(sys.argv) > 1 and size != int(sys.argv[1]):
            continue
        cached = OUT / f'size{size}/proof.json'
        if cached.exists() and json.loads(cached.read_text('utf-8')).get('sampler_revision') == 2:
            results.append(json.loads(cached.read_text('utf-8')))
        else:
            results.append(build_size(size, cz.member(ROOT / 'FONT__INFO.PAK', member), required, cmaps))
    if len(sys.argv) > 1:
        sys.exit(0)
    replacements = {f'FONT_{face}.PAK': {} for face in FACES}
    replacements['FONT__INFO.PAK'] = {}
    for result in results:
        size = result['size']
        folder = OUT / f'size{size}'
        replacements['FONT__INFO.PAK'][f'info{size}'] = (folder / f'info{size}').read_bytes()
        for face in FACES:
            replacements[f'FONT_{face}.PAK'][result['members'][face]] = (folder / f'{face}.cz2').read_bytes()
    hashes = {}
    for filename, changes in replacements.items():
        data = repack((ROOT / filename).read_bytes(), changes)
        (OUT / filename).write_bytes(data)
        hashes[filename] = sha(data)
    proof = {'sizes': results, 'pak_sha256': hashes, 'required_chars': ''.join(sorted(required)), 'runtime_tested': False, 'approved_sample_count': sum((len(r['samples']) for r in results))}
    (OUT / 'proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print('ALL FONTS READY', hashes, flush=True)
