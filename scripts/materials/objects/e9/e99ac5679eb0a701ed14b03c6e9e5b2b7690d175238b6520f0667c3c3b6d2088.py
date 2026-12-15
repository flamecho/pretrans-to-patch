"""Create the two PNG atlas faces from the original title's native glyph lookup."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
import struct
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from build_sorayume_scripts import operands
from audit_sorayume import sora, archive

class Mapping:

    def __init__(self, native):
        self.ranges = [struct.unpack_from('<HHH', native, 851708 + i * 6) for i in range(24)]
        assert self.ranges[0] == (33088, 33150, 256)
        pairs = []
        for pos in range(851852, len(native) - 1, 2):
            value = struct.unpack_from('<H', native, pos)[0]
            if not value:
                break
            pairs.append(value)
        self.later = {code: 3776 + i for i, code in enumerate(pairs)}
        assert pairs[0] == 39071 and len(pairs) == 3390
        self.kanji = struct.unpack_from('<H', native, 851832)[0]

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

def verify_native(work):
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_LR, UC_ARM64_REG_SP
    native = (work / 'main.flat').read_bytes()
    mapping = Mapping(native)
    machine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    machine.mem_map(0, 2097152)
    machine.mem_write(0, native)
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
            machine.reg_write(UC_ARM64_REG_X0, code)
            machine.reg_write(UC_ARM64_REG_SP, 2031616)
            machine.reg_write(UC_ARM64_REG_LR, 1966080)
            machine.emu_start(527296, 1966080, count=100000)
            assert machine.reg_read(UC_ARM64_REG_X0) == (expected or 0), (hex(code), machine.reg_read(UC_ARM64_REG_X0), expected)
            count += 1
    return count

def sets(work):
    required = set((work / 'script_targets/required_characters.txt').read_text('utf-8'))
    retained = set()
    r = work / 'resources'
    entries, data = archive.load(r / 'SCRDATA.BIN', r / 'SCRDATA.ARC')
    for entry in entries:
        blob = archive.unpack_entry(data, entry)
        rows, error = sora.D.disasm(blob)
        assert not error
        for off, op, n, ident, _ in rows:
            for t, value in operands(blob, off, n):
                if t == 3:
                    retained.update(value.decode('cp932'))
    for path in (r / 'omake').glob('*.dat'):
        retained.update(path.read_bytes().decode('cp932'))
    native = (work / 'main.flat').read_bytes()
    for raw in re.findall(b'[^\\0]{3,4096}(?=\\0)', native[589824:761356]):
        try:
            retained.update(raw.decode('utf-8'))
        except UnicodeError:
            continue
    return ({c for c in required if ord(c) >= 32}, {c for c in retained if ord(c) >= 32})

def mapping_for(work, required, retained):
    native = (work / 'main.flat').read_bytes()
    glyphs = Mapping(native)
    reserved = set()
    assigned = {}
    rendered = {}
    extra = []
    for c in sorted(required | retained):
        try:
            code = c.encode('cp932')
        except UnicodeError:
            code = b''
        idx = glyphs.glyph(int.from_bytes(code, 'big')) if code else None
        if idx is None:
            if c in required:
                extra.append(c)
        else:
            reserved.add(idx)
            assigned[c] = code
            if c in required:
                rendered.setdefault(idx, c)
    valid = {}
    for lead in range(129, 240):
        for trail in range(64, 253):
            code = bytes((lead, trail))
            idx = glyphs.glyph(lead << 8 | trail)
            if idx is None or idx in reserved:
                continue
            try:
                old = code.decode('cp932')
            except UnicodeError:
                continue
            if len(old) != 1:
                continue
            valid.setdefault(idx, (code, old))
    assert len(extra) <= len(valid), (len(extra), len(valid))
    additions = []
    for char, (idx, (code, old)) in zip(extra, sorted(valid.items(), reverse=True)):
        assigned[char] = code
        rendered[idx] = char
        additions.append({'char': char, 'code': code.hex(), 'index': idx, 'previous': old})
    assert set(required) <= set(assigned)
    return (assigned, rendered, additions, len(reserved))

def glyph_box(index, cell):
    x = ((index & 15) + (index >> 10) * 16) * cell
    y = (index >> 4 & 63) * cell
    return (x, y, x + cell, y + cell)

def draw(font, char, cell):
    tile = Image.new('L', (cell, cell))
    paint = ImageDraw.Draw(tile)
    box = font.getbbox(char)
    ascent, descent = font.getmetrics()
    baseline = (cell - ascent - descent) // 2 + ascent
    x = (cell - (box[2] - box[0])) // 2 - box[0]
    y = baseline - box[3]
    paint.text((x, y), char, font=font, fill=255)
    assert tile.getextrema()[1] or char.isspace(), repr(char)
    return tile

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--font', type=Path, default=Path(__file__).resolve().parents[1] / 'resources/fonts/LXGWWenKai-Regular.ttf')
    a = p.parse_args()
    work = a.work
    checks = verify_native(work)
    required, retained = sets(work)
    with TTFont(a.font) as font:
        cmap = font.getBestCmap()
    assert all((ord(c) in cmap for c in required)), required - set(map(chr, cmap))
    assigned, rendered, additions, reserved = mapping_for(work, required, retained)
    destination = work / 'fonts_ready'
    destination.mkdir(exist_ok=True)
    stats = {}
    for name, cell, size in (('FONTMARU', 60, 55), ('FONTMIN', 48, 44)):
        original = Image.open(work / (name + '.bin')).convert('RGBA')
        w, h = original.size
        assert (w, h) == (cell * 112, cell * 64)
        rgba = original.copy()
        font = ImageFont.truetype(str(a.font), size)
        for idx, c in sorted(rendered.items()):
            alpha = draw(font, c, cell)
            tile = Image.new('RGBA', alpha.size, 'white')
            tile.putalpha(alpha)
            rgba.paste(tile, glyph_box(idx, cell))
        output = io.BytesIO()
        rgba.save(output, format='PNG', compress_level=6)
        payload = output.getvalue()
        actual = Image.open(io.BytesIO(payload))
        assert actual.tobytes() == rgba.tobytes()
        for item in additions:
            idx = item['index']
            c = item['char']
            tile = actual.crop(glyph_box(idx, cell)).getchannel('A')
            assert tile.tobytes() == draw(font, c, cell).tobytes()
        (destination / name).write_bytes(payload)
        stats[name] = {'sha256': hashlib.sha256(payload).hexdigest(), 'pixels': list(rgba.size), 'wenkai_cells': len(rendered)}
    summary = {'required': len(required), 'extension': additions, 'reserved': reserved, 'native_checks': checks, 'character_encoding': {c: b.hex() for c, b in assigned.items()}, 'font_assets': stats, 'runtime_tested': False}
    (destination / 'proof.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Sorayume native PNG fonts verified', {'required': len(required), 'extended': len(additions), 'native_checks': checks, 'cells': len(rendered)}, flush=True)
if __name__ == '__main__':
    main()
