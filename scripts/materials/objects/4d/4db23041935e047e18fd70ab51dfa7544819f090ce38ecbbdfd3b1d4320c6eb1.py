"""Build-ID-specific DistortedCode dialogue geometry and line fitting."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import re
import struct
from build_ghp_native_wrap import branch, compile_scattered
MARKER = '\\j'
BUILD_ID = '3B04C4B8EA7D3A6E85A1E6787F52B2818F787342000000000000000000000000'
CLOSE = '，。！？；：、」』）》】〉］〕…,.!?;:)]}”’％'
OPEN = '「『（《【({[“‘〈［〔'
NORMAL_ORIGIN = 180
ORIGINAL_RIGHT = 1500
ORIGINAL_WIDTH = ORIGINAL_RIGHT - NORMAL_ORIGIN
GLYPH_SIZE = 65 * 0.9
SPACING = -1
MAX_LINE_CHARACTERS = 27
MAX_LINE_WIDTH = (MAX_LINE_CHARACTERS - 1) * int(GLYPH_SIZE + SPACING) + GLYPH_SIZE
NORMAL_RIGHT = NORMAL_ORIGIN + MAX_LINE_WIDTH
RETIRED_FRAGMENT = 91
HOOKS = {103520: ('distorted_measure', 505546793), 104772: ('distorted_half_fit', 505487360), 105112: ('distorted_full_fit', 506077184), 423360: ('distorted_quad_width', 505545249), 423432: ('distorted_quad_height', 505545249)}
QUAD_CALLS = (403304, 403364, 403604, 403664)

def fit_lines(text, width=NORMAL_RIGHT - NORMAL_ORIGIN, size=GLYPH_SIZE, spacing=SPACING, half=lambda char: char.isascii()):
    """Use native pen advance and actual quad width, without hanging marks."""
    lines = []
    start = position = pen = 0
    while position < len(text):
        end = position + 1
        while end < len(text) and (text[end - 1] in OPEN or text[end] in CLOSE):
            end += 1
        sizes = [size / 2 if half(char) else size for char in text[position:end]]
        right = pen + sum((int(value + spacing) for value in sizes[:-1])) + sizes[-1]
        if pen and right > width:
            lines.append(text[start:position])
            start, pen = (position, 0)
        pen += sum((int(value + spacing) for value in sizes))
        position = end
    if start != len(text):
        lines.append(text[start:])
    return lines

def fragments(source, translation):
    """Remove soft source fragmentation, but retain authored controls and click boundaries."""
    prefix = re.match('(?:\\\\n|@[A-Za-z])*', source[0]).group()
    suffix = re.search('(?:\\\\[ud])+$', source[-1])
    suffix = suffix.group() if suffix else ''
    controls = [re.findall('\\\\[A-Za-z]|@[A-Za-z]', text) for text in source]
    interior = controls[0][len(re.findall('\\\\n|@[A-Za-z]', prefix)):] + sum(controls[1:], [])
    if suffix:
        interior = interior[:-len(suffix) // 2]
    assert interior in (['\\u', '\\d'] * (len(source) - 1), ['\\u', '\\d', '\\n']), (source, interior)
    if 2 * len(translation) + len(prefix) + len(suffix) + len(MARKER) <= 240:
        return [MARKER + prefix + translation + suffix]
    assert '%s' not in translation and (not prefix.replace('\\n', '')), source
    lines = fit_lines(translation)
    split = max((index for index in range(1, len(lines)) if 2 * len(''.join(lines[:index])) + len(prefix) + 6 <= 240))
    return [MARKER + prefix + ''.join(lines[:split]) + '\\u\\d', MARKER + ''.join(lines[split:]) + suffix]

def make_native_patch(work, destination, literals=()):
    native = (work / 'main.flat').read_bytes()
    nso = (work / 'main').read_bytes()
    assert nso[64:96].hex().upper() == BUILD_ID
    text_size, = struct.unpack_from('<I', nso, 24)
    rodata_start, rodata_size = struct.unpack_from('<II', nso, 36)
    handler, adjustment = struct.unpack_from('<QQ', native, 615496 + 16 * RETIRED_FRAGMENT)
    assert (handler, adjustment, native[handler:handler + 4]) == (75312, 0, bytes.fromhex('c0035fd6'))

    def mask(chars, lead, origin):
        values = [char.encode('cp932') for char in set(chars)]
        return sum((1 << code[-1] - origin for code in values if code[:-1] == lead and 0 <= code[-1] - origin < (32 if not lead else 64)))
    native_symbols = dict(measure_continue=103524, half_fit_continue=104776, full_fit_continue=105116, half_draw=106940, full_draw=106452, half_break=105700, full_break=106072, half_return=107008, full_return=106520, glyph_quad=422424, quad_width_continue=423364, quad_height_continue=423436, wide_close=mask(CLOSE, b'\x81', 64), wide_open=mask(OPEN, b'\x81', 64), ascii_close_low=mask(CLOSE, b'', 32))
    build = work / 'native'
    build.mkdir(exist_ok=True)
    patches, symbols, _ = compile_scattered(native, text_size, assembly=Path(__file__).with_name('distortedcode_wrap.S'), output=build, native_symbols=native_symbols, globals_=(*[hook for hook, _ in HOOKS.values()], 'distorted_dialogue_quad'), executable_start=512, with_punctuation_pool=False)
    for offset, (symbol, original) in HOOKS.items():
        assert struct.unpack_from('<I', native, offset)[0] == original
        patches.append((offset, branch(offset, symbols[symbol])))
    for offset in QUAD_CALLS:
        assert native[offset:offset + 4] == branch(offset, native_symbols['glyph_quad'], link=True)
        patches.append((offset, branch(offset, symbols['distorted_dialogue_quad'], link=True)))
    for offset, source, replacement in literals:
        assert rodata_start <= offset < offset + len(source) + 1 <= rodata_start + rodata_size
        assert native[offset:offset + len(source) + 1] == source + b'\x00'
        assert 0 < len(replacement) <= len(source) and b'\x00' not in replacement
        patches.append((offset, replacement.ljust(len(source), b'\x00')))
    ips = bytearray(b'PATCH')
    last_end = 0
    for offset, data in sorted(patches):
        assert last_end <= offset < offset + len(data) <= rodata_start + rodata_size
        last_end = offset + len(data)
        ips.extend((offset + 256).to_bytes(3, 'big') + len(data).to_bytes(2, 'big') + data)
    ips.extend(b'EOF')
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / (BUILD_ID + '.ips')
    target.write_bytes(ips)
    return target
