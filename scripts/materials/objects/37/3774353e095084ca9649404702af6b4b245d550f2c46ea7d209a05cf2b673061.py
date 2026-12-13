"""Fill final-corpus additions in existing approved atlases without rebaking other glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
import json
import math
import struct
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from PIL import Image
from fontTools.ttLib import TTFont
import yamiiro_cz_font as cz
from build_full_fonts import raw_mask, font_for, SCALE, FACES
from progress import log
if __name__ == '__main__':
    cz.load_codec(WORK / 'cz2_codec.dll')
    required = set((WORK / 'final_required_chars.txt').read_text('utf-8'))
    cmaps = {}
    for face, spec in FACES.items():
        with TTFont(spec['font']) as font:
            cmaps[face] = font.getBestCmap()
    shared = set.intersection(*(set((chr(c) for c in m)) for m in cmaps.values()))
    for size in (16, 24, 37, 38, 40, 42, 44, 46, 48, 49, 50, 52, 56):
        folder = WORK / f'fonts_ready/size{size}'
        proof = json.loads((folder / 'proof.json').read_text('utf-8'))
        needed = sorted(required - set(proof['geometry']) & shared - {' ', '\u3000'})
        if not needed:
            continue
        info = (folder / f'info{size}').read_bytes()
        nominal, cell, count, shape, draw, lookup, metrics = cz.read_info(info)
        old = cz.read_info(cz.member(WORK / 'resources/font_switch_1920/FONT__INFO.PAK', f'info{size}'))
        rasters = {}
        for face in FACES:
            rasters[face] = cz.read_cz((folder / f'{face}.cz2').read_bytes())
        for char in needed:
            index = lookup[ord(char)]
            assert index, (size, char)
            masks = {f: raw_mask(char, size, f) for f in FACES}
            bounds = [(f, (b[0] - ox) / SCALE, (b[1] - oy) / SCALE, (b[2] - ox) / SCALE, (b[3] - oy) / SCALE) for f, (m, ox, oy) in masks.items() if (b := m.getbbox())]
            assert len(bounds) == 5
            left = min(0, math.floor(min((b[1] for b in bounds))))
            dy = -math.ceil(size * 0.25)
            assert min((b[2] for b in bounds)) >= dy and max((b[4] for b in bounds)) <= dy + cell - 1
            advance = max(math.ceil(max((font_for(f, size).getlength(char) / SCALE * FACES[f]['x_scale'] for f in FACES))), math.ceil(max((b[3] for b in bounds)) - left))
            oi = old[5][ord(char)]
            if oi:
                advance = max(advance, old[4][oi * 3 + 1] or size)
            assert 0 < advance < min(128, cell - 1)
            draw[index * 3:index * 3 + 3] = bytes((0, advance, dy % 256))
            metrics[ord(char) * 2 + 1] = advance
            proof['geometry'][char] = {'advance': advance, 'dy': dy, 'x_frame': left, 'final_corpus_addition': True}
            for face, (mask, ox, oy) in masks.items():
                prefix, atlas, _ = rasters[face]
                alpha = list(prefix[-1021::4])
                quantizer = [min(range(256), key=lambda i: abs(alpha[i] - v)) for v in range(256)]
                tile = mask.crop((ox + left * SCALE, oy + dy * SCALE, ox + (left + advance) * SCALE, oy + (dy + cell - 1) * SCALE))
                tile = tile.resize((advance, cell - 1), Image.Resampling.LANCZOS).point(quantizer)
                x, y = (index % 100 * cell, index // 100 * cell)
                atlas.paste(0, (x, y, x + cell, y + cell))
                atlas.paste(tile, (x + 1, y + 1))
        for face, (prefix, atlas, chunks) in rasters.items():
            payload = cz.write_cz(prefix, atlas, chunks)
            assert cz.read_cz(payload)[1].tobytes() == atlas.tobytes()
            (folder / f'{face}.cz2').write_bytes(payload)
        (folder / f'info{size}').write_bytes(info[:shape] + bytes(draw) + struct.pack('<65536H', *lookup) + bytes(metrics))
        proof['final_corpus_additions'] = needed
        (folder / 'proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
        print('FINAL CORPUS GLYPHS', size, ''.join(needed), flush=True)
    log('最终全量字符集合已复核，补齐注音所需拉丁字母和后补系统符号；保留已确认中文样张及其他字形。')
