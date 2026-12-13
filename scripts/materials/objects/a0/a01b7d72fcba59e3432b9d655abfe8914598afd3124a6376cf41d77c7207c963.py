"""Independently verify a DistortedCode repair ZIP and its native CPU text path."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zipfile
from PIL import Image, ImageDraw, ImageFont
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
import unicorn.arm64_const as arm
from build_distortedcode_zh import FONT, SYSTEM, arc, disasm, read_operands, strip_text
from distortedcode_font import configure, glyph_box, glyph_index
from distortedcode_layout import BUILD_ID, GLYPH_SIZE, MARKER, MAX_LINE_CHARACTERS, MAX_LINE_WIDTH, NORMAL_RIGHT, ORIGINAL_WIDTH, RETIRED_FRAGMENT, SPACING, fit_lines
from distortedcode_ui import unicode_entries
TITLE = '0100B9701BD4E000'
SCRIPT = 1579608
OBJECT = SCRIPT + 232496
STRING = 4718592
ATLAS = 4784128
STOP = 5242880
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
MARK = MARKER.encode('ascii')
VERTICES = 3145728
SECONDARY = 3407872
UV = 3670016
UNICODE_MAP = 155591560

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def ips_image(native, ips):
    assert ips[:5] == b'PATCH' and ips[-3:] == b'EOF'
    image = bytearray(native)
    position, last_end = (5, 0)
    while position < len(ips) - 3:
        address = int.from_bytes(ips[position:position + 3], 'big') - 256
        size = int.from_bytes(ips[position + 3:position + 5], 'big')
        assert size and last_end <= address < address + size <= 602112
        position += 5
        image[address:address + size] = ips[position:position + size]
        position += size
        last_end = address + size
    assert position == len(ips) - 3
    return bytes(image)

class Renderer:

    def __init__(self, image, unicode_table=None):
        self.engine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.engine.mem_map(0, 5308416)
        self.engine.mem_write(0, image)
        self.engine.mem_write(ATLAS, struct.pack('<HH', 5600, 3200))
        self.unicode_table = unicode_table
        if unicode_table is not None:
            self.engine.mem_map(155590656, 4096)
            self.engine.mem_write(4194304, unicode_table)
            self.engine.mem_write(UNICODE_MAP, struct.pack('<QQ', len(unicode_table), 4194304))
        for address in (418308, 398972, 410196, 401616, 422424, 423848, 418380, 426364, 411312, 411712, 411600, 35024, 411936, 317568, 445184, 11648, 445168, 445296, 51808):
            self.engine.hook_add(UC_HOOK_CODE, self.on_call, begin=address, end=address)
        if unicode_table is None:
            self.engine.hook_add(UC_HOOK_CODE, lambda *_: self.back(), begin=407776, end=407776)
        self.call(102592, OBJECT, ATLAS, 1920, 1080, 512, 0)
        self.operands = iter((180, 134, 1500, 1080))
        reader_hook = self.engine.hook_add(UC_HOOK_CODE, self.on_call, begin=33176, end=33176)
        try:
            self.call(50552, SCRIPT)
        finally:
            self.engine.hook_del(reader_hook)
        self.initial = bytes(self.engine.mem_read(OBJECT, 472))
        assert struct.unpack_from('<hhhh', self.initial, 290) == (180, 134, 1500, 1080)
        assert self.initial[440:443] == bytes((50, 50, 255))
        self.draws = []
        self.quads = []
        self.geometry = []

    def get(self, index):
        return self.engine.reg_read(getattr(arm, 'UC_ARM64_REG_X' + str(index)))

    def set(self, index, value):
        self.engine.reg_write(getattr(arm, 'UC_ARM64_REG_X' + str(index)), value)

    def back(self, value=0):
        self.set(0, value)
        self.engine.reg_write(arm.UC_ARM64_REG_PC, self.get(30))

    def on_call(self, engine, address, _size, _data):
        if address == 418308:
            obj = self.get(0)
            engine.mem_write(obj + 5, b'\x01')
            for offset, value in ((8, VERTICES), (56, SECONDARY), (32, UV), (80, ATLAS)):
                engine.mem_write(obj + offset, struct.pack('<Q', value))
            self.back()
        elif address == 398972:
            self.back(1)
        elif address == 33176:
            self.back(next(self.operands))
        elif address == 410196:
            engine.mem_write(self.get(0) + 128, b'\x00\x00')
            self.back()
        elif address == 401616:
            text = bytes(engine.mem_read(self.get(1), 4)).split(b'\x00', 1)[0]
            self.draws.append((text, self.get(2) & 4294967295, self.get(3) & 4294967295))
        elif address == 422424:
            self.quads.append(tuple((self.get(index) & 4294967295 for index in (2, 3, 4, 5, 6, 7))))
            self.quad_index = self.get(1) & 65535
        elif address == 423848:
            positions = list(struct.iter_unpack('<fff', engine.mem_read(VERTICES + 72 * self.quad_index, 72)))
            uvs = list(struct.iter_unpack('<ff', engine.mem_read(UV + 48 * self.quad_index, 48)))
            self.geometry.append((positions, uvs))
        elif address in (418380, 426364, 411312, 411712, 411600, 35024, 411936, 317568):
            self.back()
        elif address == 445184:
            engine.mem_write(self.get(0), bytes([self.get(1) & 255]) * self.get(2))
            self.back(self.get(0))
        elif address == 445168:
            self.back(bytes(engine.mem_read(self.get(0), 255)).index(0))
        elif address == 445296:
            template = bytes(engine.mem_read(self.get(1), 255)).split(b'\x00', 1)[0]
            args = tuple((bytes(engine.mem_read(self.get(index), 64)).split(b'\x00', 1)[0] for index in range(2, 2 + template.count(b'%s'))))
            result = template % args
            engine.mem_write(self.get(0), result + b'\x00')
            self.back(len(result))
        elif address == 51808:
            self.formatted = bytes(engine.mem_read(self.get(1), 255)).split(b'\x00', 1)[0]
            self.back()
        elif address == 11648:
            self.back()

    def call(self, address, *args, budget=400000):
        for index, value in enumerate(args):
            self.set(index, value)
        self.set(30, STOP)
        self.engine.reg_write(arm.UC_ARM64_REG_SP, STOP - 4096)
        self.engine.emu_start(address, STOP, count=budget)
        assert self.engine.reg_read(arm.UC_ARM64_REG_PC) == STOP, hex(address)
        return self.get(0)

    def draw(self, raw, *, start_x=0, right=1500, scale=1.0, mode=0):
        self.draws.clear()
        self.quads.clear()
        self.geometry.clear()
        if mode == 0:
            self.engine.mem_write(OBJECT, self.initial)
        self.engine.mem_write(OBJECT + 294, struct.pack('<h', right))
        self.engine.mem_write(OBJECT + 432, struct.pack('<f', scale))
        self.engine.mem_write(OBJECT + 436, struct.pack('<f', scale))
        self.engine.mem_write(STRING, raw + b'\x00\x00\x00\x00')
        self.call(103376, OBJECT, STRING, start_x, 0, mode)
        return self.draws.copy()

    def ui_draw(self, raw):
        self.quads.clear()
        self.geometry.clear()
        self.engine.mem_write(OBJECT, self.initial)
        self.engine.mem_write(STRING, raw + b'\x00' * 4)
        self.call(404560, OBJECT, STRING, 0, 0, 0, 0, 32767, 1, budget=20000000)
        return self.quads[1::2]

    def history_text(self, raw):
        self.engine.mem_write(STRING, raw + b'\x00')
        result = self.call(110928, STRING + 4096, STRING, 254, 0, 1)
        return bytes(self.engine.mem_read(STRING + 4096, result))

    def expand_name(self, operands, name):
        state = STRING + 8192
        self.engine.mem_write(SCRIPT + 88, struct.pack('<Q', state))
        self.engine.mem_write(state, struct.pack('<Q', STRING) + bytes(24))
        self.engine.mem_write(SCRIPT + 116 + 524, name + b'\x00')
        self.engine.mem_write(STRING, operands)
        self.call(68636, SCRIPT)
        return self.formatted

def verify_page_loop(renderer, records):
    assert len(records) == 3
    engine = renderer.engine
    data_address, state = (4325376, 4390912)
    pairs = struct.unpack('<QQ', engine.mem_read(615496 + 16 * RETIRED_FRAGMENT, 16))
    assert pairs == (75312, 0) and engine.mem_read(pairs[0], 4) == bytes.fromhex('c0035fd6')
    message_handler, adjustment = struct.unpack('<QQ', engine.mem_read(615496 + 16 * 90, 16))
    assert adjustment == 0
    engine.mem_write(606096, struct.pack('<Q', SCRIPT))
    engine.mem_write(606120, struct.pack('<Q', 3932160))
    engine.mem_write(606768, struct.pack('<Q', 615496))
    pages, retired = ([], [])

    def message(*_):
        offset, = struct.unpack('<I', engine.mem_read(state + 12, 4))
        length, = struct.unpack('<I', engine.mem_read(state + 72, 4))
        payload = bytes(engine.mem_read(data_address + offset + 6, length - 6))
        assert payload.startswith(b'\x03' + MARK) and payload.endswith(b'\x00')
        pages.append(payload[1:-1])
        engine.mem_write(state + 16, struct.pack('<I', offset + length))
        engine.mem_write(SCRIPT + 76, struct.pack('<I', 1))
        renderer.back()

    def finish(*_):
        engine.mem_write(state, bytes(8))
        renderer.back()
    for address, hook in ((message_handler, message), (35364, lambda *_: renderer.back()), (39616, finish), (75312, lambda *_: retired.append(True))):
        engine.hook_add(UC_HOOK_CODE, hook, begin=address, end=address)
    expected = [records[index][7:-1] for index in (0, 2)]
    for obsolete in (True, False):
        pages.clear()
        retired.clear()
        fragment = b'\x00\x00' + records[1][2:] if obsolete else records[1]
        payload = records[0] + fragment + records[2] + b'\x00'
        engine.mem_write(data_address, payload)
        engine.mem_write(state, struct.pack('<Q56xQ', data_address, len(payload)))
        engine.mem_write(SCRIPT + 64, bytes(40))
        renderer.call(80112, state)
        assert pages == expected[:1] and (not retired)
        renderer.call(80112, state)
        assert pages == (expected[:1] if obsolete else expected)
        assert len(retired) == (0 if obsolete else 1)
        if not obsolete:
            renderer.call(80112, state)
        assert not any(engine.mem_read(state, 8))

def main(work, previous):
    package = json.loads((work / 'patch_summary.json').read_text('utf-8'))
    archive = Path(package['archive']['path'])
    assert sha(archive.read_bytes()) == package['archive']['sha256']
    counts = Counter()
    with zipfile.ZipFile(archive) as zipped, zipfile.ZipFile(previous) as old:
        assert zipped.testzip() is None
        original_meta = json.loads(old.read('构建摘要.json'))
        assert sha(previous.read_bytes()) == 'fe9add3d115545d15d74f755a0c9a6c313e7843944922988b570b6facc3b64fa'
        meta = json.loads(zipped.read('构建摘要.json'))
        assert meta['source_hashes'] == original_meta['source_hashes']
        for name, checksum in meta['source_hashes'].items():
            assert sha((work / 'resources' / name).read_bytes()) == checksum
        assert all((sha(zipped.read(name)) == entry['sha256'] and len(zipped.read(name)) == entry['size'] for name, entry in meta['files'].items()))
        assert len(meta['files']) == 5

        def members(container, basename):
            data = container.read(PREFIX + basename + '.BIN')
            content = container.read(PREFIX + basename + '.ARC')
            assert data[:12] == b'LSDARC V.100'
            position, previous_end, result = (16, 0, {})
            for _ in range(struct.unpack_from('<I', data, 12)[0]):
                packed, offset, size, aligned = struct.unpack_from('<IIII', data, position)
                assert not packed and previous_end == offset and (aligned % 2048 == 0) and (size <= aligned)
                previous_end = offset + aligned
                assert not any(content[offset + size:previous_end])
                end = data.index(0, position + 16)
                result[data[position + 16:end].decode('cp932')] = content[offset:offset + size]
                position = end + 1
            assert position == len(data) and previous_end == len(content)
            return result
        scripts = members(zipped, 'SCRDATA')
        old_scripts = members(old, 'SCRDATA')
        fonts = members(zipped, 'FONTDATA')
        ips = zipped.read(next((name for name in meta['files'] if name.endswith(BUILD_ID + '.ips'))))
        ui_events = json.loads(zipped.read('补译系统文案.json'))
    custom = {bytes.fromhex(row['code']): row['char'] for row in meta['custom_encoding']}
    previous_custom = {bytes.fromhex(row['code']): row['char'] for row in original_meta['custom_encoding']}
    inverse = {value: key for key, value in custom.items()}

    def decode(raw, table=custom):
        result, position = ([], 0)
        while position < len(raw):
            first = raw[position]
            size = 2 if 129 <= first <= 159 or 224 <= first <= 234 else 1
            code = raw[position:position + size]
            result.append(table.get(code) or code.decode('cp932'))
            position += size
        return ''.join(result)

    def encode(text):
        return b''.join((inverse[char] if char in inverse else char.encode('cp932') for char in text))

    def output_text(text):
        return strip_text(text.removeprefix(MARKER))
    original_entries, original_archive = arc.load(work / 'resources/SCRDATA.BIN', work / 'resources/SCRDATA.ARC')
    samples = []
    variable_samples = {}
    continuation_samples = []
    page_samples = []
    script_ui = {(item['script'], item['id'], item['operand']): item for item in ui_events if 'script' in item}
    for entry in original_entries:
        name = entry['name']
        source = arc.unpack_entry(original_archive, entry)
        original_rows, error = disasm(source)
        assert error is None
        actual = scripts[name]
        historical = old_scripts[name]
        rows, error = disasm(actual)
        assert error is None
        old_rows, error = disasm(historical)
        assert error is None
        if name in SYSTEM:
            assert source == historical and len(rows) == len(original_rows)
            for row, changed in zip(original_rows, rows, strict=True):
                assert (row[1], row[3]) == (changed[1], changed[3])
                old_args = read_operands(source, row[0], row[2])
                new_args = read_operands(actual, changed[0], changed[2])
                for operand, ((old_kind, old_value), (new_kind, new_value)) in enumerate(zip(old_args, new_args, strict=True)):
                    item = script_ui.pop((name, row[3], operand), None)
                    assert old_kind == new_kind
                    if item is None:
                        assert old_value == new_value
                    else:
                        assert old_kind == 3 and old_value.decode('cp932') == item['source']
                        assert decode(new_value) == item['translation']
                        assert decode(new_value).rpartition(',')[-1] == item['source'].rpartition(',')[-1]
                        counts['independent_script_ui'] += 1
            continue
        old_iter, new_iter = (iter(old_rows), iter(rows))
        before_texts, after_texts, source_fragments, old_variables, new_variables = ([], [], [], [], [])
        for row in original_rows:
            offset, op, size, ident, operands = row
            key = f'{name}:{offset}'
            prior = next(old_iter)
            prior_rows = [prior] + [next(old_iter) for _ in original_meta['extra_after'].get(key, [])]
            changed = next(new_iter)
            assert ident == changed[3] == prior[3]
            following = [next(new_iter) for _ in meta['extra_after'].get(key, [])]
            if op not in (90, 252) or not operands or operands[0][0] != 3:
                assert not before_texts and (not following) and (len(prior_rows) == 1)
                if op in (240, 92):
                    old_args = read_operands(historical, prior[0], prior[2])
                    new_args = read_operands(actual, changed[0], changed[2])
                    assert all((old_kind == new_kind and (decode(old_value, previous_custom) == decode(new_value) if old_kind == 3 else old_value == new_value) for (old_kind, old_value), (new_kind, new_value) in zip(old_args, new_args, strict=True)))
                else:
                    assert actual[changed[0]:changed[0] + changed[2]] == source[offset:offset + size]
                counts['unchanged_non_message_records'] += 1
                continue
            raw = operands[0][1]
            source_fragments.append(raw)
            old_variables.extend((value for kind, value in read_operands(source, offset, size)[1:] if kind == 6))
            before_texts.extend((decode(read_operands(historical, item[0], item[2])[0][1], previous_custom) for item in prior_rows if item[1]))
            if following:
                continuation_samples.append([read_operands(actual, item[0], item[2])[0][1] for item in (changed, *following)])
            if changed[1] == RETIRED_FRAGMENT and (not page_samples):
                index = rows.index(changed)
                preceding = next((item for item in reversed(rows[:index]) if item[1] == 90), None)
                subsequent = next((item for item in rows[index + 1:] if item[1] == 90), None)
                if preceding and subsequent:
                    page_samples.extend((actual[item[0]:item[0] + item[2]] for item in (preceding, changed, subsequent)))
            for item in [changed, *following]:
                if item[1] == RETIRED_FRAGMENT:
                    assert item[2] == 6 and after_texts
                    counts['retired_soft_fragments'] += 1
                    continue
                assert item[1] in (90, 252)
                args = read_operands(actual, item[0], item[2])
                value = args[0][1]
                text = decode(value)
                assert text.startswith(MARKER)
                assert len(value) + 16 * text.count('%s') <= 254
                assert len(args) == (13 if item[1] == 252 else 1)
                slot_count = 0
                for kind, arg in args[1:]:
                    if kind == 6:
                        assert arg == b'\x0c\x02'
                        new_variables.append(arg)
                        slot_count += 1
                    else:
                        assert (kind, arg) == (1, b'\xff' * 4)
                assert text.count('%s') == slot_count
                if slot_count:
                    variable_samples[slot_count] = (actual[item[0] + 6:item[0] + item[2]], value)
                after_texts.append(text)
                samples.append(text)
            counts['translated_source_instructions'] += 1
            if raw.endswith(('\\u', '\\u\\d')):
                continue
            assert raw.endswith('\\d') == after_texts[-1].endswith('\\d')
            assert re.match('(?:\\\\n)*', source_fragments[0]).group() == re.match('(?:\\\\n)*', after_texts[0].removeprefix(MARKER)).group()
            assert re.findall('@[A-Za-z]', ''.join(source_fragments)) == re.findall('@[A-Za-z]', ''.join(after_texts))
            assert ''.join(map(output_text, before_texts)) == ''.join(map(output_text, after_texts))
            assert old_variables == new_variables
            counts['complete_translation_groups'] += 1
            counts['dynamic_name_groups'] += bool(old_variables)
            before_texts, after_texts, source_fragments, old_variables, new_variables = ([], [], [], [], [])
        assert not before_texts and next(old_iter, None) is next(new_iter, None) is None
        assert source[:16] == actual[:16] and actual[rows[-1][0] + rows[-1][2]:] == b'\x00'
    assert not script_ui
    primary = fonts.pop('FONTMARU')
    original = (work / 'FONTMARU.bin').read_bytes()
    assert primary[:1042] == original[:1042] and len(primary) == len(original)
    unicode_table = fonts.pop('UNICODE_SJIS')
    original_table = (work / 'UNICODE_SJIS.bin').read_bytes()
    assert unicode_table.startswith(original_table)
    assert all((content == (work / (name + '.bin')).read_bytes() for name, content in fonts.items()))
    configure(work)
    raster = Image.frombytes('L', (5600, 3200), primary[1042:]).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    face = ImageFont.truetype(str(FONT), 46)
    ui_chars = set(''.join((item['translation'] for item in ui_events)))
    for char in set(''.join(map(output_text, samples))) | set('。，、」Ayig0') | ui_chars - {'\n'}:
        code = encode(char)
        slot = glyph_index(int.from_bytes(code, 'big'))
        assert slot is not None
        tile = raster.crop(glyph_box(slot))
        reference = Image.new('L', (80, 50))
        ImageDraw.Draw(reference).text((10, 41), char, font=face, fill=255, anchor='ls')
        actual_box, expected_box = (tile.getbbox(), reference.getbbox())
        if char.isspace():
            assert actual_box is None
        else:
            assert actual_box and expected_box
            assert actual_box[1::2] == expected_box[1::2], char
            assert actual_box[2] <= (25 if len(code) == 1 else 50), char
        counts['sampled_glyphs'] += 1
    assert raster.crop(glyph_box(glyph_index(33090))).getbbox()[3] == 45
    assert raster.crop(glyph_box(glyph_index(33091))).getbbox()[3] == 46
    native = (work / 'main.flat').read_bytes()
    patched_bytes = ips_image(native, ips)
    patched = Renderer(patched_bytes)
    stock = Renderer(native)
    lines_checked = 0
    max_right = 0
    boundary_cases = ['中' * 20 + '。', '中' * 19 + '？」', '中' * 20 + 'A。', '中' * 20 + '!', '中' * 19 + '「中」', '中' * 20 + 'A,中', '中' * 18 + '「(中)」', 'A' * 43 + '。', '中' * 18 + '伴星澪。」', '中' * 18 + '自定义名字。」', '中' * 20 + '.' + '」', '中' * MAX_LINE_CHARACTERS, '中' * (MAX_LINE_CHARACTERS + 1)]
    test_scales = (1.0, 0.8)
    for scale in test_scales:
        width, origin = (ORIGINAL_WIDTH, 0)
        for text in boundary_cases:
            payload = encode(text)
            current = patched.draw(MARK + payload, start_x=origin, right=width + 180 + origin, scale=scale)
            target_width = (MAX_LINE_CHARACTERS - 1) * int(GLYPH_SIZE * scale + SPACING) + GLYPH_SIZE * scale
            expected = fit_lines(text, width=target_width, size=GLYPH_SIZE * scale)
            result = {}
            for raw, x, y in current:
                result.setdefault(y, []).append(decode(raw))
                assert x + (GLYPH_SIZE / 2 if len(raw) == 1 else GLYPH_SIZE) * scale <= 180 + origin + target_width, (scale, text, decode(raw), x, target_width)
            assert [''.join(line) for line in result.values()] == expected, (width, text, result, expected)
            assert patched.history_text(MARK + payload + b'\\d') == payload
            assert patched.draw(payload, start_x=origin, right=width + 180 + origin, scale=scale) == stock.draw(payload, start_x=origin, right=width + 180 + origin, scale=scale)
    patched.draw(MARK + encode('中A，。'))
    for char, quads, faces in zip('中A，。', zip(patched.quads[::2], patched.quads[1::2]), zip(patched.geometry[::2], patched.geometry[1::2]), strict=True):
        for quad, (positions, uvs) in zip(quads, faces, strict=True):
            u, v, _, _ = glyph_box(glyph_index(int.from_bytes(encode(char), 'big')))
            cell_width = 25 if char == 'A' else 50
            assert quad[2:] == (u, v, cell_width, 50)
            assert max((point[0] for point in positions)) - min((point[0] for point in positions)) == cell_width * 1.17
            assert max((point[1] for point in positions)) - min((point[1] for point in positions)) == GLYPH_SIZE
            assert set(uvs) == {(u, v), (u + cell_width, v), (u, v + 50), (u + cell_width, v + 50)}
    assert set(variable_samples) == {1, 2}
    for operands, template in variable_samples.values():
        for name in ('澪', '自定义名字', 'MiO'):
            expected = template.replace(b'%s', encode(name))
            actual = patched.expand_name(operands, encode(name))
            assert actual == expected
            assert ''.join((decode(raw) for raw, _, _ in patched.draw(actual))) == output_text(decode(expected))
    for first, following in continuation_samples:
        first_draw = patched.draw(first)
        tail_draw = patched.draw(following, mode=2)
        assert first_draw and tail_draw and (tail_draw[0][2] > first_draw[-1][2])
        assert max((y for _, _, y in first_draw + tail_draw)) + GLYPH_SIZE <= 1080
        assert ''.join((decode(raw) for raw, _, _ in first_draw + tail_draw)) == ''.join((output_text(decode(raw)) for raw in (first, following)))
    verify_page_loop(Renderer(patched_bytes), page_samples)
    ui = Renderer(patched_bytes, unicode_table)
    table = unicode_entries(unicode_table)
    ui_native_checks = 0
    for item in ui_events:
        if 'offset' not in item:
            continue
        offset = item['offset']
        source = item['source'].encode() + b'\x00'
        assert native[offset:offset + len(source)] == source
        translation = item['translation'].encode() + b'\x00'
        assert patched_bytes[offset:offset + len(translation)] == translation
        text = item['translation'].replace('%d', '3').replace('%s', '剧情')
        for char in set(text):
            if not char.isascii():
                assert table[char] == encode(char)
        quads = ui.ui_draw(text.encode())
        expected = []
        for char in text:
            if char in ' \n':
                continue
            code = encode(char)
            box = glyph_box(glyph_index(int.from_bytes(code, 'big')))
            expected.append((*box[:2], 25 if char.isascii() else 50, 50))
        assert [quad[2:] for quad in quads] == expected, (hex(offset), text, quads)
        ui_native_checks += 1
    body_distinct = {output_text(text) for text in samples}
    assert MAX_LINE_WIDTH == 1540.5
    assert len(fit_lines('中' * MAX_LINE_CHARACTERS)) == 1
    assert len(fit_lines('中' * (MAX_LINE_CHARACTERS + 1))) == 2
    max_lines = 0
    for body in body_distinct:
        for name in ('澪', '自定义名字') if '%s' in body else ('',):
            body_with_name = body.replace('%s', name)
            lines = fit_lines(body_with_name, half=lambda char: len(encode(char)) == 1)
            max_lines = max(max_lines, len(lines))
            for line in lines:
                position = 180
                for char in line:
                    size = GLYPH_SIZE / 2 if len(encode(char)) == 1 else GLYPH_SIZE
                    max_right = max(max_right, position + size)
                    assert position + size <= NORMAL_RIGHT
                    position += int(size - 1)
                lines_checked += 1
    result = dict(status='independent_readback_pass', title_id=TITLE, version=meta['version'], archive=str(archive), archive_sha256=sha(archive.read_bytes()), counts=dict(counts), native_boundary_cases=len(boundary_cases) * len(test_scales), native_name_format_cases=6, simulated_lines=lines_checked, native_utf8_ui_cases=ui_native_checks, native_page_loop_cases=2, native_multirecord_groups=len(continuation_samples), max_logical_right=max_right, max_lines_per_fragment=max_lines, quad_sampling_verified=True, runtime_tested=False)
    (work / 'independent_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
