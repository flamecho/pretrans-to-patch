"""Title-bound, read-only native glyph mapping and original-atlas contact sheet."""
import _ptp_source_config_06afedc74d as _ptp_config
import hashlib
import json
from pathlib import Path
import struct
from PIL import Image, ImageDraw, ImageFont
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_LR, UC_ARM64_REG_SP
WORK = Path(__file__).resolve().parent
SAMPLE = '天地日月山川花草春秋'

class NativeGlyphMap:

    def __init__(self, image):
        self.ranges = [struct.unpack_from('<HHH', image, 851708 + i * 6) for i in range(24)]
        assert self.ranges[0] == (33088, 33150, 256)
        pairs = []
        for pos in range(851852, len(image) - 1, 2):
            value = struct.unpack_from('<H', image, pos)[0]
            if not value:
                break
            pairs.append(value)
        assert pairs[0] == 39071 and len(pairs) == 3390
        self.later = {code: 3776 + i for i, code in enumerate(pairs)}
        self.kanji = struct.unpack_from('<H', image, 851832)[0]

    def glyph(self, code):
        if code < 128:
            return max(0, code - 32)
        if code < 256:
            return code - 64 if code <= 223 else None
        if code >= 39028:
            return self.later.get(code)
        if code >= 35072:
            value = code - (1 if code & 255 >= 128 else 0)
            return (value - 35072 >> 8) * 188 + (value & 255) + self.kanji - 64 & 65535
        for first, last, index in self.ranges:
            if first <= code <= last:
                return code - first + index
        return None

def glyph_box(index, cell):
    x = ((index & 15) + (index >> 10) * 16) * cell
    y = (index >> 4 & 63) * cell
    return (x, y, x + cell, y + cell)

def verify_mapping(native, mapping):
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.mem_map(0, 2097152)
    cpu.mem_write(0, native)
    count = 0
    for lead in range(129, 240):
        for trail in range(64, 253):
            code = lead << 8 | trail
            try:
                char = code.to_bytes(2, 'big').decode('cp932')
            except UnicodeError:
                continue
            if len(char) != 1:
                continue
            expected = mapping.glyph(code)
            cpu.reg_write(UC_ARM64_REG_X0, code)
            cpu.reg_write(UC_ARM64_REG_SP, 2031616)
            cpu.reg_write(UC_ARM64_REG_LR, 1966080)
            cpu.emu_start(527296, 1966080, count=100000)
            assert cpu.reg_read(UC_ARM64_REG_X0) == (expected or 0)
            count += 1
    return count

def main():
    native = (WORK / 'main.flat').read_bytes()
    mapping = NativeGlyphMap(native)
    verified = verify_mapping(native, mapping)
    canvas = Image.new('RGB', (1500, 550), '#edf0f3')
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(_ptp_config.value('input_40ddfd4f7d'), 25)
    evidence = {'title': 'Sorayume Switch JP base', 'sample': SAMPLE, 'characters': len(SAMPLE), 'native_function': '0x80bc0', 'cpu_lookup_checks': verified, 'runtime_tested': False, 'faces': []}
    for i, (name, cell) in enumerate([('FONTMARU', 60), ('FONTMIN', 48)]):
        image = Image.open(WORK / f'{name}.bin').convert('RGBA')
        assert image.size == (cell * 112, cell * 64)
        y = 30 + i * 250
        draw.text((25, y), f'原版 {name} | PNG {image.width} x {image.height} | 字格 {cell}px', font=label, fill='#152536')
        tiles, glyphs = ([], [])
        for char in SAMPLE:
            index = mapping.glyph(int.from_bytes(char.encode('cp932'), 'big'))
            tile = image.crop(glyph_box(index, cell))
            assert tile.getchannel('A').getbbox()
            tiles.append(tile)
            glyphs.append({'character': char, 'index': index, 'alpha_bbox': tile.getchannel('A').getbbox(), 'pixels_sha256': hashlib.sha256(tile.tobytes()).hexdigest()})
        row = Image.new('RGBA', (len(tiles) * cell, cell))
        for n, tile in enumerate(tiles):
            row.paste(tile, (n * cell, 0))
        enlarged = row.resize((row.width * 2, cell * 2), Image.Resampling.NEAREST)
        canvas.paste(enlarged, (25, y + 65), enlarged.getchannel('A'))
        evidence['faces'].append({'name': name, 'cell': cell, 'dimensions': image.size, 'glyphs': glyphs})
    out = WORK / 'previews'
    out.mkdir(exist_ok=True)
    canvas.save(out / 'original_native_fonts.png')
    (out / 'original_native_font_evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'checks': verified, 'faces': [{'name': r['name'], 'cell': r['cell']} for r in evidence['faces']], 'preview': str(out / 'original_native_fonts.png')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
