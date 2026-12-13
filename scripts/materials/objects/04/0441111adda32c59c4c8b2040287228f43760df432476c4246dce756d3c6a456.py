"""Re-rasterize every patch-required glyph in the 36 native PSP font assets (edge-fit revision).

The accepted 24x area-sampling preview is bound to the read-back records. This
builder writes a new candidate root only; it never edits prior font candidates,
archives, the ISO, or the frozen patch resource list.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import argparse
import copy
import hashlib
import json
import math
import shutil
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
BASE = WORK / 'production_fonts_20261204_r10'
ROOT = WORK / 'production_fonts_rasterized_20261205_r3'
CORPUS = AUDIT / 'production_font_corpus_20261204_r3.json'
PREVIEW = WORK / 'preview' / 'font_rasterization_20261205_r7' / 'preview_manifest.json'
PREVIEW_VALIDATION = AUDIT / 'preview_font_rasterization_validation_20261205_r7.json'
ARCHIVE_BASELINE = WORK / 'production_font_archive_20261205_r1'
ARCHIVE_REPORT = AUDIT / 'production_font_archive_validation_20261205_r1.json'
RASTER_FACTOR = 24
REQUIRED_PER_RESOURCE = 3242
SLOTS = range(6)
SIZES = (8, 16, 24)
VARIANTS = (0, 1)
RESOURCES = [f'textfont{slot}_{size}_{variant}' for slot in SLOTS for size in SIZES for variant in VARIANTS]
DEPENDENCIES = Path(_ptp_config.value('input_a8525084ac'))
sys.path.insert(0, str(DEPENDENCIES))
sys.path.insert(0, str(AUDIT))
import build_production_fonts_20261204 as production
import build_shadow_edge_preview_20261204 as edge
import build_font_similarity_matrix as matrix_module
import repair_final_font_cells_20261204_r11 as raster_driver
from PIL import Image, ImageDraw

def stamp() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat()

def read(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def write(path: Path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def bytes_sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def require_frozen_inputs(*, require_new_root: bool=True) -> tuple[set[str], dict, dict]:
    preview = read(PREVIEW)
    validation = read(PREVIEW_VALIDATION)
    archive = read(ARCHIVE_REPORT)
    corpus = read(CORPUS)
    if preview.get('status') != 'PREVIEW_ONLY' or preview.get('raster_factor') != RASTER_FACTOR:
        raise ValueError('The accepted raster preview is missing or its sampling settings changed')
    if validation.get('status') != 'PASS_PREVIEW_ONLY' or validation.get('user_preview_accepted') is not True:
        raise ValueError('The actual ten-character preview has not been accepted')
    if validation.get('sample_character_count') != 10 or validation.get('resource_count') != 36:
        raise ValueError('The accepted preview does not cover the expected sample/resources')
    if archive.get('status') != 'PASS' or archive.get('archive_root') != str(ARCHIVE_BASELINE):
        raise ValueError('Baseline font archive validation did not pass')
    if corpus.get('status') != 'PASS' or corpus.get('required_character_count') != REQUIRED_PER_RESOURCE:
        raise ValueError('Required glyph corpus identity/count changed')
    required = set(corpus['required_characters'])
    if len(required) != REQUIRED_PER_RESOURCE:
        raise ValueError('Required glyph corpus contains duplicates or a stale count')
    if len(preview.get('resources', [])) != 36:
        raise ValueError('Preview manifest has a different resource count')
    expected_names = set(RESOURCES)
    if {item.get('resource') for item in preview['resources']} != expected_names:
        raise ValueError('Preview resource names do not match the native font set')
    for page in preview.get('preview_pages', []):
        path = Path(page['path'])
        if not path.is_file() or sha(path) != page['sha256']:
            raise ValueError(f'Accepted preview page hash changed: {path}')
    if require_new_root and ROOT.exists():
        raise FileExistsError(f'Preserve previous candidates and select a new root: {ROOT}')
    return (required, preview, validation)

def resource_profile(name: str, report: dict, matrix) -> dict:
    slot, size, _variant = map(int, name.removeprefix('textfont').split('_'))
    profile = copy.deepcopy(report['profile'])
    if size == 24 and slot == 3:
        profile['em_by_size'] = float(profile['em_by_size']) * 0.98
    matrix.SCALE = RASTER_FACTOR
    matrix.SAMPLE_SIZE = size
    matrix.BASELINE = float(report['baseline_from_cell_top']) / size
    return profile

def fullwidth_punctuation_set(required: set[str], original16: dict) -> set[str]:
    return {char for char in required if char == '—' or (ord(char) >= 128 and unicodedata.category(char)[0] in 'PS' and (char in original16) and (abs(float(original16[char]['width']) - 16) < 1e-06))}

def assigned_advance(char: str, size: int, baseline_glyphs: dict, original16: dict, punctuation: set[str]) -> float:
    if char in punctuation:
        return float(size)
    if size == 16 and char in original16:
        return float(original16[char]['width'])
    return float(baseline_glyphs[char]['width'])

def render_required_glyph(char: str, size: int, advance: float, profile: dict, variant: int, matrix, palette):
    try:
        return (raster_driver.raster(char, size, advance, profile, variant, matrix, palette), 1.0)
    except ValueError as original_error:
        name = unicodedata.name(char, '')
        is_cjk = any((marker in name for marker in ('CJK UNIFIED IDEOGRAPH', 'CJK COMPATIBILITY IDEOGRAPH')))
        if is_cjk:
            factors = (0.98, 0.96, 0.94, 0.92, 0.9)
        else:
            factors = (0.9, 0.8, 0.7, 0.6, 0.5)
        for factor in factors:
            adjusted = copy.deepcopy(profile)
            adjusted['em_by_size'] = float(profile['em_by_size']) * factor
            try:
                rendered = raster_driver.raster(char, size, advance, adjusted, variant, matrix, palette)
                evidence = dict(rendered[2])
                evidence['glyph_em_fit_factor'] = factor
                return ((rendered[0], rendered[1], evidence), factor)
            except ValueError:
                continue
        raise ValueError(f'Raster cannot contain glyph {char!r} in its native advance: {original_error}') from original_error

def worker(name: str, required: set[str], preview_by_resource: dict) -> dict:
    if name not in RESOURCES:
        raise ValueError(f'Unexpected resource: {name}')
    output = ROOT / name
    stage = ROOT / '.staging' / name
    if output.exists() or stage.exists():
        raise FileExistsError(f'Preserving prior font output/staging: {(output if output.exists() else stage)}')
    slot, size, variant = map(int, name.removeprefix('textfont').split('_'))
    baseline_dir = BASE / name / 'readback'
    baseline_tree = read(baseline_dir / f'{name}.json')
    baseline_resx = read(baseline_dir / f'{name}.resx.json')
    report = read(BASE / name / 'resource_build_report.json')
    builder = production.configure_builder(name)
    matrix = builder.selected_preview.matrix
    profile = resource_profile(name, report, matrix)
    original16 = read(WORK / 'plain' / 'font_psb' / f'textfont{slot}_16_{variant}.json')['code']
    punctuation = fullwidth_punctuation_set(required, original16)
    before = copy.deepcopy(baseline_tree)
    tree = copy.deepcopy(baseline_tree)
    palette_path = baseline_dir / baseline_resx['Resources'][baseline_tree['source'][0]['pixel'].rsplit('#', 1)[1]]
    palette = builder.native_palette(palette_path)
    transparent_index = next((i for i, entry in enumerate(palette) if entry[3] == 0), None)
    if transparent_index is None:
        raise ValueError(f'No true transparent index in native palette: {name}')
    stage.mkdir(parents=True)
    input_dir, built_dir, read_dir = (stage / part for part in ('input', 'built', 'readback'))
    shutil.copytree(baseline_dir, input_dir)
    built_dir.mkdir()
    read_dir.mkdir()
    ready = {}
    height_changes = 0
    bearing_changes = 0
    fractional_storage_widths = 0
    glyph_scale_adjustments = {}
    zero_coverage_failures = []
    outside_alpha_pixels = 0
    max_outside_alpha = 0
    expected_advance_mismatches = []
    old_page_count = len(baseline_tree['source'])
    preview_samples = {record['character']: record for record in preview_by_resource[name]['samples']}
    required_in_baseline = required.intersection(before['code'])
    if len(required_in_baseline) != len(required):
        raise ValueError(f'Baseline is missing required font mappings: {name}')
    for char in sorted(required, key=ord):
        if char.isspace():
            continue
        advance = assigned_advance(char, size, before['code'], original16, punctuation)
        old_glyph = before['code'][char]
        if abs(advance - float(old_glyph['width'])) > 1e-06:
            expected_advance_mismatches.append({'character': char, 'old': old_glyph['width'], 'new': advance})
        (bitmap, metrics, evidence), glyph_factor = render_required_glyph(char, size, advance, profile, variant, matrix, palette)
        indexed = edge.quantize(bitmap, palette)
        native = indexed.convert('RGBA')
        visible = native.getchannel('A').point(lambda value: 255 if value > 2 else 0)
        if visible.getbbox() is None:
            zero_coverage_failures.append(char)
            continue
        expected_storage_width = math.ceil(advance)
        if int(metrics['w']) != expected_storage_width:
            raise ValueError(f'Raster storage width is not the pixel ceiling of its native advance: {name}/{char}')
        fractional_storage_widths += int(abs(expected_storage_width - advance) > 1e-06)
        if int(old_glyph['height']) != int(metrics['height']):
            raise ValueError(f'Raster changed nominal font height: {name}/{char}')
        height_changes += int(int(old_glyph['h']) != int(metrics['h']))
        bearing_changes += int(any((float(old_glyph[key]) != float(metrics[key]) for key in ('a', 'b', 'd'))))
        outside_alpha_pixels += int(evidence['outside_cell_native_alpha_pixels_discarded'])
        max_outside_alpha = max(max_outside_alpha, int(evidence['outside_cell_discarded_alpha_max']))
        if glyph_factor != 1.0:
            glyph_scale_adjustments[char] = glyph_factor
        ready[char] = (indexed, metrics, evidence)
    if expected_advance_mismatches:
        raise ValueError(f'The accepted profile would change native advances in {name}: {expected_advance_mismatches[:8]}')
    if zero_coverage_failures:
        raise ValueError(f'Non-space required glyphs quantized blank in {name}: {zero_coverage_failures[:20]}')
    if len(ready) + sum((char.isspace() for char in required)) != len(required):
        raise ValueError(f'Not every required glyph was rasterized or preserved: {name}')
    resx = read(input_dir / f'{name}.resx.json')
    next_resource_id = max(map(int, resx['Resources']))
    page_size = 256 if size == 8 else 512
    page = None
    x = y = row_height = 0
    current_page_id = None
    current_relative = None
    new_pages = []
    added_mapping = {}

    def make_page():
        nonlocal page, x, y, row_height, next_resource_id, current_page_id, current_relative
        next_resource_id += 1
        current_page_id = len(tree['source'])
        x = y = 2
        row_height = 0
        page = Image.new('P', (page_size, page_size), transparent_index)
        page.putpalette([value for color in palette for value in color[:3]] + [0] * (768 - 48))
        page.info['transparency'] = bytes((color[3] for color in palette))
        current_relative = f'{name}/raster24_page_{current_page_id}.png'
        (input_dir / name).mkdir(exist_ok=True)
        resx['Resources'][str(next_resource_id)] = current_relative
        tree['source'].append({**tree['source'][0], 'width': page_size, 'height': page_size, 'pixel': f'#resource#{next_resource_id}'})
        new_pages.append(current_page_id)

    def flush_page():
        if page is not None and current_relative is not None:
            page.save(input_dir / current_relative, bits=4)
    for char, (indexed, metrics, _evidence) in ready.items():
        glyph_w, glyph_h = indexed.size
        if page is None:
            make_page()
        if x + glyph_w + 2 > page_size:
            x = 2
            y += row_height
            row_height = 0
        if y + glyph_h + 2 > page_size:
            flush_page()
            make_page()
        if x + glyph_w + 2 > page_size or y + glyph_h + 2 > page_size:
            raise ValueError(f'Single glyph cannot fit an empty atlas page: {name}/{char}/{glyph_w}x{glyph_h}')
        page.paste(indexed, (x, y))
        old = before['code'][char]
        tree['code'][char] = {**metrics, 'id': current_page_id, 'x': x, 'y': y}
        added_mapping[char] = {'old_record_sha256': bytes_sha(json.dumps(old, sort_keys=True, ensure_ascii=False).encode('utf-8')), 'new_record_sha256': bytes_sha(json.dumps(tree['code'][char], sort_keys=True, ensure_ascii=False).encode('utf-8'))}
        x += glyph_w + 2
        row_height = max(row_height, glyph_h + 2)
    flush_page()
    padding_checks = []
    for page_id in new_pages:
        descriptor = tree['source'][page_id]
        resource_id = descriptor['pixel'].rsplit('#', 1)[1]
        page_path = input_dir / resx['Resources'][resource_id]
        indexed_page = Image.open(page_path)
        mask = Image.new('1', indexed_page.size)
        painter = ImageDraw.Draw(mask)
        for char in ready:
            glyph = tree['code'][char]
            if int(glyph['id']) != page_id:
                continue
            left, top = (int(glyph['x']), int(glyph['y']))
            right, bottom = (left + int(glyph['w']), top + int(glyph['h']))
            painter.rectangle((left, top, right - 1, bottom - 1), fill=1)
        alpha = indexed_page.convert('RGBA').getchannel('A')
        outside = mask.point(lambda value: 255 if value == 0 else 0)
        alpha_outside = Image.new('L', alpha.size)
        alpha_outside.paste(alpha, mask=outside)
        if alpha_outside.getbbox():
            raise ValueError(f'Non-transparent unoccupied pixels on new atlas page: {name}/{page_id}')
        padding_checks.append({'page': page_id, 'transparent_index': transparent_index, 'unoccupied_pixels': sum((value == 0 for value in mask.get_flattened_data())), 'unoccupied_alpha_zero': True})
    write(input_dir / f'{name}.json', tree)
    write(input_dir / f'{name}.resx.json', resx)
    psb = built_dir / f'{name}.psb'
    pack_log = builder.run([builder.PSBUILD, '-v', '2', '-p', 'psp', '-ns', '-o', psb, input_dir / f'{name}.json'], input_dir)
    read_log = builder.run([builder.PSBDECOMPILE, '-o', read_dir, psb], read_dir)
    actual, actual_pages = matrix_module.read_font(read_dir, name)
    if actual != tree:
        raise ValueError(f'Native compiler/readback font tree differs: {name}')
    expected_tree, expected_pages = matrix_module.read_font(input_dir, name)
    if expected_tree != actual:
        raise ValueError(f'Input and native readback trees differ: {name}')
    for page_id, expected_page in expected_pages.items():
        actual_page = actual_pages[page_id]
        if actual_page.size != expected_page.size or actual_page.tobytes() != expected_page.tobytes():
            raise ValueError(f'Native readback atlas pixels differ from compiled input: {name}/{page_id}')
    original_tree, original_pages = matrix_module.read_font(baseline_dir, name)
    if len(actual['code']) != len(original_tree['code']):
        raise ValueError(f'Font mapping count changed: {name}')
    required_lookup_checks = 0
    unrequired_record_checks = 0
    untouched_original_pixels = 0
    for char in required:
        glyph, bitmap = matrix_module.extract_glyph(actual, actual_pages, char)
        if char.isspace():
            old_glyph, old_bitmap = matrix_module.extract_glyph(original_tree, original_pages, char)
            if glyph != old_glyph or bitmap.size != old_bitmap.size or bitmap.tobytes() != old_bitmap.tobytes():
                raise ValueError(f'Whitespace glyph changed: {name}/{ord(char):04X}')
        elif bitmap.getchannel('A').point(lambda value: 255 if value > 2 else 0).getbbox() is None:
            raise ValueError(f'Required glyph is blank after native readback: {name}/{ord(char):04X}')
        if not 0 <= glyph['x'] <= glyph['x'] + glyph['w'] <= actual_pages[int(glyph['id'])].width:
            raise ValueError(f'Glyph outside atlas horizontally: {name}/{ord(char):04X}')
        if not 0 <= glyph['y'] <= glyph['y'] + glyph['h'] <= actual_pages[int(glyph['id'])].height:
            raise ValueError(f'Glyph outside atlas vertically: {name}/{ord(char):04X}')
        if float(glyph['width']) != float(original_tree['code'][char]['width']):
            raise ValueError(f'Native advance changed after font rebuild: {name}/{ord(char):04X}')
        required_lookup_checks += 1
    for char in set(original_tree['code']) - required:
        old_glyph, old_bitmap = matrix_module.extract_glyph(original_tree, original_pages, char)
        new_glyph, new_bitmap = matrix_module.extract_glyph(actual, actual_pages, char)
        if old_glyph != new_glyph or old_bitmap.size != new_bitmap.size or old_bitmap.tobytes() != new_bitmap.tobytes():
            raise ValueError(f'Unrequired glyph changed: {name}/{ord(char):04X}')
        unrequired_record_checks += 1
    for page_id, old_page in original_pages.items():
        new_page = actual_pages[page_id]
        if old_page.size != new_page.size or old_page.tobytes() != new_page.tobytes():
            raise ValueError(f'Original atlas page changed: {name}/{page_id}')
        untouched_original_pixels += old_page.width * old_page.height
    sample_result = []
    expected_samples = preview_samples
    for char, expected_sample in expected_samples.items():
        glyph, bitmap = matrix_module.extract_glyph(actual, actual_pages, char)
        digest = bytes_sha(bitmap.tobytes())
        if digest != expected_sample['candidate_record_sha256']:
            raise ValueError(f'Full build differs from accepted preview pixels: {name}/{char}')
        sample_result.append({'character': char, 'sha256': digest, 'matches_accepted_preview': True})
    slot, size, variant = map(int, name.removeprefix('textfont').split('_'))
    nonspace_required = len([char for char in required if not char.isspace()])
    source_psb = BASE / name / 'built' / f'{name}.psb'
    local_report = {'status': 'PASS', 'generated': stamp(), 'resource': name, 'slot_size_variant': {'slot': slot, 'size': size, 'variant': variant}, 'baseline_root': str(BASE), 'baseline_psb_sha256': sha(source_psb), 'compiled_psb_sha256': sha(psb), 'compiled_psb_bytes': psb.stat().st_size, 'required_corpus_sha256': sha(CORPUS), 'accepted_preview_manifest_sha256': sha(PREVIEW), 'raster_factor': RASTER_FACTOR, 'downsample_filter': 'BOX area averaging', 'quantization': 'actual resource CI4 palette, premultiplied alpha/light distance', 'profile': profile, 'required_character_count': len(required), 'regenerated_nonspace_glyph_count': len(ready), 'preserved_required_whitespace_glyph_count': len(required) - nonspace_required, 'required_lookup_checks': required_lookup_checks, 'unrequired_mapping_record_and_pixel_checks': unrequired_record_checks, 'mapping_count': len(actual['code']), 'advance_changes': 0, 'native_cell_width_changes': 0, 'fractional_advance_storage_width_rounded_up_count': fractional_storage_widths, 'nominal_font_height_changes': 0, 'raster_derived_bearing_change_count': bearing_changes, 'raster_derived_bitmap_height_change_count': height_changes, 'new_atlas_page_count': len(new_pages), 'atlas_page_count': len(actual['source']), 'original_atlas_page_count': old_page_count, 'original_atlas_pages_pixel_identical': True, 'original_atlas_pixels_checked': untouched_original_pixels, 'new_atlas_padding': padding_checks, 'outside_native_alpha_pixel_count_discarded': outside_alpha_pixels, 'maximum_discarded_outside_alpha': max_outside_alpha, 'accepted_preview_sample_records': sample_result, 'glyph_em_fit_adjustments': glyph_scale_adjustments, 'all_input_and_native_readback_trees_and_pages_exact': True, 'source_iso_modified': False, 'runtime_tested': False, 'pack_log': pack_log, 'readback_log': read_log}
    write(stage / 'resource_build_report.json', local_report)
    write(stage / 'rasterized_glyph_manifest.json', {'resource': name, 'glyphs': added_mapping})
    stage.rename(output)
    return {'resource': name, 'path': str(output / 'built' / f'{name}.psb'), 'sha256': local_report['compiled_psb_sha256'], 'bytes': local_report['compiled_psb_bytes'], 'required_glyphs': required_lookup_checks}

def batch() -> None:
    required, preview, validation = require_frozen_inputs()
    if len(required) != REQUIRED_PER_RESOURCE:
        raise ValueError('Required corpus count changed after frozen input validation')
    ROOT.mkdir(parents=True, exist_ok=False)
    preview_by_resource = {item['resource']: item for item in preview['resources']}
    write(ROOT / 'input_identity.json', {'baseline_font_root': str(BASE), 'baseline_archive_root': str(ARCHIVE_BASELINE), 'baseline_archive_sha256': sha(ARCHIVE_REPORT), 'corpus': str(CORPUS), 'corpus_sha256': sha(CORPUS), 'accepted_preview_manifest': str(PREVIEW), 'accepted_preview_manifest_sha256': sha(PREVIEW), 'preview_validation': str(PREVIEW_VALIDATION), 'preview_validation_sha256': sha(PREVIEW_VALIDATION), 'user_preview_accepted': True, 'created': stamp(), 'runtime_tested': False})
    completed = {}
    write(ROOT / 'build_checkpoint.json', {'status': 'BUILDING', 'completed_count': 0, 'total_resources': 36, 'required_glyphs_per_resource': len(required), 'raster_factor': RASTER_FACTOR, 'runtime_tested': False, 'resources': []})

    def invoke(name: str):
        log = ROOT / 'logs' / f'{name}.log'
        log.parent.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, '-X', 'utf8', __file__, '--resource', name]
        with log.open('w', encoding='utf-8', newline='\n') as stream:
            result = subprocess.run(command, cwd=WORK, stdout=stream, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
        if result.returncode:
            raise RuntimeError(f'Raster build failed for {name}; see {log}')
        report = read(ROOT / name / 'resource_build_report.json')
        psb = ROOT / name / 'built' / f'{name}.psb'
        if report.get('status') != 'PASS' or report['compiled_psb_sha256'] != sha(psb):
            raise ValueError(f'Resource report/hash mismatch: {name}')
        return {'resource': name, 'path': str(psb), 'sha256': sha(psb), 'bytes': psb.stat().st_size, 'required_glyphs': report['required_lookup_checks']}
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {pool.submit(invoke, name): name for name in RESOURCES}
        for future in as_completed(jobs):
            name = jobs[future]
            item = future.result()
            completed[name] = item
            ordered = [completed[n] for n in RESOURCES if n in completed]
            write(ROOT / 'build_checkpoint.json', {'status': 'PASS' if len(completed) == 36 else 'BUILDING', 'updated': stamp(), 'completed_count': len(completed), 'total_resources': 36, 'required_glyphs_per_resource': len(required), 'raster_factor': RASTER_FACTOR, 'runtime_tested': False, 'resources': ordered})
            print(f"PASS {len(completed)}/36 {name}: {item['required_glyphs']} lookups", flush=True)
    if len(completed) != 36:
        raise RuntimeError('Incomplete font batch')
    final = read(ROOT / 'build_checkpoint.json')
    final['status'] = 'PASS'
    final['completed_at'] = stamp()
    write(ROOT / 'build_checkpoint.json', final)
    print(json.dumps({'status': 'PASS', 'root': str(ROOT), 'resources': len(completed), 'required_characters_per_resource': len(required)}, ensure_ascii=False, indent=2))

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resource', choices=RESOURCES)
    args = parser.parse_args()
    if args.resource:
        required, preview, _validation = require_frozen_inputs(require_new_root=False)
        if not ROOT.is_dir():
            raise FileNotFoundError(f'Batch root has not been created: {ROOT}')
        preview_by_resource = {item['resource']: item for item in preview['resources']}
        item = worker(args.resource, required, preview_by_resource)
        print(json.dumps(item, ensure_ascii=False), flush=True)
    else:
        batch()
if __name__ == '__main__':
    main()
