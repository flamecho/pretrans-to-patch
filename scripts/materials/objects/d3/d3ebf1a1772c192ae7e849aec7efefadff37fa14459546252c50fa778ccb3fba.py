"""Render Chinese story text into unused native CP932 FFU glyph slots."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import defaultdict
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from fontTools.ttLib import TTFont
from bws_ffu_font import read_uf, write_uf, glyph
from build_bws_patch import CPK
OUTLINE_WIDTH = 2

@lru_cache(maxsize=8)
def color_lookup(palette):
    colors = []
    for index in range(16):
        blue, green, red, alpha = palette[8 + index * 4:12 + index * 4]
        assert blue == green == red
        colors.append((red, alpha))
    return tuple((min(range(16), key=lambda index: (3 * (gray - colors[index][0]) ** 2 + (alpha - colors[index][1]) ** 2, index)) for gray in range(256) for alpha in range(256)))

def outlined_glyph(font, char, height, baseline, outline_width, palette, advance_width):
    assert len(palette) == 1032 and outline_width > 0
    left, top, right, bottom = font.getbbox(char, anchor='ls')
    assert -baseline <= top and baseline + bottom <= height, (repr(char), top, bottom, baseline, height)
    origin = max(0, -left)
    natural_width = max(1, origin + math.ceil(font.getlength(char)), origin + right)
    width = advance_width
    assert width > 0
    padding = outline_width + 2
    mask = Image.new('L', (natural_width + padding * 2, height + padding * 2))
    ImageDraw.Draw(mask).text((origin + padding, baseline + padding), char, font=font, fill=255, anchor='ls')
    expanded = mask.filter(ImageFilter.MaxFilter(outline_width * 2 + 1)).filter(ImageFilter.GaussianBlur(0.35))
    ring = ImageChops.subtract(expanded, mask)
    black = Image.new('RGBA', mask.size, (0, 0, 0, 0))
    black.putalpha(ring)
    white = Image.new('RGBA', mask.size, (255, 255, 255, 0))
    white.putalpha(mask)
    rendered = Image.alpha_composite(black, white).crop((padding, padding, padding + natural_width, padding + height))
    if natural_width != width:
        rendered = rendered.resize((width, height), Image.Resampling.LANCZOS)
    lookup = color_lookup(palette)
    stride = (width + 7) // 8 * 8
    transparent = palette[3]
    indices = bytearray([transparent]) * (stride * height)
    pixels = rendered.load()
    for y in range(height):
        for x in range(width):
            red, green, blue, alpha = pixels[x, y]
            gray = (red + green + blue + 1) // 3
            indices[y * stride + x] = lookup[gray << 8 | alpha]
    packed = bytes((indices[index] << 4 | indices[index + 1] for index in range(0, len(indices), 2)))
    assert any((index in (1, 2, 3) for index in indices)) and any((index >= 14 for index in indices)), (char, set(indices))
    return (width, height, packed)

def strings(blob):
    import struct
    for p in range(0, len(blob) - 16, 4):
        kind, words, one, size = struct.unpack_from('<4I', blob, p)
        if kind or one != 1 or size != words * 4 or (not 4 <= size <= 131072) or (p + 16 + size > len(blob)):
            continue
        chunk = blob[p + 16:p + 16 + size]
        n = chunk.find(0)
        if n < 0 or any(chunk[n:]):
            continue
        try:
            value = chunk[:n].decode('cp932')
        except UnicodeError:
            continue
        if value and len(chunk) == n + 4 & ~3:
            yield value

def required_sets(work):
    required = set()
    retained = set()
    for line in (work / 'aligned_rows.jsonl').open(encoding='utf-8'):
        r = json.loads(line)
        if r.get('translation'):
            required.update((c for c in r['translation'] if ord(c) >= 32))
    for p in (work / 'scripts').glob('*'):
        for value in strings(p.read_bytes()):
            retained.update((c for c in value if ord(c) >= 32))
    return (required, retained)

def build(work, font_path):
    required, retained = required_sets(work)
    raw = (work / 'fonts/msgfont.ffu').read_bytes()
    font = read_uf(raw)
    native_widths = [width for width, _, _ in font.glyphs]
    for line in (work / 'name_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        required.update((c for c in row['translation'] if ord(c) >= 32))
    width_only = set('ラン') - required
    assert write_uf(font) == raw and 33673 in font.mapping and (12521 not in font.mapping)
    assert len(font.glyphs) == 7110 and all((h == 76 for _, h, _ in font.glyphs))
    with TTFont(font_path) as ft:
        cmap = ft.getBestCmap()
    assert all((ord(c) in cmap for c in required)), ''.join((c for c in required if ord(c) not in cmap))
    encoding = {}
    reserved = set()
    rendered = {}
    extra = []
    available = {}
    for c in sorted(required | retained | width_only):
        try:
            code = c.encode('cp932')
        except UnicodeError:
            code = b''
        index = font.mapping.get(int.from_bytes(code, 'big')) if code else None
        if index is None:
            if c in required:
                extra.append(c)
        else:
            reserved.add(index)
            encoding[c] = code
            if c in required:
                rendered.setdefault(index, c)
    for number, index in font.mapping.items():
        if index in reserved or number < 33088:
            continue
        code = number.to_bytes(2, 'big')
        try:
            c = code.decode('cp932')
        except UnicodeError:
            continue
        if len(c) != 1:
            continue
        available.setdefault(index, (code, c))
    assert len(available) >= len(extra), (len(available), len(extra))
    extension = []
    for c, (index, (code, old)) in zip(extra, sorted(available.items(), reverse=True)):
        encoding[c] = code
        rendered[index] = c
        extension.append({'char': c, 'code': code.hex(), 'index': index, 'previous': old})
    assert set(required | width_only) <= set(encoding)
    face = ImageFont.truetype(str(font_path), 64)
    for index, c in rendered.items():
        if not c.isspace():
            font.glyphs[index] = outlined_glyph(face, c, 76, 62, OUTLINE_WIDTH, font.prefix, font.glyphs[index][0])
    data = write_uf(font)
    check = read_uf(data)
    assert write_uf(check) == data
    for item in extension:
        i = item['index']
        c = item['char']
        assert check.glyphs[i] == outlined_glyph(face, c, 76, 62, OUTLINE_WIDTH, check.prefix, font.glyphs[i][0])
    assert all((check.glyphs[index][0] == native_widths[index] for index in rendered))
    assert check.mapping == font.mapping
    out = work / 'font_ready'
    out.mkdir(exist_ok=True)
    (out / 'msgfont.ffu').write_bytes(data)
    system_raw = (work / 'fonts/sysfont.ffu').read_bytes()
    system_font = read_uf(system_raw)
    assert write_uf(system_font) == system_raw and all((height == 45 for _, height, _ in system_font.glyphs))
    system_widths = [width for width, _, _ in system_font.glyphs]
    system_face = ImageFont.truetype(str(font_path), 40)
    system_extension = []
    for char in sorted(required):
        code = encoding[char]
        index = system_font.mapping.get(int.from_bytes(code, 'big'))
        if index is None:
            message_index = font.mapping[int.from_bytes(code, 'big')]
            width = max(1, round(font.glyphs[message_index][0] * 31 / 64))
            index = len(system_font.glyphs)
            system_font.mapping[int.from_bytes(code, 'big')] = index
            system_font.glyphs.append((width, 45, b'\x00' * ((width + 7) // 8 * 4 * 45)))
            system_extension.append({'char': char, 'code': code.hex(), 'index': index, 'width': width})
        if not char.isspace():
            system_font.glyphs[index] = glyph(system_face, char, 45, 37, palette=system_font.prefix, advance_width=system_font.glyphs[index][0])
    system_data = write_uf(system_font)
    system_check = read_uf(system_data)
    assert write_uf(system_check) == system_data
    assert all((system_check.mapping[code] == index for code, index in read_uf(system_raw).mapping.items()))
    assert all((system_check.glyphs[index][0] == width for index, width in enumerate(system_widths)))
    (out / 'sysfont.ffu').write_bytes(system_data)
    system_sha = hashlib.sha256(system_data).hexdigest()
    receipt = {'required': len(required), 'reserved': len(reserved), 'wenkai_glyphs': len(rendered), 'extension': extension, 'encoding': {c: b.hex() for c, b in encoding.items()}, 'font_sha256': hashlib.sha256(data).hexdigest(), 'original_sha256': hashlib.sha256(raw).hexdigest(), 'black_outline_width_pixels': OUTLINE_WIDTH, 'fill_stroke_width_pixels': 0, 'width_only_characters': sorted(width_only), 'advance_width_policy': 'preserve each original FFU glyph width', 'advance_widths_preserved': True, 'sysfont_sha256': system_sha, 'sysfont_original_sha256': hashlib.sha256(system_raw).hexdigest(), 'sysfont_required_glyphs': len(required), 'sysfont_height': 45, 'sysfont_font_size': 40, 'sysfont_baseline': 37, 'sysfont_advance_widths_preserved': True, 'sysfont_extension': system_extension, 'runtime_tested': False}
    (out / 'proof.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Senjou FFU glyph readback PASS', {'required': len(required), 'extended': len(extension), 'reserved': len(reserved), 'wenkai_glyphs': len(rendered)}, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--font', type=Path, default=Path(__file__).resolve().parents[1] / 'resources/fonts/LXGWWenKai-Regular.ttf')
    a = p.parse_args()
    build(a.work, a.font)
