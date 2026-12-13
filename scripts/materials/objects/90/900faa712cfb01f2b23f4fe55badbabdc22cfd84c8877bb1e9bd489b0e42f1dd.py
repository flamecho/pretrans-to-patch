from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import copy
import hashlib
import json
import shutil
import subprocess
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_757bfb378e'))
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
PLAIN_FONT = WORK / 'plain' / 'font_psb'
FULL_COVERAGE = AUDIT / 'user_selected_font_full_coverage_20261203_r3.json'
SCRATCH_ROOT = WORK / 'scratch_user_font_replacement_20261204_r1'
SAMPLE_ROOT = WORK / 'scratch_wenyuan_preview_20261204_r11'
PSBUILD = Path(_ptp_config.value('input_5cae5823d8'))
PSBDECOMPILE = Path(_ptp_config.value('input_bae05d1c68'))
PADDING = 1
SLOT_FACES = {0: ('hei_400', '霞鹜975黑 400W'), 1: ('wenkai_light', '霞鹜文楷 Light'), 2: ('wenyuan_round_regular', '文渊圆体 Regular（400字重）'), 3: ('hei_400', '霞鹜975黑 400W'), 4: ('hei_400', '霞鹜975黑 400W'), 5: ('wenyuan_round_regular', '文渊圆体 Regular（400字重）')}
SAMPLE_CHARS = {8: 'あいうえおかきくけこ', 16: '彩雪晴明和泉道式神字', 24: '彩雪晴明和泉道式神字'}
sys.path.insert(0, str(AUDIT))
import build_user_selected_font_preview as selected_preview

def run(args: list[object], cwd: Path) -> str:
    result = subprocess.run([str(arg) for arg in args], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    output = result.stdout + result.stderr
    if result.returncode:
        raise RuntimeError(f'Command failed ({result.returncode}): {args}\n{output[-6000:]}')
    return output

def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while (chunk := stream.read(1024 * 1024)):
            digest.update(chunk)
    return digest.hexdigest()

def selected_profile(slot: int) -> dict:
    face_key, candidate = SLOT_FACES[slot]
    profile = {'source': slot, 'label': selected_preview.matrix.SOURCE_LABELS[slot], 'face': face_key, 'candidate': candidate, 'weight': None, 'thin': 0.0, 'bold': 0.0, 'outline_variant_0': 0.0, 'outline_variant_1': 0.0, 'variant_shift_x_ratio': 0.0, 'variant_shift_y_ratio': 0.0, 'variant_shift_alpha': 1.0}
    selected_preview.matrix.PROFILES = [profile]
    selected_preview.matrix.calibrate_profiles()
    if slot in (2, 5):
        profile.update({'fill_gamma': 1.0, 'shadow_gamma': 1.0, 'outline_variant_0': 0.0, 'outline_variant_1': 0.0, 'variant_shift_x_ratio': 0.0, 'variant_shift_y_ratio': 0.0, 'variant_shift_alpha': 0.0, 'native_variant_masks': True, 'downsample_filter': 'BOX'})
    return profile

def assigned_advance(char: str, size: int, reference_code: dict) -> float:
    if char == '·':
        return size / 2
    if char == '—':
        dash = reference_code.get('―')
        return float(dash['width']) if dash else float(size)
    if size == 8 and char in reference_code:
        return float(reference_code[char]['width']) * 8 / 16
    if unicodedata.east_asian_width(char) in {'F', 'W'}:
        return float(size)
    return float(size) / 2

def palette_rgba() -> list[tuple[int, int, int, int]]:
    alphas = [0, 36, 73, 109, 146, 182, 219, 255]
    return [(color, color, color, alpha) for color in (0, 255) for alpha in alphas]

@lru_cache(maxsize=8)
def palette_lookup(palette: tuple[tuple[int, int, int, int], ...]) -> bytes:
    """Map grayscale RGBA raster pixels to the closest native CI4 palette entry."""
    lookup = bytearray(256 * 256)
    for shade in range(256):
        for alpha in range(256):
            lookup[shade * 256 + alpha] = min(range(len(palette)), key=lambda index: 3 * (shade - palette[index][0]) ** 2 + (alpha - palette[index][3]) ** 2)
    return bytes(lookup)

def build_indexed_glyph(rgba, palette: list[tuple[int, int, int, int]]):
    from PIL import Image
    lookup = palette_lookup(tuple(palette))
    transparent_index = next((index for index, color in enumerate(palette) if color[3] == 0), 0)
    indices = [transparent_index if alpha == 0 else lookup[(red + green + blue) // 3 * 256 + alpha] for red, green, blue, alpha in rgba.get_flattened_data()]
    glyph = Image.new('P', rgba.size, 0)
    glyph.putpalette([component for color in palette for component in color[:3]] + [0] * (768 - 16 * 3))
    glyph.putdata(indices)
    glyph.info['transparency'] = bytes((color[3] for color in palette))
    return glyph

def new_indexed_page(size: tuple[int, int], palette: list[tuple[int, int, int, int]]):
    from PIL import Image
    page = Image.new('P', size, 0)
    page.putpalette([component for color in palette for component in color[:3]] + [0] * (768 - 16 * 3))
    page.info['transparency'] = bytes((color[3] for color in palette))
    return page

def native_palette(image_path: Path) -> list[tuple[int, int, int, int]]:
    from PIL import Image
    image = Image.open(image_path)
    if image.mode != 'P':
        raise ValueError(f'Expected native CI4 palette image: {image_path}')
    colors = image.getpalette()
    alpha = image.info.get('transparency', b'')
    if colors is None or len(colors) < 16 * 3:
        raise ValueError(f'Native CI4 palette is incomplete: {image_path}')
    return [(colors[index * 3], colors[index * 3 + 1], colors[index * 3 + 2], alpha[index] if index < len(alpha) else 255) for index in range(16)]

def main() -> None:
    from PIL import Image
    if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] not in ('--sample', '--sample-thin', '--sample-thinner', '--sample-native-raster', '--sample-white-outline-a', '--sample-white-outline-b', '--sample-white-no-outline')):
        raise SystemExit('Usage: python build_user_selected_font_resource.py textfont{0..5}_{8|16|24}_{0|1} [--sample|--sample-thin|--sample-thinner|--sample-native-raster|--sample-white-outline-a|--sample-white-outline-b|--sample-white-no-outline]')
    resource_name = sys.argv[1]
    sample_only = len(sys.argv) == 3
    thin_sample = len(sys.argv) == 3 and sys.argv[2] in ('--sample-thin', '--sample-thinner')
    thinner_sample = len(sys.argv) == 3 and sys.argv[2] == '--sample-thinner'
    native_raster_sample = len(sys.argv) == 3 and sys.argv[2] == '--sample-native-raster'
    white_outline_level = sys.argv[2].rsplit('-', 1)[-1] if len(sys.argv) == 3 and sys.argv[2] in ('--sample-white-outline-a', '--sample-white-outline-b') else None
    white_no_outline_sample = len(sys.argv) == 3 and sys.argv[2] == '--sample-white-no-outline'
    parts = resource_name.removeprefix('textfont').split('_')
    if len(parts) != 3 or not all((part.isdigit() for part in parts)):
        raise ValueError(f'Invalid font resource name: {resource_name}')
    slot, size, variant = map(int, parts)
    if slot not in SLOT_FACES or size not in SAMPLE_CHARS or variant not in (0, 1):
        raise ValueError(f'Unsupported font resource: {resource_name}')
    scratch_root = SAMPLE_ROOT if sample_only else SCRATCH_ROOT
    scratch = scratch_root / resource_name
    if scratch.exists():
        raise FileExistsError(f'Keep existing probe evidence and choose a new path: {scratch}')
    input_dir = scratch / 'input'
    build_dir = scratch / 'built'
    readback_dir = scratch / 'readback'
    input_dir.mkdir(parents=True)
    build_dir.mkdir()
    readback_dir.mkdir()
    report = read_json(FULL_COVERAGE)
    required_chars = set(report['required_characters'])
    if sample_only:
        required_chars &= set(SAMPLE_CHARS[size])
    source_json = PLAIN_FONT / f'{resource_name}.json'
    source_resx = PLAIN_FONT / f'{resource_name}.resx.json'
    source_psb = PLAIN_FONT / f'{resource_name}.psb'
    for path in (source_json, source_resx, source_psb):
        shutil.copy2(path, input_dir / path.name)
    shutil.copytree(PLAIN_FONT / resource_name, input_dir / resource_name)
    tree = read_json(input_dir / source_json.name)
    resx = read_json(input_dir / source_resx.name)
    original_code = copy.deepcopy(tree['code'])
    original_sources = copy.deepcopy(tree['source'])
    preserved_spacing = {char for char in required_chars if char.isspace() and char in original_code}
    generated_chars = sorted(required_chars - preserved_spacing, key=ord)
    missing_mappings = required_chars - set(original_code)
    rewritten_mappings = (required_chars & set(original_code)) - preserved_spacing
    matrix = selected_preview.matrix
    matrix.SCALE = 16
    matrix.SAMPLE_SIZE = size
    sample_chars = SAMPLE_CHARS[size]
    available_sample = ''.join((char for char in sample_chars if char in original_code))
    if len(available_sample) < 6:
        raise ValueError(f'Insufficient native calibration glyphs for {resource_name}')
    matrix.CHARS = available_sample
    profile = selected_profile(slot)
    if thin_sample:
        profile.update({'thin': 0.25 if thinner_sample else 0.125, 'outline_variant_0': 0.0625, 'outline_variant_1': 0.09375 if thinner_sample else 0.125, 'variant_shift_ratio': 0.075 if thinner_sample else 0.1, 'variant_shift_alpha': 0.2 if thinner_sample else 0.25})
    if native_raster_sample:
        thin_radius, shift_x, shift_y, shift_alpha, outline = (0.125, 0.88, 0.82, 0.6, 0.125) if slot == 2 else (0.21875, 0.7, 0.75, 0.9, 0.0625)
        profile.update({'thin': thin_radius, 'bold': 0.0, 'outline_variant_0': 0.0, 'outline_variant_1': outline, 'variant_shift_x_ratio': shift_x, 'variant_shift_y_ratio': shift_y, 'variant_shift_alpha': shift_alpha, 'native_variant_masks': True})
    if white_outline_level:
        if white_outline_level == 'a':
            slot_parameters = {2: {'thin': 0.0, 'bold': 0.125, 'fill_gamma': 0.62, 'shadow_gamma': 0.72, 'outline_variant_1': 0.25, 'variant_shift_x_ratio': 0.88, 'variant_shift_y_ratio': 0.82, 'variant_shift_alpha': 0.82}, 5: {'thin': 0.0, 'bold': 0.125, 'fill_gamma': 0.55, 'shadow_gamma': 0.68, 'outline_variant_1': 0.125, 'variant_shift_x_ratio': 0.7, 'variant_shift_y_ratio': 0.75, 'variant_shift_alpha': 0.95}}
        else:
            slot_parameters = {2: {'thin': 0.0, 'bold': 0.1875, 'fill_gamma': 0.42, 'shadow_gamma': 0.55, 'outline_variant_1': 0.3125, 'variant_shift_x_ratio': 0.88, 'variant_shift_y_ratio': 0.82, 'variant_shift_alpha': 0.95}, 5: {'thin': 0.0, 'bold': 0.1875, 'fill_gamma': 0.4, 'shadow_gamma': 0.55, 'outline_variant_1': 0.1875, 'variant_shift_x_ratio': 0.7, 'variant_shift_y_ratio': 0.75, 'variant_shift_alpha': 1.0}}
        if slot not in slot_parameters:
            raise ValueError(f'White/outline tuning samples are only defined for slots 2 and 5: {resource_name}')
        profile.update({**slot_parameters[slot], 'outline_variant_0': 0.0, 'native_variant_masks': True})
    if white_no_outline_sample:
        if slot not in (2, 5):
            raise ValueError(f'White no-outline samples are only defined for slots 2 and 5: {resource_name}')
        profile.update({'thin': 0.0, 'bold': 0.0, 'fill_gamma': 0.5, 'shadow_gamma': 1.0, 'outline_variant_0': 0.0, 'outline_variant_1': 0.0, 'variant_shift_x_ratio': 0.0, 'variant_shift_y_ratio': 0.0, 'variant_shift_alpha': 0.0, 'native_variant_masks': True})
    reference_code = read_json(PLAIN_FONT / f'textfont{slot}_16_0.json')['code']
    first_page = original_sources[0]
    source_width = 256 if size == 8 else 512
    source_height = 256 if size == 8 else 512
    page_width, page_height = (source_width, source_height)
    pages = []
    first_pixel_id = first_page['pixel'].rsplit('#', 1)[1]
    palette_image_path = input_dir / resx['Resources'][first_pixel_id]
    palette = native_palette(palette_image_path)
    current = new_indexed_page((page_width, page_height), palette)
    cursor_x = PADDING
    cursor_y = PADDING
    row_height = 0
    page_records = []
    palette_resource_ref = first_page['pal']
    palette_resource_id = palette_resource_ref.rsplit('#', 1)[1]
    first_pixel_resource_id = max(map(int, resx['Resources'])) + 1
    additions = {}

    def flush_page() -> None:
        nonlocal current, cursor_x, cursor_y, row_height
        page_index = len(pages)
        indexed = current
        filename = f'extension_{page_index:02d}.png'
        relative_path = f'{resource_name}/{filename}'
        indexed.save(input_dir / relative_path, format='PNG', bits=4)
        pixel_resource_id = str(first_pixel_resource_id + page_index)
        resource_id = pixel_resource_id
        resx['Resources'][resource_id] = relative_path
        tree['source'].append({'height': page_height, 'pal': palette_resource_ref, 'palType': first_page['palType'], 'pixel': f'#resource#{resource_id}', 'type': first_page['type'], 'width': page_width})
        pages.append(relative_path)
        page_records.append({'page_id': len(original_sources) + page_index, 'palette_resource_id': palette_resource_id, 'resource_id': resource_id, 'resource_path': relative_path, 'width': page_width, 'height': page_height, 'palette_resource_ref': palette_resource_ref})
        current = new_indexed_page((page_width, page_height), palette)
        cursor_x = PADDING
        cursor_y = PADDING
        row_height = 0
    total = len(generated_chars)
    for index, char in enumerate(generated_chars, start=1):
        advance = assigned_advance(char, size, reference_code)
        bitmap, metrics = matrix.bake(char, size, advance, profile, variant)
        indexed_glyph = build_indexed_glyph(bitmap, palette)
        cell_width = bitmap.width + PADDING * 2
        cell_height = bitmap.height + PADDING * 2
        if cell_width > page_width - PADDING * 2 or cell_height > page_height - PADDING * 2:
            raise ValueError(f'Glyph exceeds texture page: {resource_name}/{char}')
        if cursor_x + cell_width > page_width:
            cursor_x = PADDING
            cursor_y += row_height
            row_height = 0
        if cursor_y + cell_height > page_height:
            flush_page()
        glyph_x = cursor_x + PADDING
        glyph_y = cursor_y + PADDING
        current.paste(indexed_glyph, (glyph_x, glyph_y))
        tree['code'][char] = {**metrics, 'id': len(original_sources) + len(pages), 'x': glyph_x, 'y': glyph_y}
        additions[char] = {'width': advance, 'id': len(original_sources) + len(pages), 'x': glyph_x, 'y': glyph_y, 'w': int(bitmap.width), 'h': int(bitmap.height)}
        cursor_x += cell_width
        row_height = max(row_height, cell_height)
        if index % 250 == 0 or index == total:
            print(f'{resource_name}: baked {index}/{total} glyphs', flush=True)
    if additions:
        flush_page()
    write_json(input_dir / source_json.name, tree)
    write_json(input_dir / source_resx.name, resx)
    built_psb = build_dir / source_psb.name
    pack_log = run([PSBUILD, '-v', '2', '-p', 'psp', '-ns', '-o', built_psb, input_dir / source_json.name], input_dir)
    read_log = run([PSBDECOMPILE, '-o', readback_dir, built_psb], readback_dir)
    output_tree = read_json(readback_dir / source_json.name)
    output_resx = read_json(readback_dir / source_resx.name)
    if not required_chars.issubset(set(output_tree['code'])):
        omitted = sorted(required_chars - set(output_tree['code']), key=ord)
        raise ValueError(f"Required glyph records missing after readback: {''.join(omitted[:80])}")
    if any((output_tree['code'].get(char) != glyph for char, glyph in original_code.items() if char not in required_chars)):
        raise ValueError('A non-required original glyph record changed')
    if not all((char in output_tree['code'] for char in required_chars)):
        raise ValueError('A required glyph mapping is missing after readback')
    if any((int(output_tree['code'][char]['id']) < len(original_sources) for char in required_chars - preserved_spacing)):
        raise ValueError('A required glyph still points to an original Japanese atlas page')
    if len(output_tree['source']) != len(original_sources) + len(pages):
        raise ValueError('Texture page count changed after pack/readback')
    original_font, original_pages = matrix.read_font(PLAIN_FONT, resource_name)
    output_font, output_pages = matrix.read_font(readback_dir, resource_name)
    for page_id in range(len(original_sources)):
        if output_pages[page_id].size != original_pages[page_id].size:
            raise ValueError(f'Existing page dimensions changed: page {page_id}')
        if output_pages[page_id].tobytes() != original_pages[page_id].tobytes():
            raise ValueError(f'Existing page pixels changed: page {page_id}')
    output_source = output_tree['source']
    for page in page_records:
        page_id = page['page_id']
        source_record = output_source[page_id]
        if source_record['pal'] != palette_resource_ref:
            raise ValueError(f'New texture page uses an unexpected palette: {page_id}')
        resource_id = source_record['pixel'].rsplit('#', 1)[1]
        output_image_path = readback_dir / output_resx['Resources'][resource_id]
        expected_image_path = input_dir / page['resource_path']
        expected_image = Image.open(expected_image_path)
        output_image = Image.open(output_image_path)
        if expected_image.getpalette() != output_image.getpalette():
            raise ValueError(f'New texture page palette changed after readback: {page_id}')
        expected_indices = list(expected_image.get_flattened_data())
        expected_alpha = expected_image.info.get('transparency', b'')
        output_alpha = output_image.info.get('transparency', b'')
        alpha_mismatch = any(((expected_alpha[index] if index < len(expected_alpha) else 255) != (output_alpha[index] if index < len(output_alpha) else 255) for index in set(expected_indices)))
        if alpha_mismatch:
            raise ValueError(f'New texture page alpha ramp changed after readback: {page_id}')
        if expected_indices != list(output_image.get_flattened_data()):
            raise ValueError(f'New texture page pixel indices changed after readback: {page_id}')
    generated_colors = {color for page_id in range(len(original_sources), len(output_pages)) for _, color in output_pages[page_id].getcolors(output_pages[page_id].width * output_pages[page_id].height)}
    if variant == 0:
        if not any((red > 240 and green > 240 and (blue > 240) and (alpha > 0) for red, green, blue, alpha in generated_colors)):
            raise ValueError('Generated clean glyph pages lost the visible white ink')
    else:
        if not any((red > 180 and green > 180 and (blue > 180) and (alpha > 0) for red, green, blue, alpha in generated_colors)):
            raise ValueError('Generated shadow variant lost the white glyph fill')
        has_dark_outline = profile['outline_variant_1'] > 0 and profile['variant_shift_alpha'] > 0
        if has_dark_outline and (not any((red < 80 and green < 80 and (blue < 80) and (alpha > 0) for red, green, blue, alpha in generated_colors))):
            raise ValueError('Generated shadow variant lost the native dark outline')
        if not has_dark_outline and any((red < 80 and green < 80 and (blue < 80) and (alpha > 0) for red, green, blue, alpha in generated_colors)):
            raise ValueError('Outline-free variant unexpectedly contains dark ink')
    for char, record in additions.items():
        glyph, bitmap = matrix.extract_glyph(output_font, output_pages, char)
        if bitmap.getchannel('A').getbbox() is None:
            raise ValueError(f'Readback glyph is blank: {char}')
        if float(glyph['width']) != float(record['width']):
            raise ValueError(f'Readback advance changed: {char}')
        if int(glyph['id']) != int(record['id']):
            raise ValueError(f'Readback page id changed: {char}')
        if bitmap.size != (record['w'], record['h']):
            raise ValueError(f'Readback bitmap bounds changed: {char}')
    output = {'status': 'PASS', 'test_only': True, 'sample_only': sample_only, 'source_iso_modified': False, 'translation_database_modified': False, 'resource': resource_name, 'selected_font': SLOT_FACES[slot][1], 'slot_size_variant': {'slot': slot, 'size': size, 'variant': variant}, 'baking_parameters': {'thin_radius': profile['thin'], 'bold_radius': profile['bold'], 'fill_gamma': profile.get('fill_gamma', 1.0), 'shadow_gamma': profile.get('shadow_gamma', 1.0), 'outline_variant_0': profile['outline_variant_0'], 'outline_variant_1': profile['outline_variant_1'], 'variant_shift_x_ratio': profile['variant_shift_x_ratio'], 'variant_shift_y_ratio': profile['variant_shift_y_ratio'], 'variant_shift_alpha': profile['variant_shift_alpha'], 'downsample_filter': profile.get('downsample_filter', 'LANCZOS')}, 'required_character_count': len(required_chars), 'original_mapping_count': len(original_code), 'newly_added_mapping_count': len(missing_mappings), 'required_existing_mappings_regenerated': len(rewritten_mappings), 'required_spacing_mappings_preserved': sorted(preserved_spacing, key=ord), 'readback_mapping_count': len(output_tree['code']), 'original_texture_page_count': len(original_sources), 'added_texture_page_count': len(pages), 'readback_texture_page_count': len(output_tree['source']), 'added_pages': page_records, 'native_palette_reused': {'resource_id': palette_resource_id, 'resource_ref': palette_resource_ref, 'entries': [list(color) for color in palette], 'purpose': "retain each Japanese native font variant's CI4 antialias and outline palette"}, 'native_palette_psb_readback_verified': True, 'new_texture_page_palette_and_indices_readback_verified': True, 'advance_policy': {'ideographic_fullwidth': 'one native em (8/16/24 px)', 'middle_dot': 'half em', 'em_dash': 'same advance as native horizontal bar U+2015', '8px_other_existing_glyph': 'scaled from matching 16px native advance'}, 'non_required_original_mapping_records_changed': 0, 'existing_texture_pages_pixel_changed': 0, 'required_glyphs_readback_nonempty': len(additions), 'all_required_nonspacing_glyphs_repointed_to_selected_font_pages': True, 'compiled_psb_sha256': sha256(built_psb), 'runtime_tested': False, 'pack_log': pack_log, 'readback_log': read_log}
    report_path = scratch / 'resource_build_report.json'
    write_json(report_path, output)
    print(json.dumps(output, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
