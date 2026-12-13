"""Bake approved fonts; preserve indices, sample records, and untouched source glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from collections import Counter
import math
import os
import time
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from project import *
SKILL = Path(_ptp_config.value('input_e12df0a65d'))
sys.path.insert(0, str(SKILL))
from _lib.uf_font import Font, read_font, write_font, utf8key
from _lib.indexed_uf import decode_glyph
from preview_raster import bake_glyph_round, GlyphClippingError
_PROFILE = None
_PALETTE = None

def initialize(profile, palette):
    global _PROFILE, _PALETTE
    _PROFILE = profile
    _PALETTE = palette
    os.environ['OMP_NUM_THREADS'] = '1'
    os.environ['OPENBLAS_NUM_THREADS'] = '1'

def bake(task):
    char, width, height = task
    p = _PROFILE
    raster = p['raster_size']
    if ord(char) < 128:
        raster = min(raster, 22 if height == 48 else 19)
    width = max(width, math.ceil(raster + 2 * (p['outline'] + p['embolden']) + 2)) if ord(char) < 128 else width
    adjustments = []
    for attempt in range(3):
        try:
            payload = bake_glyph_round(char, p['font'], width, height, _PALETTE, raster_size=raster, baseline=p['baseline'], embolden=p['embolden'], outline=p['outline'], supersample=16, edge_softness=p['edge_softness'], fill_softness=p['fill_softness'], thinning=p['thinning'], thinning_mode='circle', x_offset=p['x_offset'])
            break
        except GlyphClippingError as error:
            x0, y0, x1, y1 = error.bounds
            if y0 < 0:
                return {'char': char, 'error': str(error), 'bounds': error.bounds, 'cell': [width, height]}
            if x0 < 0 or x1 > width:
                add = math.ceil(2 * max(-x0, x1 - width, 0)) + 2
                adjustments.append({'axis': 'horizontal', 'before': width, 'after': width + add, 'bounds': error.bounds})
                width += add
            if y1 > height:
                new = math.ceil(y1) + 1
                adjustments.append({'axis': 'bottom', 'before': height, 'after': new, 'bounds': error.bounds})
                height = new
    else:
        return {'char': char, 'error': 'cannot fit after transparent storage expansion'}
    return {'char': char, 'width': width, 'height': height, 'payload': payload, 'raster': raster, 'adjustments': adjustments}

def remap_original(glyph, before, after):
    width, height, data = glyph
    old = np.asarray(before, dtype=np.int16)
    new = np.asarray(after, dtype=np.int16)
    a = old[:, 3:4] / 255.0
    b = new[:, 3:4] / 255.0
    x = np.concatenate((old[:, :3] * a, old[:, 3:4]), axis=1)
    y = np.concatenate((new[:, :3] * b, new[:, 3:4]), axis=1)
    lut = np.argmin(((x[:, None, :] - y[None, :, :]) ** 2).sum(axis=2), axis=1).astype(np.uint8)
    raw = np.frombuffer(data, dtype=np.uint8)
    remap = lut[raw >> 4] << 4 | lut[raw & 15]
    return (width, height, remap.tobytes())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font', required=True, choices=('advfont.ffu', 'advfont2.ffu', 'sysfont.ffu'))
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    approved = load(WORK / 'font_preview_v2/approval.json')
    proof = load(WORK / 'font_preview_v2/preview_proof.json')
    assert approved['approved'] and approved['proof_sha256'] == sha((WORK / 'font_preview_v2/preview_proof.json').read_bytes())
    p, = [r for r in proof['profiles'] if r['name'] == args.font]
    required = load(WORK / 'text/required_characters.json')['characters']
    original = (WORK / 'font_analysis' / args.font).read_bytes()
    source = read_font(original)
    with TTFont(p['font']) as face:
        cmap = face.getBestCmap()
    missing = ''.join((c for c in required if ord(c) not in cmap))
    retained_native = []
    if missing and args.font == 'advfont2.ffu' and (missing == 'ヴ'):
        corpus = ''.join((r['text'] for r in load(WORK / 'text/frozen_pages.json')))
        corpus += ''.join((r['target'] for r in load(WORK / 'text/supplements.json')))
        assert missing not in corpus and utf8key(missing) in source.mapping
        retained_native = [missing]
    elif missing:
        raise ValueError('Missing candidate glyphs: ' + repr(missing))
    sample = (WORK / 'font_preview_v2' / args.font).read_bytes()
    preview = read_font(sample)
    assert write_font(source) == original
    pal_before = [tuple(source.prefix[8 + i * 4:12 + i * 4]) for i in range(16)]
    pal_after = [tuple(preview.prefix[8 + i * 4:12 + i * 4]) for i in range(16)]
    font = Font(source.header, preview.prefix, source.footer, [remap_original(g, pal_before, pal_after) if pal_before != pal_after else g for g in source.glyphs], dict(source.mapping))
    tasks = []
    sample_set = set(proof['sample'])
    sample_copied = 0
    for char in required:
        key = utf8key(char)
        if char in retained_native:
            continue
        if char in sample_set:
            glyph = preview.glyphs[preview.mapping[key]]
            if key in font.mapping:
                font.glyphs[font.mapping[key]] = glyph
            else:
                font.mapping[key] = len(font.glyphs)
                font.glyphs.append(glyph)
            sample_copied += 1
            continue
        if char.isspace() and key in source.mapping:
            continue
        if key in source.mapping:
            width, height = source.glyphs[source.mapping[key]][:2]
        else:
            width, height = (48, 48) if args.font != 'sysfont.ffu' else (30, 33)
        tasks.append((char, width, height))
    output = WORK / 'fonts_full' / args.font
    status = output.with_suffix('.status.json')
    cache = output.with_suffix('.cache.json')
    output.parent.mkdir(exist_ok=True)
    adjustments = []
    failures = []
    baked = {}
    start = time.monotonic()
    last = start
    with ProcessPoolExecutor(max_workers=args.workers, initializer=initialize, initargs=(p, pal_after)) as pool:
        futures = [pool.submit(bake, task) for task in tasks]
        for count, future in enumerate(as_completed(futures), 1):
            result = future.result()
            char = result['char']
            if 'error' in result:
                failures.append(result)
            else:
                baked[char] = result
                if result['adjustments']:
                    adjustments.append({'char': char, 'raster': result['raster'], 'storage_changes': result['adjustments']})
            now = time.monotonic()
            if count % 100 == 0 or count == len(tasks):
                save(status, {'font': args.font, 'completed': count, 'total': len(tasks), 'failures': failures, 'seconds': round(now - start, 1), 'ready': False})
                print(args.font, count, '/', len(tasks), 'failures', len(failures), flush=True)
            if now - last >= 150:
                progress(f'{args.font}完整字库重新栅格化 {count}/{len(tasks)}，待复核裁切{len(failures)}；批准十字位图保持原记录。')
                last = now
    save(output.with_suffix('.failures.json'), failures)
    for char in sorted(baked):
        result = baked[char]
        key = utf8key(char)
        glyph = (result['width'], result['height'], result['payload'])
        if key in font.mapping:
            font.glyphs[font.mapping[key]] = glyph
        else:
            font.mapping[key] = len(font.glyphs)
            font.glyphs.append(glyph)
    payload = write_font(font)
    output.write_bytes(payload)
    actual = read_font(payload)
    assert actual.glyphs == font.glyphs and actual.mapping == font.mapping
    for char in proof['sample']:
        key = utf8key(char)
        assert actual.glyphs[actual.mapping[key]] == preview.glyphs[preview.mapping[key]]
    for key, index in source.mapping.items():
        assert actual.mapping[key] == index
    for char in required:
        assert utf8key(char) in actual.mapping
    report = {'font': args.font, 'sha256': sha(payload), 'source_sha256': sha(original), 'settings': p, 'glyphs': len(actual.glyphs), 'required': len(required), 'baked': len(baked), 'sample_copied': sample_copied, 'native_keyboard_only_retained': retained_native, 'adjustments': adjustments, 'failures': failures, 'ready': not failures, 'seconds': round(time.monotonic() - start, 1), 'required_sha256': sha((WORK / 'text/required_characters.json').read_bytes()), 'runtime_tested': False}
    save(output.with_suffix('.proof.json'), report)
    save(status, {'font': args.font, 'completed': len(tasks), 'total': len(tasks), 'ready': not failures, 'failures': len(failures)})
    progress(f'{args.font}栅格化完成：{len(baked)}字，批准样本{sample_copied}字逐字节相同，待复核{len(failures)}字。')
if __name__ == '__main__':
    main()
