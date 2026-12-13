"""Append newly required visible glyphs, preserving accepted glyphs and pages."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import argparse
import copy
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import build_production_fonts_20261204 as production
import build_shadow_edge_preview_20261204 as edge
import repair_proportional_font_glyphs_20261204 as proportional
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
BASE = WORK / 'production_fonts_20261204_r5'
ROOT = WORK / 'production_fonts_20261204_r6'
BASE_CORPUS = AUDIT / 'production_font_corpus_20261204_r2.json'
CORPUS = AUDIT / 'production_font_corpus_20261204_r3.json'

def worker(name):
    sys.path.insert(0, _ptp_config.value('input_68d81432db'))
    from PIL import Image
    required = set(production.read_json(CORPUS)['required_characters'])
    old_required = set(production.read_json(BASE_CORPUS)['required_characters'])
    chars = sorted(required - old_required, key=ord)
    if not chars:
        raise ValueError('No missing visible-surface characters to append')
    builder = edge.configure(name, full=True)
    matrix = builder.selected_preview.matrix
    slot, size, variant = map(int, name.removeprefix('textfont').split('_'))
    matrix.SCALE, matrix.SAMPLE_SIZE = (16, size)
    original = production.read_json(WORK / f'plain/font_psb/{name}.json')
    matrix.CHARS = ''.join((c for c in builder.SAMPLE_CHARS[size] if c in original['code']))
    profile = builder.selected_profile(slot)
    old_dir = BASE / name / 'readback'
    output = ROOT / name
    if output.exists():
        raise FileExistsError(output)
    input_dir, built_dir, read_dir = (output / value for value in ('input', 'built', 'readback'))
    shutil.copytree(old_dir, input_dir)
    built_dir.mkdir()
    read_dir.mkdir()
    tree = production.read_json(input_dir / f'{name}.json')
    old_tree = copy.deepcopy(tree)
    resx = production.read_json(input_dir / f'{name}.resx.json')
    first = tree['source'][0]
    palette = builder.native_palette(input_dir / resx['Resources'][first['pixel'].rsplit('#', 1)[1]])
    page_size = 256 if size == 8 else 512
    page_id = len(tree['source'])
    rid = str(max(map(int, resx['Resources'])) + 1)
    atlas = builder.new_indexed_page((page_size, page_size), palette)
    x, y, row_height = (2, 2, 0)
    records = {}
    for char in chars:
        if proportional.repair_character(char):
            native_advance = float(original['code'].get(char, {}).get('width', size / 2))
            bitmap, metrics, evidence = proportional.raster(char, size, native_advance, profile, variant, matrix)
        else:
            advance = builder.assigned_advance(char, size, original['code'])
            bitmap, metrics = matrix.bake(char, size, advance, profile, variant)
            evidence = {'advance_policy': 'same accepted fullwidth raster and calibrated em', 'advance': advance}
        if x + bitmap.width + 2 > page_size:
            x, y, row_height = (2, y + row_height, 0)
        if y + bitmap.height + 2 > page_size:
            raise ValueError(f'Missing-glyph extension exceeds one page: {name}')
        indexed = builder.build_indexed_glyph(bitmap, palette)
        if not indexed.convert('RGBA').getchannel('A').getbbox():
            raise ValueError(f'Blank added glyph: {name}/{char}')
        atlas.paste(indexed, (x, y))
        tree['code'][char] = {**metrics, 'id': page_id, 'x': x, 'y': y}
        records[char] = {'metrics': metrics, 'bitmap_size': list(bitmap.size), 'raster': evidence}
        x += bitmap.width + 2
        row_height = max(row_height, bitmap.height + 2)
    relative = f'{name}/visible_surface_extension_20261204.png'
    (input_dir / name).mkdir(exist_ok=True)
    atlas.save(input_dir / relative, bits=4)
    resx['Resources'][rid] = relative
    tree['source'].append({**first, 'height': page_size, 'width': page_size, 'pixel': f'#resource#{rid}'})
    production.write_json(input_dir / f'{name}.json', tree)
    production.write_json(input_dir / f'{name}.resx.json', resx)
    psb = built_dir / f'{name}.psb'
    pack_log = builder.run([builder.PSBUILD, '-v', '2', '-p', 'psp', '-ns', '-o', psb, input_dir / f'{name}.json'], input_dir)
    read_log = builder.run([builder.PSBDECOMPILE, '-o', read_dir, psb], read_dir)
    reread, pages = matrix.read_font(read_dir, name)
    before, before_pages = matrix.read_font(old_dir, name)
    if reread != tree:
        raise ValueError('Native readback changes the exact expected font tree')
    unchanged_mappings = 0
    for char, glyph in before['code'].items():
        if char not in chars:
            if reread['code'].get(char) != glyph:
                raise ValueError(f'Accepted glyph metrics changed: {name}/{char}')
            unchanged_mappings += 1
    for i, page in before_pages.items():
        if page.size != pages[i].size or page.tobytes() != pages[i].tobytes():
            raise ValueError(f'Accepted atlas pixels changed: {name}/{i}')
    if atlas.convert('RGBA').tobytes() != pages[page_id].tobytes():
        raise ValueError('New atlas differs from the intended native CI4 pixels')
    for char in required:
        glyph, bitmap = matrix.extract_glyph(reread, pages, char)
        page = pages[int(glyph['id'])]
        if glyph['x'] < 0 or glyph['y'] < 0 or glyph['x'] + glyph['w'] > page.width or (glyph['y'] + glyph['h'] > page.height):
            raise ValueError(f'Invalid required glyph rectangle: {name}/{char}')
        if not char.isspace() and bitmap.getchannel('A').getbbox() is None:
            raise ValueError(f'Empty required glyph after extension: {name}/{char}')
    base_report = production.read_json(BASE / name / 'resource_build_report.json')
    report = {**base_report, 'status': 'PASS', 'required_character_count': len(required), 'required_corpus_sha256': production.sha(CORPUS), 'compiled_psb_sha256': production.sha(psb), 'readback_mapping_count': len(reread['code']), 'readback_texture_page_count': len(reread['source']), 'added_texture_page_count': base_report['added_texture_page_count'] + 1, 'visible_surface_extension': {'baseline': str(BASE), 'baseline_psb_sha256': production.sha(BASE / name / 'built' / f'{name}.psb'), 'new_characters': ''.join(chars), 'records': records, 'all_prior_atlas_pages_pixel_identical': len(before_pages), 'unrelated_mapping_records_identical': unchanged_mappings, 'accepted_required_glyphs_unchanged': len(old_required), 'premultiplied_palette_distance': True, 'downsample_filter': 'BOX', 'pack_log': pack_log, 'readback_log': read_log}, 'runtime_tested': False}
    production.write_json(output / 'resource_build_report.json', report)
    print(f'PASS {name}: appended {len(chars)} glyphs; accepted mappings/pages unchanged', flush=True)

def batch():
    ROOT.mkdir(exist_ok=True)
    base_checkpoint = production.read_json(BASE / 'build_checkpoint.json')
    if base_checkpoint['status'] != 'PASS' or base_checkpoint['completed_count'] != 36:
        raise ValueError('Accepted baseline has not completed')
    for item in base_checkpoint['resources']:
        if production.sha(item['psb']) != item['sha256']:
            raise ValueError('Accepted baseline binary drift')
    completed = {}

    def invoke(name):
        report_path = ROOT / name / 'resource_build_report.json'
        if not report_path.exists():
            log_dir = ROOT / 'logs'
            log_dir.mkdir(exist_ok=True)
            with (log_dir / f'{name}.log').open('w', encoding='utf-8') as stream:
                result = subprocess.run([sys.executable, __file__, '--resource', name], stdout=stream, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f'Glyph append failed; see logs/{name}.log')
        report = production.read_json(report_path)
        psb = ROOT / name / 'built' / f'{name}.psb'
        if report['status'] != 'PASS' or production.sha(psb) != report['compiled_psb_sha256'] or report['required_corpus_sha256'] != production.sha(CORPUS):
            raise ValueError('Appended font or corpus hash differs')
        return {'resource': name, 'psb': str(psb), 'bytes': psb.stat().st_size, 'sha256': production.sha(psb), 'required_glyphs': report['required_character_count'], 'mappings': report['readback_mapping_count'], 'added_pages': report['added_texture_page_count'], 'accepted_baseline_preserved': True}
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {pool.submit(invoke, name): name for name in production.RESOURCES}
        for job in as_completed(jobs):
            item = job.result()
            completed[item['resource']] = item
            production.write_json(ROOT / 'build_checkpoint.json', {'status': 'PASS' if len(completed) == 36 else 'BUILDING', 'updated': production.stamp(), 'completed_count': len(completed), 'total_resources': 36, 'resources': [completed[name] for name in production.RESOURCES if name in completed], 'required_corpus_sha256': production.sha(CORPUS), 'baseline': str(BASE), 'accepted_baseline_glyph_or_pixel_changes': 0, 'runtime_tested': False})
            print(f"PASS {len(completed)}/36 {item['resource']}", flush=True)
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--resource')
    args = parser.parse_args()
    worker(args.resource) if args.resource else batch()
