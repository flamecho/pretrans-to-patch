"""Read-only original/baseline font inspection for the Yamiiro preview."""
import _ptp_source_config_2d6f900037 as _ptp_config
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools'), _ptp_config.value('input_bbe8a20606')]
from collections import Counter
import hashlib
import json
import struct
import argparse
from PIL import Image, ImageDraw, ImageFont
import yamiiro_cz_font as cz

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--size', type=int, default=48)
    args = parser.parse_args()
    out = WORK / 'font_inspection'
    out.mkdir(exist_ok=True)
    cz.load_codec(WORK / 'cz2_codec.dll')
    roots = {'original': WORK / 'resources/font_switch_1920', 'baseline': WORK / 'baseline/atmosphere/contents/010024F024250000/romfs/font_switch_1920'}
    report = {}
    labels = ImageFont.truetype(_ptp_config.value('input_faee5f3b7e'), 21)
    sample = '世界生命心音未来少年'
    sheet = Image.new('RGB', (1800, 2000), '#202731')
    canvas = ImageDraw.Draw(sheet)
    canvas.text((24, 15), '原版实际 CZ2 字库解码 / 十字样本：' + sample, font=labels, fill='white')
    yrow = 70
    for edition, root in roots.items():
        infos = cz.pak((root / 'FONT__INFO.PAK').read_bytes())
        report[edition] = {'sizes': infos['names'], 'faces': {}}
        print(edition, 'INFO', infos['names'], flush=True)
        for face in ('GOTHIC1', 'GOTHIC2', 'GOTHIC3', 'MINCHO', 'MODERN'):
            path = root / f'FONT_{face}.PAK'
            raw = path.read_bytes()
            directory = cz.pak(raw)
            idx = infos['names'].index(f'info{args.size}')
            info_name = infos['names'][idx]
            nominal, cell, count, shape, draw, indexes, metrics = cz.read_info(cz.member(root / 'FONT__INFO.PAK', info_name))
            pos, length = directory['entries'][idx]
            payload = raw[pos:pos + length]
            prefix, image, blocks = cz.read_cz(payload)
            if edition == 'original' and face == 'GOTHIC1':
                offset = len(prefix)
                nblocks = struct.unpack_from('<I', payload, offset)[0]
                packed, expected = struct.unpack_from('<II', payload, offset + 4)
                block = payload[offset + 4 + nblocks * 8:][:packed]
                expected_bytes = cz.read_lzw(block, expected)
                assert image.tobytes()[:expected] == expected_bytes
            palette = [tuple(prefix[-1024 + i * 4:-1024 + (i + 1) * 4]) for i in range(255)]
            palette.append(tuple(prefix[-4:]))
            image.save(out / f'{edition}_{face}_indices.png')
            palette_alpha = [p[3] for p in palette]
            alpha = image.point(palette_alpha)
            samples = {}
            canvas.text((24, yrow), f'{edition} {face}: {nominal}px / 格{cell}', font=labels, fill='#dddddd')
            pen_x = 455
            for char in sample:
                index = indexes[ord(char)]
                assert index > 0, (edition, face, char)
                gx, gy = (index % 100 * cell, index // 100 * cell)
                tile = alpha.crop((gx, gy, gx + cell, gy + cell))
                tile.save(out / f'{edition}_{face}_{ord(char):04x}.png')
                samples[char] = {'index': index, 'draw': list(draw[index * 3:index * 3 + 3]), 'metric': list(metrics[ord(char) * 2:ord(char) * 2 + 2]), 'ink_bbox': tile.getbbox()}
                colored = Image.new('RGB', tile.size, 'white')
                sheet.paste(colored.resize((cell * 2, cell * 2)), (pen_x, yrow - 3), tile.resize((cell * 2, cell * 2), Image.Resampling.NEAREST))
                pen_x += cell * 2 + 8
            report[edition]['faces'][face] = {'info': info_name, 'nominal': nominal, 'cell': cell, 'glyphs': count, 'atlas': image.size, 'name': directory['names'][idx], 'palette_unique': [list(p) for p in sorted(set(palette))], 'samples': samples, 'draw_common': Counter((tuple(draw[p:p + 3]) for p in range(0, len(draw), 3))).most_common(20), 'cz_sha256': hashlib.sha256(payload).hexdigest(), 'alpha_sha256': hashlib.sha256(alpha.tobytes()).hexdigest()}
            print(edition, face, nominal, cell, count, image.size, 'draw', samples, flush=True)
            yrow += 185
    sheet.crop((0, 0, sheet.width, yrow + 20)).save(out / 'original_baseline_glyph_inspection.png')
    (out / 'font_structure.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
if __name__ == '__main__':
    main()
