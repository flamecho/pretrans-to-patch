from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import copy
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_f1bd65a60a'))
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
PLAIN_FONT = WORK / 'plain' / 'font_psb'
SCRATCH = WORK / 'scratch_font_glyph_extension_20261203'
INPUT = SCRATCH / 'input'
BUILT = SCRATCH / 'built'
READBACK = SCRATCH / 'readback'
PSBUILD = Path(_ptp_config.value('input_4bb9334e5b'))
PSBDECOMPILE = Path(_ptp_config.value('input_0656696cac'))
FONT_NAME = 'textfont0_16_0'
TARGET = '你'
ATLAS_SIZE = (512, 512)
sys.path.insert(0, str(AUDIT))
import build_user_selected_font_preview as selected_preview

def run(args: list[object], cwd: Path) -> str:
    result = subprocess.run([str(arg) for arg in args], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    output = result.stdout + result.stderr
    if result.returncode:
        raise RuntimeError(f'Command failed ({result.returncode}): {args}\n{output[-5000:]}')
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

def build_indexed_alpha_page(alpha, palette_image, x: int, y: int):
    from PIL import Image
    page = Image.new('P', ATLAS_SIZE, 0)
    palette = palette_image.getpalette()
    if palette is None:
        raise ValueError('Original font texture has no indexed palette')
    page.putpalette(palette)
    transparency = palette_image.info.get('transparency')
    if not isinstance(transparency, bytes) or len(transparency) < 16:
        raise ValueError('Original font texture does not expose its CI4 alpha palette')
    palette_rgba = [(palette[index * 3], palette[index * 3 + 1], palette[index * 3 + 2], transparency[index]) for index in range(16)]
    opaque_white_entries = [(index, rgba[3]) for index, rgba in enumerate(palette_rgba) if min(rgba[:3]) >= 250]
    if not opaque_white_entries:
        raise ValueError('Original palette has no white alpha ramp for the glyph mask')
    indices = []
    for value in alpha.get_flattened_data():
        if value == 0:
            indices.append(0)
        else:
            index = min(opaque_white_entries, key=lambda entry: abs(entry[1] - value))[0]
            indices.append(index)
    glyph_image = Image.new('P', alpha.size, 0)
    glyph_image.putpalette(palette)
    glyph_image.putdata(indices)
    glyph_image.info['transparency'] = transparency
    page.paste(glyph_image, (x, y))
    page.info['transparency'] = transparency
    return page

def main() -> None:
    from PIL import Image
    if SCRATCH.exists():
        raise FileExistsError(f'Keep existing scratch evidence and choose a new path: {SCRATCH}')
    if TARGET in read_json(PLAIN_FONT / f'{FONT_NAME}.json')['code']:
        raise ValueError(f'Probe glyph is already indexed: {TARGET}')
    INPUT.mkdir(parents=True)
    BUILT.mkdir()
    READBACK.mkdir()
    for filename in (f'{FONT_NAME}.json', f'{FONT_NAME}.resx.json', f'{FONT_NAME}.psb'):
        shutil.copy2(PLAIN_FONT / filename, INPUT / filename)
    shutil.copytree(PLAIN_FONT / FONT_NAME, INPUT / FONT_NAME)
    tree = read_json(INPUT / f'{FONT_NAME}.json')
    resx = read_json(INPUT / f'{FONT_NAME}.resx.json')
    original_code = copy.deepcopy(tree['code'])
    original_sources = copy.deepcopy(tree['source'])
    original_resource_map = copy.deepcopy(resx['Resources'])
    profile = next((item for item in selected_preview.matrix.PROFILES if item['source'] == 0 and item['face'] == 'hei_400'))
    selected_preview.matrix.PROFILES = [profile]
    selected_preview.matrix.calibrate_profiles()
    original_font, original_pages = selected_preview.matrix.read_font(PLAIN_FONT, FONT_NAME)
    palette_page_ref = original_font['source'][0]['pixel'].rsplit('#', 1)[1]
    palette_page_path = PLAIN_FONT / original_resource_map[palette_page_ref]
    palette_image = Image.open(palette_page_path)
    east_asian_widths = [float(glyph['width']) for char, glyph in original_code.items() if ord(char) > 127 and glyph.get('width') is not None and (12 <= float(glyph['width']) <= 20)]
    advance = round(sum(east_asian_widths) / len(east_asian_widths))
    bitmap, metrics = selected_preview.matrix.bake(TARGET, 16, advance, profile, variant=0)
    mask = bitmap.getchannel('A')
    texture_x, texture_y = (8, 8)
    new_page = build_indexed_alpha_page(mask, palette_image, texture_x, texture_y)
    added_resource_id = str(max(map(int, resx['Resources'])) + 1)
    extension_path = f'{FONT_NAME}/extension.png'
    new_page_path = INPUT / extension_path
    new_page.save(new_page_path, format='PNG', bits=4, transparency=palette_image.info['transparency'])
    tree['code'][TARGET] = {**metrics, 'id': len(tree['source']), 'x': texture_x, 'y': texture_y}
    tree['source'].append({'height': ATLAS_SIZE[1], 'pal': original_sources[0]['pal'], 'palType': original_sources[0]['palType'], 'pixel': f'#resource#{added_resource_id}', 'type': original_sources[0]['type'], 'width': ATLAS_SIZE[0]})
    resx['Resources'][added_resource_id] = extension_path
    write_json(INPUT / f'{FONT_NAME}.json', tree)
    write_json(INPUT / f'{FONT_NAME}.resx.json', resx)
    built_psb = BUILT / f'{FONT_NAME}.psb'
    pack_log = run([PSBUILD, '-v', '2', '-p', 'psp', '-ns', '-o', built_psb, INPUT / f'{FONT_NAME}.json'], INPUT)
    read_log = run([PSBDECOMPILE, '-o', READBACK, built_psb], READBACK)
    output_tree = read_json(READBACK / f'{FONT_NAME}.json')
    output_resx = read_json(READBACK / f'{FONT_NAME}.resx.json')
    output_code = output_tree['code']
    if TARGET not in output_code:
        raise ValueError('Independent readback lost the appended glyph lookup')
    if output_code[TARGET]['id'] != len(original_sources):
        raise ValueError(f"Unexpected texture page id: {output_code[TARGET]['id']}")
    if round(float(output_code[TARGET]['width'])) != advance:
        raise ValueError('Appended glyph advance does not match the retained native advance')
    if any((output_code.get(char) != glyph for char, glyph in original_code.items())):
        raise ValueError('An existing native glyph lookup changed')
    if len(output_tree['source']) != len(original_sources) + 1:
        raise ValueError('The new texture page was not retained')
    output_font, output_pages = selected_preview.matrix.read_font(READBACK, FONT_NAME)
    for page_id in range(len(original_sources)):
        if output_pages[page_id].size != original_pages[page_id].size:
            raise ValueError(f'Existing texture page dimensions changed: {page_id}')
        if output_pages[page_id].tobytes() != original_pages[page_id].tobytes():
            raise ValueError(f'Existing texture pixels changed: {page_id}')
    glyph, glyph_bitmap = selected_preview.matrix.extract_glyph(output_font, output_pages, TARGET)
    if glyph_bitmap.getchannel('A').getbbox() is None:
        raise ValueError('Appended glyph bitmap is blank after independent readback')
    if glyph_bitmap.size != (int(glyph['w']), int(glyph['h'])):
        raise ValueError('Appended glyph lookup rectangle does not match its bitmap')
    report = {'status': 'PASS', 'test_only': True, 'source_iso_modified': False, 'source_translation_database_modified': False, 'font_resource': FONT_NAME, 'selected_mapping': 'font 0 = 霞鹜975黑 400W', 'probe_character': TARGET, 'added_mapping_count': 1, 'original_mapping_count': len(original_code), 'readback_mapping_count': len(output_code), 'original_texture_page_count': len(original_sources), 'readback_texture_page_count': len(output_tree['source']), 'new_page_id': output_code[TARGET]['id'], 'new_page_path': str(READBACK / output_resx['Resources'][output_tree['source'][-1]['pixel'].rsplit('#', 1)[1]]), 'new_glyph_advance': output_code[TARGET]['width'], 'new_glyph_bitmap_size': list(glyph_bitmap.size), 'new_glyph_nonempty': True, 'existing_mapping_records_changed': 0, 'existing_texture_pages_pixel_changed': 0, 'compiled_psb_sha256': sha256(built_psb), 'runtime_tested': False, 'pack_log': pack_log, 'readback_log': read_log}
    report_path = AUDIT / 'font_single_glyph_extension_roundtrip_20261203.json'
    write_json(report_path, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
