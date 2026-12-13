"""Measure ink bounds in every v1.1.1 atlas to identify safe compact cell pitches."""
from pathlib import Path
import sys
import json
import math
WORK = Path(__file__).resolve().parents[1]
REPAIR = Path(__file__).resolve().parent
ROOT = REPAIR / 'final_zip_readback_v1_1_1_notice_fix/atmosphere/contents/010024F024250000/romfs/font_switch_1920'
SIZES = (16, 24, 37, 38, 40, 42, 44, 46, 48, 49, 50, 52, 56)
FACES = ('GOTHIC1', 'GOTHIC2', 'GOTHIC3', 'MINCHO', 'MODERN')
sys.path[:0] = [str(WORK), str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
import yamiiro_cz_font as cz

def member(blob, name):
    directory = cz.pak(blob)
    start, amount = directory['entries'][directory['names'].index(name)]
    return blob[start:start + amount]

def main():
    cz.load_codec(WORK / 'cz2_codec.dll')
    info_blob = (ROOT / 'FONT__INFO.PAK').read_bytes()
    info_directory = cz.pak(info_blob)
    font_blobs = {face: (ROOT / f'FONT_{face}.PAK').read_bytes() for face in FACES}
    font_directories = {face: cz.pak(blob) for face, blob in font_blobs.items()}
    result = {'source': 'v1.1.1 final ZIP readback', 'runtime_tested': False, 'sizes': []}
    for size in SIZES:
        info_name = next((n for n in info_directory['names'] if n.endswith(str(size))))
        nominal, cell, count, *_ = cz.read_info(member(info_blob, info_name))
        assert nominal == size
        maximum = {'right': 0, 'bottom': 0, 'face': None, 'glyph_index': None}
        atlas_rows = []
        for face in FACES:
            blob = font_blobs[face]
            directory = font_directories[face]
            name = next((n for n in directory['names'] if n.endswith(str(size))))
            atlas = member(blob, name)
            _, image, _ = cz.read_cz(atlas)
            assert image.width == 100 * cell
            local = {'right': 0, 'bottom': 0, 'index': None}
            for index in range(count):
                x = index % 100 * cell
                y = index // 100 * cell
                bounds = image.crop((x, y, x + cell, y + cell)).getbbox()
                if bounds and (bounds[2] > local['right'] or bounds[3] > local['bottom']):
                    if bounds[2] > local['right']:
                        local['right'] = bounds[2]
                    if bounds[3] > local['bottom']:
                        local['bottom'] = bounds[3]
                    local['index'] = index
                if bounds and (bounds[2] > maximum['right'] or bounds[3] > maximum['bottom']):
                    if bounds[2] > maximum['right']:
                        maximum['right'] = bounds[2]
                        maximum['face'] = face
                        maximum['glyph_index'] = index
                    if bounds[3] > maximum['bottom']:
                        maximum['bottom'] = bounds[3]
            atlas_rows.append({'face': face, 'dimensions': list(image.size), 'rightmost_ink_edge': local['right'], 'bottommost_ink_edge': local['bottom']})
            print('SCANNED', size, face, image.size, flush=True)
        needed = max(maximum['right'], maximum['bottom'])
        candidate = needed + 2
        result['sizes'].append({'size': size, 'current_cell': cell, 'glyph_count': count, 'max_ink_edge': maximum, 'candidate_cell_with_two_pixel_guard': candidate, 'candidate_dimensions': [100 * candidate, math.ceil(count / 100) * candidate + 2], 'atlases': atlas_rows})
        print('SIZE SUMMARY', size, 'current', cell, 'minimum guarded', candidate, 'max edges', maximum['right'], maximum['bottom'], flush=True)
    target = REPAIR / 'glyph_occupancy_bounds_v1_1_1.json'
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('OCCUPANCY PROOF', target, flush=True)
if __name__ == '__main__':
    main()
