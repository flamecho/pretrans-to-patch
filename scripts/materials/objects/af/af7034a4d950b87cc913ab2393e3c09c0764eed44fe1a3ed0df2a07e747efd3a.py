from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_423d444778'))
from PIL import Image
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
SOURCE = WORK / 'plain' / 'font_psb'
SCRATCH = WORK / 'scratch_dual_palette_probe_20261203'
INPUT = SCRATCH / 'input'
READBACK = SCRATCH / 'readback'
PSBUILD = Path(_ptp_config.value('input_0dd734bede'))
PSBDECOMPILE = Path(_ptp_config.value('input_c307213f94'))
FONT_NAME = 'textfont0_16_0'
TARGET = '你'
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

def main() -> None:
    if SCRATCH.exists():
        raise FileExistsError(SCRATCH)
    INPUT.mkdir(parents=True)
    READBACK.mkdir()
    for filename in (f'{FONT_NAME}.json', f'{FONT_NAME}.resx.json'):
        shutil.copy2(SOURCE / filename, INPUT / filename)
    shutil.copytree(SOURCE / FONT_NAME, INPUT / FONT_NAME)
    tree = read_json(INPUT / f'{FONT_NAME}.json')
    resx = read_json(INPUT / f'{FONT_NAME}.resx.json')
    profile = next((entry for entry in selected_preview.matrix.PROFILES if entry['source'] == 0 and entry['face'] == 'hei_400'))
    sample, _ = selected_preview.matrix.read_font(SOURCE, FONT_NAME)
    native_page_path = SOURCE / resx['Resources'][sample['source'][0]['pixel'].rsplit('#', 1)[1]]
    palette_image = Image.open(native_page_path)
    selected_preview.matrix.calibrate_profiles()
    mask_rgba, metrics = selected_preview.matrix.bake(TARGET, 16, 16, profile, 0)
    palette = []
    alphas = [0, 36, 73, 109, 146, 182, 219, 255]
    for color in ((0, 0, 0), (255, 255, 255)):
        for alpha in alphas:
            palette.extend((*color, alpha))
    palette.extend([0] * (256 * 4 - len(palette)))
    tile_rgba = mask_rgba
    palette_colors = [tuple(palette[index * 4:index * 4 + 4]) for index in range(16)]
    indices = []
    for red, green, blue, alpha in tile_rgba.get_flattened_data():
        if alpha == 0:
            indices.append(0)
            continue
        source_pixel = (red, green, blue, alpha)
        index = min(range(1, 16), key=lambda i: 2 * sum(((source_pixel[channel] - palette_colors[i][channel]) ** 2 for channel in range(3))) + (source_pixel[3] - palette_colors[i][3]) ** 2)
        indices.append(index)
    page = Image.new('P', (512, 512), 0)
    page.putpalette([component for rgba in palette_colors for component in rgba[:3]] + [0] * (768 - 16 * 3))
    page.info['transparency'] = bytes((rgba[3] for rgba in palette_colors))
    glyph_x, glyph_y = (8, 8)
    glyph_page = Image.new('P', tile_rgba.size, 0)
    glyph_page.putpalette(page.getpalette())
    glyph_page.putdata(indices)
    glyph_page.info['transparency'] = page.info['transparency']
    page.paste(glyph_page, (glyph_x, glyph_y))
    relative = f'{FONT_NAME}/dual_palette_probe.png'
    page.save(INPUT / relative, format='PNG', bits=4, transparency=page.info['transparency'])
    palette_resource = str(max(map(int, resx['Resources'])) + 1)
    pixel_resource = str(int(palette_resource) + 1)
    tree['code'][TARGET] = {**metrics, 'id': len(tree['source']), 'x': glyph_x, 'y': glyph_y}
    tree['source'].append({'height': 512, 'pal': f'#resource#{palette_resource}', 'palType': 'RGBA8', 'pixel': f'#resource#{pixel_resource}', 'type': 'CI4', 'width': 512})
    resx['Resources'][pixel_resource] = relative
    write_json(INPUT / f'{FONT_NAME}.json', tree)
    write_json(INPUT / f'{FONT_NAME}.resx.json', resx)
    built = INPUT / f'{FONT_NAME}.psb'
    pack_log = run([PSBUILD, '-v', 2, '-p', 'psp', '-ns', '-o', built, INPUT / f'{FONT_NAME}.json'], INPUT)
    read_log = run([PSBDECOMPILE, '-o', READBACK, built], READBACK)
    out_tree = read_json(READBACK / f'{FONT_NAME}.json')
    out_resx = read_json(READBACK / f'{FONT_NAME}.resx.json')
    images = []
    for source in out_tree['source']:
        rid = source['pixel'].rsplit('#', 1)[1]
        image = Image.open(READBACK / out_resx['Resources'][rid]).convert('RGBA')
        images.append({'pal': source['pal'], 'pixel': source['pixel'], 'size': list(image.size), 'colors': image.getcolors(image.width * image.height)[:16]})
    output = {'readback_sources': [{'pal': source['pal'], 'pixel': source['pixel'], 'type': source['type']} for source in out_tree['source']], 'palette_resource': palette_resource, 'pixel_resource': pixel_resource, 'new_page_rgba_sample': images[-1], 'pack_log': pack_log, 'readback_log': read_log}
    write_json(SCRATCH / 'dual_palette_probe.json', output)
    print(json.dumps(output, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
