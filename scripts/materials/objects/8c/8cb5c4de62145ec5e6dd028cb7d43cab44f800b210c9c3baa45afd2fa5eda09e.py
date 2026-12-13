"""Read and extend UTF-8 UF and FU bitmap fonts used by Switch STCM titles."""
from dataclasses import dataclass
from pathlib import Path
import argparse
import json
import math
import re
import struct
from functools import lru_cache
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

@dataclass
class UF:
    header: bytes
    prefix: bytes
    footer: bytes
    glyphs: list
    mapping: dict

def read_uf(blob):
    endian = byte_order(blob)
    range_count, = struct.unpack_from(endian + 'H', blob, 2)
    count, = struct.unpack_from(endian + 'I', blob, 4)
    end, ranges, table, pixels = struct.unpack_from(endian + '4I', blob, 16)
    assert filesafe(32, ranges, table, pixels, end, len(blob))
    assert (table - ranges) % 12 == 0 and pixels == table + count * 8
    assert range_count == (table - ranges) // 12, ('native FFU range-count mismatch', range_count, (table - ranges) // 12)
    glyphs = []
    last = 0
    for idx in range(count):
        width, height, length, offset = struct.unpack_from(endian + 'BBHI', blob, table + idx * 8)
        assert offset == last and length == (width + 7) // 8 * 4 * height, (idx, width, height, length)
        last += length
        glyphs.append((width, height, blob[pixels + offset:pixels + last]))
    assert last == end - pixels
    mapping = {}
    prior = 0
    for pos in range(ranges, table, 12):
        start, stop, first = struct.unpack_from(endian + '3I', blob, pos)
        assert prior <= start < stop and first + stop - start <= count
        prior = stop
        mapping.update(((code, first + code - start) for code in range(start, stop)))
    assert set(mapping.values()) == set(range(count))
    return UF(blob[:32], blob[32:ranges], blob[end:], glyphs, mapping)

def filesafe(*positions):
    return list(positions) == sorted(positions)

def byte_order(blob):
    return {b'UF': '<', b'FU': '>'}[bytes(blob[:2])]

def utf8key(char):
    return int.from_bytes(char.encode('utf-8'), 'big')

def write_uf(uf):
    endian = byte_order(uf.header)
    ranges = []
    for code, index in sorted(uf.mapping.items()):
        if ranges and code == ranges[-1][1] and (index == ranges[-1][2] + code - ranges[-1][0]):
            ranges[-1][1] += 1
        else:
            ranges.append([code, code + 1, index])
    mapping = b''.join((struct.pack(endian + '3I', *item) for item in ranges))
    entries = bytearray()
    bitmap = bytearray()
    for w, h, pixels in uf.glyphs:
        entries.extend(struct.pack(endian + 'BBHI', w, h, len(pixels), len(bitmap)))
        bitmap.extend(pixels)
    r = 32 + len(uf.prefix)
    g = r + len(mapping)
    p = g + len(entries)
    end = p + len(bitmap)
    header = bytearray(uf.header)
    assert len(ranges) <= 65535
    struct.pack_into(endian + 'H', header, 2, len(ranges))
    struct.pack_into(endian + 'I', header, 4, len(uf.glyphs))
    struct.pack_into(endian + '4I', header, 16, end, r, g, p)
    return b''.join((header, uf.prefix, mapping, entries, bitmap, uf.footer))

@lru_cache(maxsize=64)
def coverage_palette(prefix):
    if not prefix:
        return tuple(((i + 8) // 17 for i in range(256)))
    assert len(prefix) == 1032 and prefix[:3] == b'\x03\x10\x01'
    colors = [tuple(prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)]
    transparent = min(range(16), key=lambda i: (colors[i][3], max(colors[i][:3]), i))
    assert colors[transparent][3] == 0 and prefix[3] == transparent, (prefix[:8].hex(), transparent)
    intensity = [max(c[:3]) * c[3] / 255 for c in colors]
    lut = []
    for value in range(256):
        if value == 0:
            idx = transparent
        else:
            idx = min(range(16), key=lambda i: (abs(intensity[i] - value), colors[i][3] if intensity[i] == 0 else 0, i))
        lut.append(idx)
    assert lut[0] == transparent and intensity[lut[255]] == 255
    return tuple(lut)

def glyph(font, char, height, baseline, stroke_width=0, palette=b'', advance_width=None):
    left, top, right, bottom = font.getbbox(char, anchor='ls', stroke_width=stroke_width)
    origin = max(0, -left)
    natural_width = max(1, origin + math.ceil(font.getlength(char)), origin + right)
    width = natural_width if advance_width is None else advance_width
    assert width > 0
    assert -baseline <= top and baseline + bottom <= height, (repr(char), top, bottom, baseline, height)
    stride = (width + 7) // 8 * 8
    rendered = Image.new('L', (natural_width, height))
    ImageDraw.Draw(rendered).text((origin, baseline), char, font=font, fill=255, anchor='ls', stroke_width=stroke_width, stroke_fill=255)
    if natural_width != width:
        rendered = rendered.resize((width, height), Image.Resampling.LANCZOS)
    image = Image.new('L', (stride, height))
    image.paste(rendered)
    pixels = image.tobytes()
    lut = coverage_palette(bytes(palette))
    packed = bytes((lut[a] << 4 | lut[b] for a, b in zip(pixels[::2], pixels[1::2])))
    assert image.getextrema()[1] or char.isspace(), hex(ord(char))
    return (width, height, packed)

def build(source, font_path, characters):
    original = read_uf(source)
    assert utf8key('フ') in original.mapping and utf8key('月') in original.mapping
    assert write_uf(original) == source, 'original FFU does not round trip byte for byte'
    with TTFont(font_path) as ttf:
        cmap = ttf.getBestCmap()
    output = UF(original.header, original.prefix, original.footer, list(original.glyphs), dict(original.mapping))
    height = original.glyphs[0][1]
    assert all((row[1] == height for row in original.glyphs))
    font_size, baseline = {37: (31, 30), 99: (77, 82)}[height]
    font = ImageFont.truetype(str(font_path), font_size)
    added = 0
    replaced = 0
    missing = []
    unchanged = []
    for char in sorted(characters, key=ord):
        code = utf8key(char)
        if ord(char) not in cmap:
            (missing if code not in output.mapping else unchanged).append(char)
            continue
        if char.isspace() and code in output.mapping:
            continue
        new = glyph(font, char, height, baseline, palette=output.prefix)
        if code in output.mapping:
            output.glyphs[output.mapping[code]] = new
            replaced += 1
        else:
            output.mapping[code] = len(output.glyphs)
            output.glyphs.append(new)
            added += 1
    if missing:
        raise ValueError('Unmapped characters: ' + repr(''.join(missing)))
    packed = write_uf(output)
    actual = read_uf(packed)
    assert actual.mapping == output.mapping and actual.glyphs == output.glyphs
    assert actual.prefix == output.prefix and actual.footer == output.footer
    assert write_uf(actual) == packed
    assert all((utf8key(c) in actual.mapping for c in characters))
    stats = {'original_glyphs': len(original.glyphs), 'output_glyphs': len(actual.glyphs), 'replaced': replaced, 'added': added, 'original_marks_retained': unchanged, 'required': len(characters)}
    return (packed, stats)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'font', 'aligned', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    characters = set()
    with args.aligned.open(encoding='utf-8') as rows:
        for line in rows:
            row = json.loads(line)
            if row['translation'] is None:
                continue
            text = re.sub('#[A-Za-z]+\\[[^\\]]*\\]', '', row['translation'])
            characters.update((c for c in text if ord(c) >= 32))
    packed, stats = build(args.source.read_bytes(), args.font, characters)
    with args.output.open('xb') as f:
        f.write(packed)
    print(json.dumps(stats, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
