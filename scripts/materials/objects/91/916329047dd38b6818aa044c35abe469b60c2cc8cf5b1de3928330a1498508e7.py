"""Rebuild a matched LucaSystem Switch font info/CZ2 pair and verify its glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from bisect import bisect_left
import ctypes
from functools import lru_cache
import json
from pathlib import Path
import struct
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from audit_yamiiro import pak, u16, u32
FAST = None

def load_codec(dll):
    global FAST
    lib = ctypes.CDLL(str(dll.resolve()))
    for name in ('encode', 'decode'):
        fn = getattr(lib, 'cz2_' + name)
        fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
        fn.restype = ctypes.c_size_t if name == 'encode' else ctypes.c_int
    FAST = lib

def member(path, name):
    raw = path.read_bytes()
    directory = pak(raw)
    pos, size = directory['entries'][directory['names'].index(name)]
    return raw[pos:pos + size]

def read_lzw(payload, size):
    al = [bytes([i]) for i in range(256)] + [b'']
    last = None
    out = bytearray()
    stream = 0
    bits = 0
    pos = 0
    while len(out) < size:
        while bits < 19 and pos < len(payload):
            stream |= payload[pos] << bits
            pos += 1
            bits += 8
        used = 19 if stream & 1 else 16
        assert used <= bits, (used, bits, len(out), size)
        code = stream >> 1 & (1 << used - 1) - 1
        stream >>= used
        bits -= used
        if code < len(al):
            text = al[code]
            assert text
        else:
            assert code == len(al) and last, code
            text = last + last[:1]
        out.extend(text)
        if last is not None:
            al.append(last + text[:1])
        last = text
    assert len(out) == size and bits < 8 and (pos == len(payload))
    return bytes(out)

def write_lzw(raw):
    assert raw
    chart = {}
    idx = 257
    word = raw[0]
    out = bytearray()
    state = 0
    bits = 0

    def write(code):
        nonlocal state, bits
        state |= (code << 1 | int(code > 32767)) << bits
        bits += 19 if code > 32767 else 16
        while bits >= 8:
            out.append(state & 255)
            state >>= 8
            bits -= 8
    for char in raw[1:]:
        key = word * 256 + char
        n = chart.get(key)
        if n is None:
            write(word)
            chart[key] = idx
            idx += 1
            word = char
        else:
            word = n
    write(word)
    if bits:
        out.append(state & 255)
    assert idx < 262144
    return bytes(out)

def read_cz(raw):
    assert raw[:4] == b'CZ2\x00' and raw[12] == 8
    prefix = u32(raw, 4) + 1024
    w, h = struct.unpack_from('<HH', raw, 8)
    count = u32(raw, prefix)
    p = prefix + 4 + count * 8
    sizes = []
    out = bytearray()
    for packed, n in struct.iter_unpack('<II', raw[prefix + 4:p]):
        assert p + packed <= len(raw)
        compressed = raw[p:p + packed]
        if FAST:
            buf = ctypes.create_string_buffer(n)
            assert FAST.cz2_decode(compressed, packed, buf, n), (packed, n)
            out.extend(buf.raw)
        else:
            out.extend(read_lzw(compressed, n))
        sizes.append(n)
        p += packed
    assert p == len(raw) and len(out) == w * h
    return (raw[:prefix], Image.frombytes('L', (w, h), bytes(out)), sizes)

def write_cz(prefix, image, sizes):
    w, h = image.size
    head = bytearray(prefix)
    struct.pack_into('<HH', head, 8, w, h)
    raw = image.tobytes()
    p = 0
    cooked = []
    meta = []

    def block(n):
        nonlocal p
        part = raw[p:p + n]
        if FAST:
            buf = ctypes.create_string_buffer(n * 3)
            used = FAST.cz2_encode(part, n, buf, len(buf))
            assert used
            payload = buf.raw[:used]
        else:
            payload = write_lzw(part)
        p += n
        cooked.append(payload)
        meta.append((len(payload), n))
    for amount in sizes:
        while amount:
            take = min(amount, 220000)
            block(take)
            amount -= take
    while p < len(raw):
        block(min(220000, len(raw) - p))
    return bytes(head) + struct.pack('<I', len(meta)) + b''.join((struct.pack('<II', *pair) for pair in meta)) + b''.join(cooked)

def read_info(raw):
    size, cell, count = struct.unpack_from('<HHH', raw)
    shape = 8 if count == 100 else 6
    if shape == 8:
        count = u16(raw, 6)
    p = shape + count * 3
    indexes = list(struct.unpack_from('<65536H', raw, p))
    metrics = bytearray(raw[p + 131072:])
    draw = bytearray(raw[shape:p])
    assert len(metrics) == 131072 and max(indexes) < count
    return (size, cell, count, shape, draw, indexes, metrics)

@lru_cache(maxsize=6400)
def glyph(font, char, cell):
    bounds = font.getbbox(char, anchor='ls')
    x, top, r, b = bounds
    tile = Image.new('L', (cell, cell))
    canvas = ImageDraw.Draw(tile)
    canvas.text((-x, -top), char, font=font, fill=255, anchor='ls')
    alpha = tile.getextrema()
    assert alpha[1] or char.isspace(), char
    a = round(font.getlength(char))
    assert 0 < a < 256
    y = top + font.size
    assert 0 <= y < 256, (char, font.size, top)
    return (tile, bytes((x % 256, a, y)), a)

@lru_cache(maxsize=16)
def load_font(path, size):
    return ImageFont.truetype(str(path), size)

def rebuild_info_and_font(info_raw, cz_raw, required, font_path):
    size, cell, count, shape, draw, indexes, metrics = read_info(info_raw)
    prefix, image, chunks = read_cz(cz_raw)
    added = sorted((c for c in required if ord(c) != 32 and (not indexes[ord(c)])))
    new_count = count + len(added)
    w, h = image.size
    assert w >= 100 * cell and h >= count // 100 * cell
    must_h = (new_count + 99) // 100 * cell + 2
    if must_h > h:
        enlarged = Image.new('L', (w, must_h + 1 & ~1))
        enlarged.paste(image, (0, 0))
        image = enlarged
    start = len(prefix) - 1024
    alpha = [prefix[start + 4 * i + 3] for i in range(256)]
    assert alpha == sorted(alpha) and alpha[0] == 0 and (alpha[-1] == 255)
    lut = []
    for value in range(256):
        right = min(bisect_left(alpha, value), 255)
        left = max(0, right - 1)
        lut.append(left if value - alpha[left] < alpha[right] - value else right)
    font = load_font(font_path, size)
    for i, c in enumerate(added, count):
        indexes[ord(c)] = i
        draw.extend(b'\x00' * 3)
    touched = {}
    for c in sorted(required):
        if c.isspace():
            continue
        i = indexes[ord(c)]
        assert i not in touched, (c, touched.get(i))
        glyph_tile, d, advance = glyph(font, c, cell)
        tile = glyph_tile.point(lut)
        x = i % 100 * cell
        y = i // 100 * cell
        assert x + cell <= image.width and y + cell <= image.height
        image.paste(tile, (x, y))
        draw[i * 3:i * 3 + 3] = d
        metrics[ord(c) * 2 + 1] = advance
        touched[i] = (c, tile.tobytes())
    header = bytearray(info_raw[:shape])
    struct.pack_into('<H', header, shape - 2, new_count)
    packed_info = bytes(header) + bytes(draw) + struct.pack('<65536H', *indexes) + bytes(metrics)
    packed_image = write_cz(prefix, image, chunks)
    _, actual_image, _ = read_cz(packed_image)
    assert actual_image.tobytes() == image.tobytes()
    assert read_info(packed_info)[5] == indexes
    for i, (_, tile) in touched.items():
        x = i % 100 * cell
        y = i // 100 * cell
        assert actual_image.crop((x, y, x + cell, y + cell)).tobytes() == tile
    return (packed_info, packed_image, {'font_size': size, 'cell': cell, 'old': count, 'new': new_count, 'added': len(added), 'rendered': len(touched), 'dimensions': list(image.size)})

def required_chars(work):
    full = work / 'script_ready/required_glyphs.txt'
    if full.exists():
        return set(full.read_text('utf-8'))
    translations = json.loads((work / 'text_positions.json').read_text('utf-8'))
    need = set()
    for field in ('segments', 'pages', 'choices'):
        for row in translations[field]:
            values = row.get('translations') or [row['translation']]
            for value in values:
                if value:
                    need.update((c for c in value if ord(c) >= 32))
    need.discard('\u200b')
    return need

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--font', type=Path, default=Path(__file__).resolve().parents[1] / 'resources/fonts/LXGWWenKai-Regular.ttf')
    p.add_argument('--codec', type=Path)
    p.add_argument('--all', action='store_true')
    a = p.parse_args()
    root = a.work / 'resources/font_switch_1920'
    required = required_chars(a.work)
    with TTFont(a.font) as f:
        cmap = f.getBestCmap()
    assert all((32 <= ord(c) < 65536 and ord(c) in cmap for c in required))
    info = member(root / 'FONT__INFO.PAK', 'info16')
    cz = member(root / 'FONT_GOTHIC1.PAK', 'ゴシック16')
    if a.codec:
        demo = read_cz(cz)[1].tobytes()
        sample = demo[9000:229000]
        expected = write_lzw(sample)
        load_codec(a.codec)
        assert read_cz(cz)[1].tobytes() == demo
        dst = ctypes.create_string_buffer(len(sample) * 3)
        n = FAST.cz2_encode(sample, len(sample), dst, len(dst))
        assert dst.raw[:n] == expected
    if a.all:
        build_all(a.work, root, required, a.font)
        return
    rebuilt_info, rebuilt_cz, result = rebuild_info_and_font(info, cz, required, a.font)
    out = a.work / 'font_candidate'
    out.mkdir(exist_ok=True)
    (out / 'info16').write_bytes(rebuilt_info)
    (out / 'gothic16.cz2').write_bytes(rebuilt_cz)
    (out / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('CZ2 glyph candidate verified', result, flush=True)

def build_all(work, root, required, font):
    from yamiiro_repack_proof import repack
    import hashlib
    assets = {path.name: path.read_bytes() for path in sorted(root.glob('*.PAK'))}
    parsed = {k: pak(v) for k, v in assets.items()}
    default = 'FONT__INFO.PAK'
    common = parsed[default]
    replacements = {k: {} for k in assets}
    summary = {}
    for idx, name in enumerate(common['names']):
        suffix = name.removeprefix('info')
        start, length = common['entries'][idx]
        source = assets[default][start:start + length]
        metadata = None
        for path, native in assets.items():
            if path == default:
                continue
            d = parsed[path]
            assert len(d['names']) == len(common['names'])
            font_name = d['names'][idx]
            assert font_name.endswith(suffix), (name, font_name)
            p, n = d['entries'][idx]
            new_info, cz, details = rebuild_info_and_font(source, native[p:p + n], required, font)
            if metadata is None:
                metadata = new_info
            else:
                assert metadata == new_info
            replacements[path][font_name] = cz
            summary[path + '/' + font_name] = details
        replacements[default][name] = metadata
        print('All five font faces verified at size', suffix, flush=True)
    out = work / 'fonts_ready'
    out.mkdir(exist_ok=True)
    hashes = {}
    for name, raw in assets.items():
        data = repack(raw, replacements[name])
        (out / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    assert len(summary) == 65 and len(hashes) == 6
    (out / 'proof.json').write_text(json.dumps({'atlases': summary, 'pak_sha256': hashes, 'required_characters': len(required)}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Full CZ2 fonts verified', len(summary), len(hashes), flush=True)
if __name__ == '__main__':
    main()
