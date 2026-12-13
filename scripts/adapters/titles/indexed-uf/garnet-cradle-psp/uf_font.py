"""Title-specific embedded CP932 UF codec, proved against Garnet's MIPS reader.

This is NOT the later UTF-8 UF format with an in-file palette. All rendering
colors below are supplied by this executable's original palette constructor.
"""
import hashlib
import struct

class Font:

    def __init__(self, data):
        self.data = bytes(data)
        if not self.data[:2] == b'UF':
            raise ValueError('Unsupported or malformed source structure')
        self.nr, self.count = struct.unpack_from('<HI', self.data, 2)
        self.end, self.ranges, self.table, self.pixels = struct.unpack_from('<4I', self.data, 16)
        if not self.data[8:16] == bytes.fromhex('0313190100061800'):
            raise ValueError('Unsupported or malformed source structure')
        if not self.end == len(self.data):
            raise ValueError('Unsupported or malformed source structure')
        if not self.ranges == 32:
            raise ValueError('Unsupported or malformed source structure')
        if not self.table == self.ranges + self.nr * 12:
            raise ValueError('Unsupported or malformed source structure')
        if not self.pixels == self.table + self.count * 8:
            raise ValueError('Unsupported or malformed source structure')
        self.mapping = {}
        for i in range(self.nr):
            a, b, first = struct.unpack_from('<3I', self.data, self.ranges + i * 12)
            if not (0 <= a < b <= 65536 and first + b - a <= self.count):
                raise ValueError('Unsupported or malformed source structure')
            for key in range(a, b):
                if not key not in self.mapping:
                    raise ValueError('Unsupported or malformed source structure')
                self.mapping[key] = first + key - a
        if not len(self.mapping) == self.count:
            raise ValueError('Unsupported or malformed source structure')
        if not set(self.mapping.values()) == set(range(self.count)):
            raise ValueError('Unsupported or malformed source structure')
        cursor = 0
        for i in range(self.count):
            width, height, length, off = self.record(i)
            if not (height == 25 and 0 < width <= 19):
                raise ValueError('Unsupported or malformed source structure')
            if not length == (width + 7) // 8 * 4 * height:
                raise ValueError('Unsupported or malformed source structure')
            if not off == cursor:
                raise ValueError('Unsupported or malformed source structure')
            cursor += length
        if not self.pixels + cursor == self.end:
            raise ValueError('Unsupported or malformed source structure')

    def record(self, index):
        return struct.unpack_from('<BBHI', self.data, self.table + index * 8)

    def index(self, character):
        return self.mapping[int.from_bytes(character.encode('cp932'), 'big')]

    def indices(self, character):
        width, height, length, off = self.record(self.index(character))
        raw = self.data[self.pixels + off:self.pixels + off + length]
        stride = length // height
        return [[raw[y * stride + x // 2] >> (4 if x % 2 == 0 else 0) & 15 for x in range(width)] for y in range(height)]

    def image(self, character, palette):
        from PIL import Image
        indices = self.indices(character)
        out = Image.new('RGBA', (len(indices[0]), len(indices)))
        out.putdata([palette[i] for row in indices for i in row])
        return out

    def replace_sample(self, replacements):
        out = bytearray(self.data)
        for char, raw in replacements.items():
            width, height, length, off = self.record(self.index(char))
            if not len(raw) == length:
                raise ValueError('Unsupported or malformed source structure')
            out[self.pixels + off:self.pixels + off + length] = raw
        return bytes(out)

    def fingerprint(self, char):
        index = self.index(char)
        width, height, length, off = self.record(index)
        raw = self.data[self.pixels + off:self.pixels + off + length]
        return dict(index=index, width=width, height=height, bytes=length, pixel_sha256=hashlib.sha256(raw).hexdigest())

def palette_from_pair(pair):
    if not len(pair) == 8:
        raise ValueError('Unsupported or malformed source structure')
    fill = tuple(pair[:3]) + (min(255, 2 * pair[3]),)
    edge = tuple(pair[4:7]) + (min(255, 2 * pair[7]),)
    return [(0, 0, 0, 0), edge[:3] + (0,), edge[:3] + (edge[3] >> 2,), edge, edge] + [tuple(((fill[k] * j + edge[k] * (11 - j)) // 11 for k in range(4))) for j in range(1, 12)]

def bake(char, font_path, width, height, palette, *, size=16, baseline=22, outline=1.25, sample_scale=16, core_saturation=1.0, fill_gamma=1.0, minimum_fill_index=0):
    """Natural advance anchoring, common baseline, separate rounded masks."""
    from PIL import Image, ImageDraw, ImageFont
    if not (0 < core_saturation <= 1 and fill_gamma > 0):
        raise ValueError('Unsupported or malformed source structure')
    if not 0 <= minimum_fill_index <= 15:
        raise ValueError('Unsupported or malformed source structure')
    scale = sample_scale
    pad = 5
    face = ImageFont.truetype(str(font_path), round(size * scale))
    advance = face.getlength(char) / scale
    x = pad + (width - advance) / 2
    y = pad + baseline
    shape = ((width + 2 * pad) * scale, (height + 2 * pad) * scale)
    fill = Image.new('L', shape)
    edge = Image.new('L', shape)
    ImageDraw.Draw(fill).text((round(x * scale), round(y * scale)), char, font=face, anchor='ls', fill=255)
    ImageDraw.Draw(edge).text((round(x * scale), round(y * scale)), char, font=face, anchor='ls', fill=255, stroke_width=round(outline * scale), stroke_fill=255)
    fill = fill.resize((width + 2 * pad, height + 2 * pad), Image.Resampling.LANCZOS)
    edge = edge.resize((width + 2 * pad, height + 2 * pad), Image.Resampling.LANCZOS)
    intended = []
    for y in range(height + 2 * pad):
        for x in range(width + 2 * pad):
            coverage = fill.getpixel((x, y)) / 255
            coverage = min(1.0, coverage / core_saturation) ** fill_gamma
            outer = edge.getpixel((x, y)) / 255
            alpha = coverage + max(0, outer - coverage) * palette[3][3] / 255
            lum = coverage
            costs = [sum(((lum - p[k] / 255 * p[3] / 255) ** 2 for k in range(3))) / 3 + (alpha - p[3] / 255) ** 2 for p in palette]
            allowed = [i for i in range(16) if i < 5 or i >= minimum_fill_index]
            chosen = min(allowed, key=lambda i: costs[i])
            if not (pad <= x < width + pad and pad <= y < height + pad):
                if not palette[chosen][3] == 0:
                    raise ValueError((char, 'clipped', x - pad, y - pad, chosen))
            else:
                intended.append(chosen)
    if not any((palette[i][3] for i in intended)):
        raise ValueError(char)
    stride = (width + 7) // 8 * 4
    output = bytearray(stride * height)
    for y in range(height):
        for x in range(width):
            output[y * stride + x // 2] |= intended[y * width + x] << (4 if x % 2 == 0 else 0)
    return bytes(output)
