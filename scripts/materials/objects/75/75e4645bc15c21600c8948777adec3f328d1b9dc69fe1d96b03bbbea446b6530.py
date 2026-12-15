"""Rebuild the original 60-pixel, paletted TAKUYO message font for SCR 3.00."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import re
import struct
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from shini_font_layout import baseline_glyph
WIDTH, HEIGHT, CELL = (6720, 3840, 60)
PIXELS = 18 + 256 * 4

class Map:

    def __init__(self, native):
        self.ranges = [struct.unpack_from('<HHH', native, 501400 + 6 * i) for i in range(23)]
        assert self.ranges[0] == (33088, 33150, 256) and self.ranges[19] == (34975, 35068, 811)
        codes = struct.unpack_from('<3391H', native, 488206)
        assert codes[-1] == 0 and len(set(codes)) == len(codes) and (codes[0] == 39071)
        self.later = {code: 3776 + i for i, code in enumerate(codes[:-1])}

    def index(self, code):
        if code < 256:
            if code < 128:
                return max(0, code - 32)
            if code <= 223:
                return code - 64
        elif code >= 39028:
            return self.later.get(code)
        elif code >> 8 > 136:
            a = code - (1 if code & 128 else 0)
            return (16742144 + a >> 8) * 188 + (a & 255) + 841 & 65535
        else:
            for start, end, index in self.ranges[:20]:
                if start <= code <= end:
                    return code - start + index
        return None

def box(index):
    x = ((index & 15) + (index >> 10) * 16) * CELL
    y = (index >> 4 & 63) * CELL
    assert x + CELL <= WIDTH and y + CELL <= HEIGHT
    return (x, y, x + CELL, y + CELL)

def atlas(blob):
    assert len(blob) == PIXELS + WIDTH * HEIGHT and blob[:3] == b'\x00\x01\x01'
    assert struct.unpack_from('<HHBB', blob, 12) == (WIDTH, HEIGHT, 8, 0)
    palette = [blob[i] for i in range(21, PIXELS, 4)]
    assert palette == list(range(256))
    return Image.frombytes('L', (WIDTH, HEIGHT), blob[PIXELS:]).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

def glyph(font, char):
    return baseline_glyph(font, char, cell=CELL)

def scan_unicode_table(raw):
    records = raw.split(b'\x00')
    assert records[-1] == b'' and len(records) % 2 == 1
    values = defaultdict(set)
    for word, code in zip(records[:-1:2], records[1:-1:2]):
        char = word.decode('utf-8')
        assert len(char) == 1 and 1 <= len(code) <= 2
        values[char].add(code)
    return values

def prepare_font(work, font_path, required, retained, render=True):
    mapping = Map((work / 'main.flat').read_bytes())
    blob = (work / 'FONTMARU.bin').read_bytes()
    image = atlas(blob)
    needed = required | retained
    assigned = {}
    reserved = {}
    codes = {}
    unencodable = []
    rendered = {}
    skips = []
    with TTFont(font_path) as src_font:
        cmap = src_font.getBestCmap()
    for char in sorted(needed):
        try:
            raw = char.encode('cp932')
        except UnicodeError:
            raw = b''
        idx = mapping.index(int.from_bytes(raw, 'big')) if raw else None
        if idx is None:
            if char in required:
                unencodable.append(char)
            continue
        assigned[char] = raw
        previous = reserved.setdefault(idx, [])
        previous.append(char)
        if char in required and ord(char) in cmap:
            rendered.setdefault(idx, char)
    for lead in range(129, 240):
        for trail in range(64, 253):
            raw = bytes((lead, trail))
            index = mapping.index(lead << 8 | trail)
            if index is None or index in reserved:
                continue
            try:
                c = raw.decode('cp932')
            except UnicodeError:
                continue
            if len(c) != 1:
                continue
            codes.setdefault(index, (raw, c))
    assert len(codes) >= len(unencodable), (len(codes), len(unencodable))
    additions = []
    for char, (index, (raw, old)) in zip(unencodable, sorted(codes.items(), reverse=True)):
        assert ord(char) in cmap, char
        assigned[char] = raw
        rendered[index] = char
        additions.append({'char': char, 'code': raw.hex(), 'glyph': index, 'previous_character': old})
    assert set(required) <= assigned.keys()
    source_table = (work / 'UNICODE_SJIS.bin').read_bytes()
    old_unicode = scan_unicode_table(source_table)
    extra = []
    for char in sorted(required):
        if ord(char) < 128 or char in old_unicode:
            continue
        extra.append(char.encode('utf-8') + b'\x00' + assigned[char] + b'\x00')
    unicode_table = source_table + b''.join(extra)
    readback = scan_unicode_table(unicode_table)
    for g in additions:
        assert bytes.fromhex(g['code']) in readback[g['char']]
    if render:
        font = ImageFont.truetype(str(font_path), 55)
        for idx, char in rendered.items():
            image.paste(glyph(font, char), box(idx))
        new_blob = blob[:PIXELS] + image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    else:
        new_blob = blob
    stats = {'required': len(required), 'reserved_cells': len(reserved), 'wenkai_cells': len(rendered), 'extended': len(additions), 'available_cells': len(codes), 'unicode_table_added': len(extra), 'atlas': [WIDTH, HEIGHT]}
    return (assigned, new_blob, unicode_table, additions, stats)

def glyph_sets(work):
    from prepare_shini import archive
    from audit_shini_translation import shini
    translation = json.loads((work / 'translation_audit.json').read_text('utf-8'))
    required = set()
    retained = set()
    with (work / 'aligned_rows.jsonl').open(encoding='utf-8') as rows:
        for line in rows:
            row = json.loads(line)
            value = row['translation']
            if '\u200b' in value:
                assert (row['script'], row['id']) == ('2-16', 219) and value.count('\u200b') == 2 and ('时\u200b\u200b间' in value)
                value = value.replace('时\u200b\u200b间', '时间')
            required.update((c for c in value if ord(c) >= 32))
    for row in translation['glossary']:
        target = row['translation']
        assert target
        required.update((c for c in target if ord(c) >= 32))
    entries, data = archive.load(work / 'resources/SCRDATA.BIN', work / 'resources/SCRDATA.ARC')
    for entry in entries:
        result, error = shini.D.disasm(archive.unpack_entry(data, entry))
        assert error is None
        for _, _, _, _, operands in result:
            for code, operand in operands:
                if code == 3:
                    retained.update((c for c in operand if ord(c) >= 32))
    flat = (work / 'main.flat').read_bytes()
    for raw in re.findall(b'[^\\x00]{3,4096}(?=\\x00)', flat[372736:527960]):
        try:
            value = raw.decode('utf-8')
        except UnicodeError:
            continue
        retained.update((c for c in value if ord(c) >= 32))
    return (required, retained)

def verify_native_cells(native):
    from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
    from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R0
    reader = Map(native)
    emu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    emu.mem_map(0, 1048576)
    emu.mem_write(0, native)
    wanted = set(reader.later)
    for lead in range(129, 240):
        for trail in range(64, 253):
            code = lead << 8 | trail
            if reader.index(code) is None:
                continue
            try:
                c = code.to_bytes(2, 'big').decode('cp932')
            except UnicodeError:
                continue
            if len(c) == 1:
                wanted.add(code)
    for code in sorted(wanted):
        emu.reg_write(UC_ARM_REG_SP, 1015808)
        emu.reg_write(UC_ARM_REG_LR, 983040)
        emu.reg_write(UC_ARM_REG_R0, code)
        emu.emu_start(342752, 983040, count=50000)
        assert emu.reg_read(UC_ARM_REG_R0) == reader.index(code), (hex(code), emu.reg_read(UC_ARM_REG_R0), reader.index(code))
    return len(wanted)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--font', type=Path, default=Path(__file__).resolve().parents[1] / 'resources/fonts/LXGWWenKai-Regular.ttf')
    a = p.parse_args()
    required, retained = glyph_sets(a.work)
    assigned, font_bytes, unicode_table, additions, stats = prepare_font(a.work, a.font, required, retained)
    stats['native_double_byte_checks'] = verify_native_cells((a.work / 'main.flat').read_bytes())
    font = ImageFont.truetype(str(a.font), 55)
    image = atlas(font_bytes)
    for item in additions:
        actual = image.crop(box(item['glyph']))
        assert actual.tobytes() == glyph(font, item['char']).tobytes()
    output = a.work / 'font_candidate'
    output.mkdir(exist_ok=True)
    (output / 'FONTMARU').write_bytes(font_bytes)
    (output / 'UNICODE_SJIS').write_bytes(unicode_table)
    result = {'counts': stats, 'extension': additions, 'text_encoding': {char: b.hex() for char, b in assigned.items()}, 'font_sha256': hashlib.sha256(font_bytes).hexdigest(), 'unicode_sha256': hashlib.sha256(unicode_table).hexdigest()}
    (output / 'font_summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Font independent extended-tile readback PASS', json.dumps(stats, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
