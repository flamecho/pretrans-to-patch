"""Export ten small palette-decoded records from the already verified final CPK.

This is Sullyland-specific archival evidence, not a generic FFU renderer.
It never modifies a game resource or the accepted patch.
"""
from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import base64
import hashlib
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw
WORK = Path(_ptp_config.value('input_89d7601e16'))
SKILL = Path(_ptp_config.value('input_77347f8f30'))
ARCHIVE = SKILL / 'project-cases/sullyland-ns-20261205'
sys.path.insert(0, str(SKILL / 'scripts' / '_lib'))
from cri_cpk_reader import CPK
import uf_font

def main() -> None:
    source = WORK / 'layout_v107/build/verification_SYSTEM.cpk'
    if hashlib.sha256(source.read_bytes()).hexdigest() != '9af0ca08ccfdefc5740cbec57ccebe94bec3293faad3c161dd668464c63221a0':
        raise AssertionError('Final-package SYSTEM.cpk hash mismatch')
    sheet = Image.new('RGB', (1680, 620), '#eeeeee')
    draw = ImageDraw.Draw(sheet)
    draw.text((12, 8), 'Accepted v1.0.7: decoded native FFU palette pixels, 3x nearest-neighbor', fill='black')
    characters = '私大人日月学校生花本'
    records = []
    cpk = CPK(str(source))
    try:
        entries = {row['name']: row for row in cpk.entries}
        for row, filename in enumerate(('advfont.ffu', 'advfont2.ffu', 'sysfont.ffu')):
            raw_font = cpk.raw(entries['WINDOW/FONT/' + filename])
            font = uf_font.read_font(raw_font)
            palette = [tuple(font.prefix[8 + i * 4:12 + i * 4]) for i in range(16)]
            rgba_palette = [(r, g, b, a) for b, g, r, a in palette]
            top = 48 + row * 190
            draw.text((12, top), filename, fill='black')
            for column, character in enumerate(characters):
                glyph_index = font.mapping[uf_font.utf8key(character)]
                width, height, packed = font.glyphs[glyph_index]
                stride = (width + 7) // 8 * 4
                decoded = bytearray()
                for y in range(height):
                    for x in range(width):
                        value = packed[y * stride + x // 2]
                        index = value >> 4 if x % 2 == 0 else value & 15
                        decoded.extend(rgba_palette[index])
                tile = Image.frombytes('RGBA', (width, height), bytes(decoded))
                cell = Image.new('RGBA', (48, 48), (115, 115, 115, 255))
                cell.alpha_composite(tile, ((48 - width) // 2, (48 - height) // 2))
                sheet.paste(cell.convert('RGB').resize((144, 144), Image.Resampling.NEAREST), (16 + column * 164, top + 24))
                records.append({'font': filename, 'font_sha256': hashlib.sha256(raw_font).hexdigest(), 'character': character, 'codepoint': f'U+{ord(character):04X}', 'glyph_index': glyph_index, 'width': width, 'height': height, 'native_4bpp_sha256': hashlib.sha256(packed).hexdigest(), 'native_4bpp_base64': base64.b64encode(packed).decode('ascii'), 'decoded_rgba_sha256': hashlib.sha256(decoded).hexdigest(), 'palette_bgra_hex': font.prefix[8:72].hex()})
    finally:
        cpk.f.close()
    destination = ARCHIVE / 'evidence' / 'final-native-samples'
    destination.mkdir(parents=True, exist_ok=True)
    sheet.save(destination / 'final_native_ffu_samples.png')
    (destination / 'final_native_ffu_samples.json').write_text(json.dumps({'source_system_cpk_sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'sample_count': len(records), 'different_characters_per_font': len(characters), 'note': 'Logical native glyph records with dimensions/palette, not complete FFU resources. This sheet uses stored palette colors and does not simulate a runtime inversion.', 'samples': records}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Exported {len(records)} native sample records to {destination}')
if __name__ == '__main__':
    main()
