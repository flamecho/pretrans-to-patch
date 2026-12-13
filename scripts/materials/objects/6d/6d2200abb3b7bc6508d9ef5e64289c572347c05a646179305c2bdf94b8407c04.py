"""Append unclipped proportional glyphs to the accepted r2 PSP bitmap fonts.

Only required Latin letters, pinyin, numbers and ASCII punctuation are changed.
All old atlas pages and all other mapping records stay exactly as in r2.
The padded raster is checked before cropping, not merely after compilation.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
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
import build_production_fonts_20261204 as production
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
BASE = WORK / 'production_fonts_20261204_r2'
ROOT = WORK / 'production_fonts_20261204_r3'
CHECKPOINT = ROOT / 'build_checkpoint.json'
REPAIR_CHARACTERS = None

def repair_character(char):
    return not char.isspace() and unicodedata.east_asian_width(char) not in ('F', 'W') and (ord(char) < 127 or unicodedata.category(char)[0] in 'LN')

def raster(char, size, native_advance, profile, variant, matrix):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    scale = matrix.SCALE
    baseline = size * matrix.BASELINE
    face = matrix.scaled_face(profile['face'], profile['weight'], round(size * profile['em_by_size'] * scale))
    natural = float(face.getlength(char)) / scale
    width = max(1, math.ceil(native_advance), math.ceil(natural))
    pad = max(12, size)

    def masks(cell_width, origin_delta=0):
        canvas_size = (cell_width + 2 * pad, size + 2 * pad)
        high = Image.new('L', (canvas_size[0] * scale, canvas_size[1] * scale))
        draw = ImageDraw.Draw(high)
        x = pad + (cell_width - natural) / 2 + origin_delta
        draw.text((round(x * scale), round((pad + baseline) * scale)), char, font=face, fill=255, anchor='ls')
        thin = profile.get('thin', 0) * size / 16
        core = high.filter(ImageFilter.MinFilter(2 * max(1, round(thin * scale)) + 1)) if thin else high
        bold = profile.get('bold', 0) * size / 16
        filled = matrix.dilate(core, bold) if bold else core
        outline = profile.get(f'outline_variant_{variant}', 0) * size / 16
        outer = matrix.dilate(filled, outline) if outline else filled
        if variant:
            dx = max(0, round(size / 16 * scale * profile.get('variant_shift_x_ratio', 0)))
            dy = max(0, round(size / 16 * scale * profile.get('variant_shift_y_ratio', 0)))
            if dx or dy:
                shifted = Image.new('L', high.size)
                shifted.paste(outer, (dx, dy))
                alpha = profile.get('variant_shift_alpha', 0.6)
                shifted = shifted.point(lambda p: round(p * alpha))
                outer = shifted if profile.get('native_variant_masks') else ImageChops.lighter(outer, shifted)
        return (filled.resize(canvas_size, Image.Resampling.BOX), outer.resize(canvas_size, Image.Resampling.BOX))
    for _ in range(size * 3):
        fill, shadow = masks(width)
        bounds = ImageChops.lighter(fill, shadow).getbbox()
        if not bounds:
            raise ValueError(f'Empty proportional raster: {char!r}')
        if bounds[1] <= 0 or bounds[3] >= fill.height:
            raise ValueError(f'Vertical scratch canvas clips: {char!r}/{bounds}')
        if bounds[0] >= pad and bounds[2] <= pad + width:
            break
        width += 1
    else:
        raise ValueError(f'No safe proportional cell found: {char!r}')
    wide_fill, wide_shadow = masks(width + 8)
    for normal, wide in ((fill, wide_fill), (shadow, wide_shadow)):
        if wide.crop((4, 0, 4 + normal.width, normal.height)).tobytes() != normal.tobytes():
            raise ValueError(f'Raster changes with transparent storage growth: {char!r}')
        if wide.crop((0, 0, 4, wide.height)).getbbox() or wide.crop((wide.width - 4, 0, wide.width, wide.height)).getbbox():
            raise ValueError(f'Wide scratch canvas clips: {char!r}')
    fill = fill.crop((pad, 0, pad + width, fill.height))
    shadow = shadow.crop((pad, 0, pad + width, shadow.height))
    if profile.get('native_variant_masks'):
        pixels = []
        for f, s in zip(fill.get_flattened_data(), shadow.get_flattened_data()):
            f = matrix.adjust_coverage(f, profile.get('fill_gamma', 1)) / 255
            if not variant:
                pixels.append((255, 255, 255, round(255 * f)))
                continue
            s = matrix.adjust_coverage(s, profile.get('shadow_gamma', 1)) / 255
            combined = f + s * (1 - f)
            shade = round(255 * f / combined) if combined else 255
            pixels.append((shade, shade, shade, round(255 * combined)))
        rgba = Image.new('RGBA', fill.size)
        rgba.putdata(pixels)
    else:
        rgba = Image.new('RGBA', fill.size, (0, 0, 0, 0))
        rgba.paste((0, 0, 0, 255), (0, 0, *fill.size), shadow)
        white = Image.new('RGBA', fill.size, (255, 255, 255, 0))
        white.putalpha(fill)
        rgba = Image.alpha_composite(rgba, white)
    box = rgba.getchannel('A').getbbox()
    top, bottom = (box[1], box[3])
    bitmap = rgba.crop((0, top, width, bottom))
    a = pad - top
    metrics = {'a': a, 'b': baseline + a, 'd': baseline + a + size / 8, 'h': bitmap.height, 'height': size, 'width': width, 'w': width}
    evidence = {'natural_advance': natural, 'native_advance': native_advance, 'final_advance': width, 'ink_bounds_in_padded_canvas': bounds, 'padded_crop_loss_pixels': 0, 'wide_canvas_identity': True}
    return (bitmap, metrics, evidence)

def worker(name):
    sys.path.insert(0, _ptp_config.value('input_95ec37ae32'))
    from PIL import Image
    builder = production.configure_builder(name)
    matrix = builder.selected_preview.matrix
    slot, size, variant = map(int, name.removeprefix('textfont').split('_'))
    matrix.SCALE, matrix.SAMPLE_SIZE = (16, size)
    original = production.read_json(WORK / f'plain/font_psb/{name}.json')
    matrix.CHARS = ''.join((c for c in builder.SAMPLE_CHARS[size] if c in original['code']))
    profile = builder.selected_profile(slot)
    required = set(production.read_json(production.CORPUS)['required_characters'])
    chars = sorted(set(REPAIR_CHARACTERS) if REPAIR_CHARACTERS is not None else filter(repair_character, required), key=ord)
    if not set(chars).issubset(required) or not all((repair_character(c) for c in chars)):
        raise ValueError('Explicit repair set must be required proportional characters')
    old_dir = BASE / name / 'readback'
    output = ROOT / name
    if output.exists():
        raise FileExistsError(output)
    input_dir, built_dir, read_dir = (output / s for s in ('input', 'built', 'readback'))
    shutil.copytree(old_dir, input_dir)
    built_dir.mkdir()
    read_dir.mkdir()
    tree = production.read_json(input_dir / f'{name}.json')
    before = copy.deepcopy(tree)
    resx = production.read_json(input_dir / f'{name}.resx.json')
    first = tree['source'][0]
    palette = builder.native_palette(input_dir / resx['Resources'][first['pixel'].rsplit('#', 1)[1]])
    page_size = 256 if size == 8 else 512
    atlas = builder.new_indexed_page((page_size, page_size), palette)
    new_page_id = len(tree['source'])
    rid = str(max(map(int, resx['Resources'])) + 1)
    relative = f'{name}/proportional_repair.png'
    (input_dir / name).mkdir(exist_ok=True)
    x, y, row_h = (2, 2, 0)
    records = {}
    for char in chars:
        native = original['code'].get(char)
        if native:
            native_advance = float(native['width'])
        else:
            native_advance = size / 2
        bitmap, metrics, evidence = raster(char, size, native_advance, profile, variant, matrix)
        if x + bitmap.width + 2 > page_size:
            x, y, row_h = (2, y + row_h, 0)
        if y + bitmap.height + 2 > page_size:
            raise ValueError(f'Proportional repair atlas too small: {name}')
        indexed = builder.build_indexed_glyph(bitmap, palette)
        if indexed.convert('RGBA').getchannel('A').getbbox() is None:
            raise ValueError(f'Native quantization lost a glyph: {name}/{char}')
        atlas.paste(indexed, (x, y))
        tree['code'][char] = {**metrics, 'id': new_page_id, 'x': x, 'y': y}
        records[char] = {**evidence, 'previous_advance': before['code'].get(char, {}).get('width'), 'bitmap_size': list(bitmap.size)}
        x += bitmap.width + 2
        row_h = max(row_h, bitmap.height + 2)
    atlas.save(input_dir / relative, bits=4)
    resx['Resources'][rid] = relative
    tree['source'].append({**first, 'height': page_size, 'width': page_size, 'pixel': f'#resource#{rid}'})
    production.write_json(input_dir / f'{name}.json', tree)
    production.write_json(input_dir / f'{name}.resx.json', resx)
    psb = built_dir / f'{name}.psb'
    pack = builder.run([builder.PSBUILD, '-v', '2', '-p', 'psp', '-ns', '-o', psb, input_dir / f'{name}.json'], input_dir)
    unpack = builder.run([builder.PSBDECOMPILE, '-o', read_dir, psb], read_dir)
    out_tree, out_pages = matrix.read_font(read_dir, name)
    before_tree, before_pages = matrix.read_font(old_dir, name)
    if out_tree != tree:
        raise ValueError(f'PSB mapping changes on readback: {name}')
    for char, record in before_tree['code'].items():
        if char not in chars and out_tree['code'].get(char) != record:
            raise ValueError(f'Unrelated glyph changed: {name}/{char}')
    for page_id, page in before_pages.items():
        if page.size != out_pages[page_id].size or page.tobytes() != out_pages[page_id].tobytes():
            raise ValueError(f'Previous atlas pixels changed: {name}/{page_id}')
    intended = atlas.convert('RGBA')
    if intended.tobytes() != out_pages[new_page_id].tobytes():
        raise ValueError(f'New atlas pixels changed: {name}')
    for char in chars:
        record, bitmap = matrix.extract_glyph(out_tree, out_pages, char)
        if bitmap.size != tuple(records[char]['bitmap_size']) or not bitmap.getchannel('A').getbbox():
            raise ValueError(f'Invalid readback glyph: {name}/{char}')
    base_report = production.read_json(BASE / name / 'resource_build_report.json')
    report = {**base_report, 'status': 'PASS', 'proportional_repair_baseline': str(BASE), 'proportional_repaired_characters': ''.join(chars), 'proportional_repaired_count': len(chars), 'proportional_raster_evidence': records, 'unrelated_glyph_record_changes': 0, 'baseline_atlas_pixel_changes': 0, 'padded_crop_loss_pixels': 0, 'readback_texture_page_count': len(out_tree['source']), 'readback_mapping_count': len(out_tree['code']), 'required_character_count': len(required), 'required_corpus_sha256': production.sha(production.CORPUS), 'added_texture_page_count': base_report['added_texture_page_count'] + 1, 'compiled_psb_sha256': production.sha(psb), 'repair_driver_sha256': production.sha(__file__), 'repair_pack_log': pack, 'repair_readback_log': unpack, 'advance_policy': {'unmodified': 'r2 mapping unchanged', 'proportional': 'integer max of original native advance and actual selected-face raster-safe advance; no scaling; BOX downsample'}}
    production.write_json(output / 'resource_build_report.json', report)
    print(f'PASS {name}: {len(chars)} proportional glyphs; all other records/pages preserved', flush=True)

def batch():
    ROOT.mkdir(exist_ok=True)
    baseline = production.read_json(BASE / 'build_checkpoint.json')
    if baseline['status'] != 'PASS' or baseline['completed_count'] != 36:
        raise ValueError('Baseline is not complete')
    for entry in baseline['resources']:
        if production.sha(entry['psb']) != entry['sha256']:
            raise ValueError(f"Baseline hash drift: {entry['resource']}")
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)

    def invoke(name):
        report = ROOT / name / 'resource_build_report.json'
        if not report.exists():
            with (logs / f'{name}.log').open('w', encoding='utf-8') as stream:
                command = [sys.executable, __file__, '--resource', name, '--baseline', str(BASE), '--output-root', str(ROOT), '--corpus', str(production.CORPUS)]
                if REPAIR_CHARACTERS is not None:
                    command += ['--characters', REPAIR_CHARACTERS]
                result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f"Repair failed; see {logs / (name + '.log')}")
        data = production.read_json(report)
        psb = ROOT / name / 'built' / f'{name}.psb'
        if data['status'] != 'PASS' or production.sha(psb) != data['compiled_psb_sha256']:
            raise ValueError(f'Repair checkpoint mismatch: {name}')
        return {'resource': name, 'psb': str(psb), 'bytes': psb.stat().st_size, 'sha256': production.sha(psb), 'required_glyphs': data['required_character_count'], 'mappings': data['readback_mapping_count'], 'added_pages': data['added_texture_page_count']}
    completed = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {pool.submit(invoke, name): name for name in production.RESOURCES}
        for job in as_completed(jobs):
            result = job.result()
            completed[result['resource']] = result
            production.write_json(CHECKPOINT, {'updated': production.stamp(), 'status': 'PASS' if len(completed) == 36 else 'BUILDING', 'completed_count': len(completed), 'total_resources': 36, 'required_corpus_sha256': production.sha(production.CORPUS), 'resources': [completed[n] for n in production.RESOURCES if n in completed], 'runtime_tested': False, 'game_resources_written': False, 'repair_baseline': str(BASE)})
            print(f"PASS {len(completed)}/36 {result['resource']}", flush=True)
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--resource')
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--output-root', type=Path)
    parser.add_argument('--corpus', type=Path)
    parser.add_argument('--characters')
    args = parser.parse_args()
    if args.baseline:
        BASE = args.baseline.resolve()
    if args.output_root:
        ROOT = args.output_root.resolve()
        CHECKPOINT = ROOT / 'build_checkpoint.json'
    if args.corpus:
        production.CORPUS = args.corpus.resolve()
    REPAIR_CHARACTERS = args.characters
    worker(args.resource) if args.resource else batch()
