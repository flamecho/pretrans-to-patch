"""Repair native CI4 gutters, fullwidth punctuation and 16px body rasters.

Never changes r6, wording or ISO.  Each worker is a fresh interpreter so the
legacy calibration callbacks cannot accumulate between font resources.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import argparse
import copy
import json
import math
import shutil
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
BASE = WORK / 'production_fonts_20261204_r6'
ROOT = WORK / 'production_fonts_20261204_r10'
SAMPLE_ROOT = WORK / 'scratch_final_font_cell_samples_20261204_r13'
CORPUS = AUDIT / 'production_font_corpus_20261204_r3.json'
FACTOR = 0.9
BODY_FACTOR_OVERRIDES = {1: 0.85}
BASELINE = 13.25 / 16
SAMPLE = '本应如此彩雪晴明和泉道式神字颦鬓囊，。！？（）《》“”…―─—™®-/mWYǔāǐǚjQg'
sys.path.insert(0, _ptp_config.value('input_28c48caa2e'))
from PIL import Image, ImageChops, ImageDraw
import build_production_fonts_20261204 as production
import build_shadow_edge_preview_20261204 as edge

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))

def sha(p):
    return production.sha(p)

def write(p, d):
    with Path(p).open('w', encoding='utf-8', newline='\n') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write('\n')

def fullwidth_punctuation(char, slot, size, variant):
    if char == '—':
        return True
    if ord(char) < 128 or unicodedata.category(char)[0] not in 'PS':
        return False
    source = read(WORK / f'plain/font_psb/textfont{slot}_16_{variant}.json')['code']
    return char in source and abs(float(source[char]['width']) - 16) < 1e-06

def raster(char, size, advance, profile, variant, matrix, palette):
    """Render with large scratch margins, reject rather than hide clipping."""
    scale = matrix.SCALE
    pad = max(12, size)
    width = math.ceil(advance)
    face = matrix.scaled_face(profile['face'], profile['weight'], round(size * profile['em_by_size'] * scale))
    natural = float(face.getlength(char)) / scale
    dim = (width + 2 * pad, size + 2 * pad)
    high = Image.new('L', (dim[0] * scale, dim[1] * scale))
    draw = ImageDraw.Draw(high)
    draw.text((round((pad + (width - natural) / 2) * scale), round((pad + size * matrix.BASELINE) * scale)), char, font=face, fill=255, anchor='ls')
    filled = matrix.dilate(high, profile.get('bold', 0) * size / 16) if profile.get('bold', 0) else high
    radius = profile.get(f'outline_variant_{variant}', 0) * size / 16
    outer = matrix.dilate(filled, radius) if radius else filled
    if variant:
        dx = round(size / 16 * scale * profile.get('variant_shift_x_ratio', 0))
        dy = round(size / 16 * scale * profile.get('variant_shift_y_ratio', 0))
        if dx or dy:
            shifted = Image.new('L', high.size)
            shifted.paste(outer, (dx, dy))
            shifted = shifted.point(lambda p: round(p * profile.get('variant_shift_alpha', 1)))
            outer = shifted if profile.get('native_variant_masks') else ImageChops.lighter(outer, shifted)
    f = filled.resize(dim, Image.Resampling.BOX)
    s = outer.resize(dim, Image.Resampling.BOX)
    if profile.get('native_variant_masks'):
        pixels = []
        for fv, sv in zip(f.get_flattened_data(), s.get_flattened_data()):
            fv = matrix.adjust_coverage(fv, profile.get('fill_gamma', 1)) / 255
            sv = matrix.adjust_coverage(sv, profile.get('shadow_gamma', 1)) / 255
            if not variant:
                pixels.append((255, 255, 255, round(fv * 255)))
                continue
            alpha = fv + sv * (1 - fv)
            light = round(255 * fv / alpha) if alpha else 255
            pixels.append((light, light, light, round(255 * alpha)))
        rgba = Image.new('RGBA', dim)
        rgba.putdata(pixels)
    else:
        rgba = Image.new('RGBA', dim)
        rgba.paste((0, 0, 0, 255), (0, 0, *dim), s)
        white = Image.new('RGBA', dim, (255, 255, 255, 0))
        white.putalpha(f)
        rgba = Image.alpha_composite(rgba, white)
    raw_bounds = rgba.getchannel('A').getbbox()
    if not raw_bounds:
        raise ValueError(f'Empty raster {char!r}')
    fitted_glyph_scale = 1.0
    raw_ink_width = raw_bounds[2] - raw_bounds[0]
    horizontal_rules = '-‐‑–−─―—'
    overflow_limit = 4 if char in horizontal_rules else 2
    minimum_fit_scale = 0.5 if char in horizontal_rules else 0.75
    if raw_ink_width > width and raw_ink_width - width <= overflow_limit and (width / raw_ink_width >= minimum_fit_scale):
        complete_glyph = rgba.crop((raw_bounds[0], 0, raw_bounds[2], dim[1]))
        fitted_glyph_scale = width / complete_glyph.width
        complete_glyph = complete_glyph.resize((width, dim[1]), Image.Resampling.BOX)
        fitted = Image.new('RGBA', dim, (0, 0, 0, 0))
        fitted.alpha_composite(complete_glyph, (pad, 0))
        rgba = fitted
        raw_bounds = rgba.getchannel('A').getbbox()
        if not raw_bounds:
            raise ValueError(f'Glyph vanished while fitting {char!r}')
    native = edge.quantize(rgba, palette).convert('RGBA')
    native_alpha = native.getchannel('A')
    visible = native_alpha.point(lambda p: 255 if p > 2 else 0)
    bounds = visible.getbbox()
    if not bounds:
        raise ValueError(f'Empty native raster {char!r}')
    horizontal_shift = 0
    expanded_advance = 0
    is_cjk_ideograph = any((marker in unicodedata.name(char, '') for marker in ('CJK UNIFIED IDEOGRAPH', 'CJK COMPATIBILITY IDEOGRAPH')))
    may_fit_overhang = char in horizontal_rules or not is_cjk_ideograph
    if bounds[0] < pad or bounds[2] > pad + width:
        ink_width = bounds[2] - bounds[0]
        if may_fit_overhang and ink_width > width and (ink_width - width <= overflow_limit) and (width / ink_width >= minimum_fit_scale):
            source_left = min(raw_bounds[0], bounds[0])
            source_right = max(raw_bounds[2], bounds[2])
            complete_glyph = rgba.crop((source_left, 0, source_right, dim[1]))
            second_scale = width / complete_glyph.width
            fitted_glyph_scale *= second_scale
            complete_glyph = complete_glyph.resize((width, dim[1]), Image.Resampling.BOX)
            fitted = Image.new('RGBA', dim, (0, 0, 0, 0))
            fitted.alpha_composite(complete_glyph, (pad, 0))
            rgba = fitted
            native = edge.quantize(rgba, palette).convert('RGBA')
            native_alpha = native.getchannel('A')
            visible = native_alpha.point(lambda p: 255 if p > 2 else 0)
            bounds = visible.getbbox()
            if not bounds or bounds[0] < pad or bounds[2] > pad + width:
                raise ValueError(f'Post-palette glyph fit failed for {char!r}: {bounds}, cell={width}')
    if bounds[0] < pad or bounds[2] > pad + width:
        ink_width = bounds[2] - bounds[0]
        if ink_width > width:
            raise ValueError(f'Glyph ink is wider than its native cell {char!r}: {bounds}, visible ink={ink_width}, cell={width}')
        min_shift = pad - bounds[0]
        max_shift = pad + width - bounds[2]
        horizontal_shift = max(min_shift, min(0, max_shift))
        shifted = Image.new('RGBA', dim, (0, 0, 0, 0))
        shifted.alpha_composite(rgba, (horizontal_shift, 0))
        rgba = shifted
        native = edge.quantize(rgba, palette).convert('RGBA')
        native_alpha = native.getchannel('A')
        visible = native.getchannel('A').point(lambda p: 255 if p > 2 else 0)
        bounds = visible.getbbox()
        if not bounds or bounds[0] < pad or bounds[2] > pad + width:
            raise ValueError(f'Horizontal bearing correction failed for {char!r}: {bounds}, cell={width}, shift={horizontal_shift}')
    bounds = rgba.getchannel('A').getbbox()
    if bounds[1] <= 0 or bounds[3] >= dim[1]:
        raise ValueError('Scratch raster boundary reached')
    left_hist = native_alpha.crop((0, 0, pad, dim[1])).histogram()
    right_hist = native_alpha.crop((pad + width, 0, dim[0], dim[1])).histogram()
    omitted_low_alpha = sum(left_hist[1:]) + sum(right_hist[1:])
    bitmap = rgba.crop((pad, bounds[1], pad + width, bounds[3]))
    a = pad - bounds[1]
    metrics = {'a': a, 'b': size * matrix.BASELINE + a, 'd': size * matrix.BASELINE + a + size / 8, 'h': bitmap.height, 'height': size, 'width': advance, 'w': width}
    return (bitmap, metrics, {'natural_advance': natural, 'raw_ink_bounds': list(raw_bounds), 'native_visible_bounds': list(visible.getbbox()), 'logical_vertical_bounds': [-a, bitmap.height - a], 'horizontal_bearing_correction_px': horizontal_shift, 'complete_glyph_fit_scale': fitted_glyph_scale, 'glyph_advance_expanded_for_complete_stroke_px': expanded_advance, 'outside_cell_native_alpha_pixels_discarded': omitted_low_alpha, 'outside_cell_discarded_alpha_max': 2})

def worker(name, sample=False):
    builder = edge.configure(name, full=True)
    matrix = builder.selected_preview.matrix
    slot, size, variant = map(int, name.removeprefix('textfont').split('_'))
    matrix.SCALE = 16
    matrix.SAMPLE_SIZE = size
    original = read(WORK / f'plain/font_psb/{name}.json')
    matrix.CHARS = ''.join((c for c in builder.SAMPLE_CHARS[size] if c in original['code']))
    profile = builder.selected_profile(slot)
    old_em = profile['em_by_size']
    body_factor = BODY_FACTOR_OVERRIDES.get(slot, FACTOR) if size == 16 else 1
    if size == 16:
        profile['em_by_size'] *= body_factor
        matrix.BASELINE = BASELINE
    required = set(read(CORPUS)['required_characters'])
    base_dir = BASE / name / 'readback'
    tree = read(base_dir / f'{name}.json')
    before = copy.deepcopy(tree)
    original16 = read(WORK / f'plain/font_psb/textfont{slot}_16_{variant}.json')['code']
    punctuation = {c for c in required if c == '—' or (ord(c) >= 128 and unicodedata.category(c)[0] in 'PS' and (c in original16) and (abs(float(original16[c]['width']) - 16) < 1e-06))}
    candidates = {c for c in required if not c.isspace()} if size == 16 else punctuation
    if sample:
        candidates &= set(SAMPLE)
    resx = read(base_dir / f'{name}.resx.json')
    palette = builder.native_palette(base_dir / resx['Resources'][tree['source'][0]['pixel'].rsplit('#', 1)[1]])
    transparent = next((i for i, p in enumerate(palette) if p[3] == 0))
    ready = {}
    vertical = []
    for char in sorted(candidates, key=ord):
        if char in punctuation:
            advance = float(size)
        elif size == 16 and char in original16:
            advance = float(original16[char]['width'])
        else:
            advance = float(before['code'][char]['width'])
        bitmap, metrics, evidence = raster(char, size, advance, profile, variant, matrix, palette)
        indexed = builder.build_indexed_glyph(bitmap, palette)
        alpha = indexed.convert('RGBA').getchannel('A')
        bbox = alpha.point(lambda p: 255 if p > 2 else 0).getbbox()
        if bbox is None:
            raise ValueError(f'Blank native quantized glyph {char}')
        is_han = 13312 <= ord(char) <= 40959
        if size == 16 and is_han:
            top = bbox[1] - metrics['a']
            bottom = bbox[3] - metrics['a']
            if top >= 0 and bottom > 16 and (bottom <= 17):
                bearing_adjustment = math.ceil(bottom - 16)
                metrics['a'] += bearing_adjustment
                metrics['b'] += bearing_adjustment
                metrics['d'] += bearing_adjustment
                evidence['vertical_bearing_fit_px'] = bearing_adjustment
                top = bbox[1] - metrics['a']
                bottom = bbox[3] - metrics['a']
            if top < 0 or bottom > 16:
                vertical.append({'char': char, 'top': top, 'bottom': bottom})
        ready[char] = (indexed, metrics, evidence)
    if vertical:
        raise ValueError(f'Body Han ink outside 0..16: {name}: {vertical[:30]}; total={len(vertical)}')
    root = SAMPLE_ROOT if sample else ROOT
    output = root / name
    if output.exists():
        raise FileExistsError(output)
    input_dir, built_dir, read_dir = (output / x for x in ('input', 'built', 'readback'))
    shutil.copytree(base_dir, input_dir)
    built_dir.mkdir()
    read_dir.mkdir()
    page_size = 256 if size == 8 else 512
    rid = max(map(int, resx['Resources']))
    page = None
    x = y = row_h = 0
    added_pages = []
    records = {}
    for char, (bitmap, metrics, evidence) in ready.items():
        if page is None or y + bitmap.height + 2 > page_size:
            if page is not None:
                page.save(input_dir / relative, bits=4)
            rid += 1
            pid = len(tree['source'])
            x = y = 2
            row_h = 0
            page = Image.new('P', (page_size, page_size), transparent)
            page.putpalette([v for p in palette for v in p[:3]] + [0] * (768 - 48))
            page.info['transparency'] = bytes((p[3] for p in palette))
            relative = f'{name}/cell_repair_{pid}.png'
            (input_dir / name).mkdir(exist_ok=True)
            resx['Resources'][str(rid)] = relative
            tree['source'].append({**tree['source'][0], 'width': page_size, 'height': page_size, 'pixel': f'#resource#{rid}'})
            added_pages.append(pid)
        if x + bitmap.width + 2 > page_size:
            x = 2
            y += row_h
            row_h = 0
        if y + bitmap.height + 2 > page_size:
            page.save(input_dir / relative, bits=4)
            rid += 1
            pid = len(tree['source'])
            x = y = 2
            row_h = 0
            page = Image.new('P', (page_size, page_size), transparent)
            page.putpalette([v for p in palette for v in p[:3]] + [0] * (768 - 48))
            page.info['transparency'] = bytes((p[3] for p in palette))
            relative = f'{name}/cell_repair_{pid}.png'
            resx['Resources'][str(rid)] = relative
            tree['source'].append({**tree['source'][0], 'width': page_size, 'height': page_size, 'pixel': f'#resource#{rid}'})
            added_pages.append(pid)
        page.paste(bitmap, (x, y))
        tree['code'][char] = {**metrics, 'id': pid, 'x': x, 'y': y}
        records[char] = {'before': before['code'].get(char), 'after': tree['code'][char], 'raster_evidence': evidence}
        x += bitmap.width + 2
        row_h = max(row_h, bitmap.height + 2)
    if page is not None:
        page.save(input_dir / relative, bits=4)
    masks = {}
    for source in (before, tree):
        for g in source['code'].values():
            pid = int(g['id'])
            if pid < len(original['source']):
                continue
            if pid not in masks:
                masks[pid] = Image.new('1', (tree['source'][pid]['width'], tree['source'][pid]['height']))
            ImageDraw.Draw(masks[pid]).rectangle((math.floor(g['x']), math.floor(g['y']), math.ceil(g['x'] + g['w']) - 1, math.ceil(g['y'] + g['h']) - 1), fill=1)
    padding = []
    for pid in range(len(original['source']), len(tree['source'])):
        path = input_dir / resx['Resources'][tree['source'][pid]['pixel'].rsplit('#', 1)[1]]
        im = Image.open(path)
        mask = masks.get(pid, Image.new('1', im.size))
        px = list(im.get_flattened_data())
        mp = list(mask.get_flattened_data())
        changes = sum((not occupied and val != transparent for val, occupied in zip(px, mp)))
        im.putdata([val if occupied else transparent for val, occupied in zip(px, mp)])
        im.save(path, bits=4)
        reread = Image.open(path).convert('RGBA')
        assert all((occupied or rgba[3] == 0 for rgba, occupied in zip(reread.get_flattened_data(), mp)))
        padding.append({'page': pid, 'transparent_index': transparent, 'changed_unoccupied_pixels': changes, 'unoccupied_pixels': mp.count(0)})
    write(input_dir / f'{name}.json', tree)
    write(input_dir / f'{name}.resx.json', resx)
    psb = built_dir / f'{name}.psb'
    packlog = builder.run([builder.PSBUILD, '-v', '2', '-p', 'psp', '-ns', '-o', psb, input_dir / f'{name}.json'], input_dir)
    readlog = builder.run([builder.PSBDECOMPILE, '-o', read_dir, psb], read_dir)
    actual, pages = matrix.read_font(read_dir, name)
    assert actual == tree
    expected_tree, expected_pages = matrix.read_font(input_dir, name)
    for pid, im in expected_pages.items():
        assert im.size == pages[pid].size and im.tobytes() == pages[pid].tobytes()
    original_tree, original_pages = matrix.read_font(base_dir, name)
    for char in required:
        g, bm = matrix.extract_glyph(actual, pages, char)
        assert char.isspace() or bm.getchannel('A').getbbox()
        assert 0 <= g['x'] <= g['x'] + g['w'] <= pages[int(g['id'])].width
        assert 0 <= g['y'] <= g['y'] + g['h'] <= pages[int(g['id'])].height
        if char not in ready:
            old_g, old_bm = matrix.extract_glyph(original_tree, original_pages, char)
            assert old_g == g and old_bm.size == bm.size and (old_bm.tobytes() == bm.tobytes()), (name, char, 'Unrequested glyph changed')
    report = {'status': 'PASS', 'resource': name, 'sample': sample, 'required_character_count': len(required), 'required_corpus_sha256': sha(CORPUS), 'baseline': str(BASE), 'baseline_psb_sha256': sha(BASE / name / 'built' / f'{name}.psb'), 'compiled_psb_sha256': sha(psb), 'body_em_factor': body_factor, 'original_em': old_em, 'new_em': profile['em_by_size'], 'baseline_from_cell_top': size * matrix.BASELINE, 'profile': profile, 'punctuation_restore_set': ''.join(sorted(punctuation, key=ord)), 'regenerated_glyph_count': len(ready), 'regenerated_glyphs': records, 'fixed_padding_pages': padding, 'prior_original_page_pixels_changed': 0, 'all_unrequested_glyph_rectangles_identical': True, 'all_new_page_unoccupied_alpha_zero': True, 'body_han_vertical_overflow': vertical, 'native_readback_tree_and_all_atlas_pixels_exact': True, 'runtime_tested': False, 'pack_log': packlog, 'readback_log': readlog}
    write(output / 'resource_build_report.json', report)
    print(f'PASS {name} {len(ready)} regenerated; padding alpha0', flush=True)

def batch(sample=False):
    root = SAMPLE_ROOT if sample else ROOT
    root.mkdir(exist_ok=True)
    names = [f'textfont{s}_16_{v}' for s in range(6) for v in (0, 1)] if sample else production.RESOURCES
    completed = {}

    def invoke(name):
        report = root / name / 'resource_build_report.json'
        if not report.exists():
            logs = root / 'logs'
            logs.mkdir(exist_ok=True)
            with (logs / f'{name}.log').open('w', encoding='utf-8') as f:
                command = [sys.executable, __file__, '--resource', name] + (['--sample'] if sample else [])
                result = subprocess.run(command, stdout=f, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f'Native cell repair failed: {name}; see {logs / name}.log')
        d = read(report)
        psb = root / name / 'built' / f'{name}.psb'
        assert d['status'] == 'PASS' and d['compiled_psb_sha256'] == sha(psb)
        return {'resource': name, 'psb': str(psb), 'sha256': sha(psb), 'bytes': psb.stat().st_size, 'required_glyphs': d['required_character_count']}
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {pool.submit(invoke, n): n for n in names}
        for job in as_completed(jobs):
            item = job.result()
            completed[item['resource']] = item
            write(root / 'build_checkpoint.json', {'status': 'PASS' if len(completed) == len(names) else 'BUILDING', 'completed_count': len(completed), 'total_resources': len(names), 'resources': [completed[n] for n in names if n in completed], 'required_corpus_sha256': sha(CORPUS), 'baseline': str(BASE), 'runtime_tested': False})
            print(f"PASS {len(completed)}/{len(names)} {item['resource']}", flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--resource')
    p.add_argument('--sample', action='store_true')
    a = p.parse_args()
    worker(a.resource, a.sample) if a.resource else batch(a.sample)
