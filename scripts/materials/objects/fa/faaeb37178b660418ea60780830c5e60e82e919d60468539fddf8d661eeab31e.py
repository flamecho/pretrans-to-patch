"""Strict reader for this title's FFNT 4.1 / BNTX BC4 array fonts.

Format research: Switch-Toolbox BXFNT and AboodXD BNTX-Extractor,
cached with their licenses under intake/format_sources. This implementation
is title-scoped; no claim to support arbitrary Nintendo fonts.
"""
import _ptp_source_config_f19fb60a64 as _ptp_config
import hashlib
import json
import struct
from pathlib import Path
import numpy as np
import texture2ddecoder
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parents[1]

def u16(data, off):
    return struct.unpack_from('<H', data, off)[0]

def u32(data, off):
    return struct.unpack_from('<I', data, off)[0]

def u64(data, off):
    return struct.unpack_from('<Q', data, off)[0]

class NativeFont:

    def __init__(self, data):
        self.data = data
        assert data[:4] == b'FFNT' and data[4:6] == b'\xff\xfe'
        assert u16(data, 6) == 20 and u32(data, 8) == 67174400
        assert u32(data, 12) == len(data)
        self.blocks = []
        pos = 20
        while pos < len(data):
            sig, size = (data[pos:pos + 4], u32(data, pos + 4))
            assert size >= 8 and pos + size <= len(data)
            self.blocks.append((sig.decode('ascii'), pos, size))
            pos += size
        assert pos == len(data) and len(self.blocks) == u16(data, 16)
        assert self.blocks[0][0] == 'FINF' and self.blocks[0][2] == 32
        f = self.blocks[0][1]
        self.height, self.width, self.ascent = struct.unpack_from('3B', data, f + 9)
        self.line_feed, self.alter = struct.unpack_from('2H', data, f + 12)
        assert data[f + 19] == 1
        tglp, cwdh, cmap = (u32(data, f + off) - 8 for off in (20, 24, 28))
        assert data[tglp:tglp + 4] == b'TGLP'
        self.cell_w, self.cell_h, self.sheets, self.max_width = struct.unpack_from('4B', data, tglp + 8)
        self.sheet_size = u32(data, tglp + 12)
        self.baseline, self.format, self.cols, self.rows, self.sheet_w, self.sheet_h = struct.unpack_from('6H', data, tglp + 16)
        self.bntx_off = u32(data, tglp + 28)
        self.metrics = {}
        seen = set()
        while cwdh >= 0:
            assert cwdh not in seen and data[cwdh:cwdh + 4] == b'CWDH'
            seen.add(cwdh)
            first, last = struct.unpack_from('2H', data, cwdh + 8)
            for i in range(first, last + 1):
                assert i not in self.metrics
                self.metrics[i] = struct.unpack_from('<bBB', data, cwdh + 16 + (i - first) * 3)
            cwdh = u32(data, cwdh + 12) - 8
        self.cmap = {}
        seen = set()
        while cmap >= 0:
            assert cmap not in seen and data[cmap:cmap + 4] == b'CMAP'
            seen.add(cmap)
            start, end, method, pad, nxt = struct.unpack_from('<IIHHI', data, cmap + 8)
            assert start <= end and pad == 0
            if method == 0:
                base = u16(data, cmap + 24)
                pairs = [(c, base + c - start) for c in range(start, end + 1)]
            elif method == 1:
                pairs = [(c, u16(data, cmap + 24 + (c - start) * 2)) for c in range(start, end + 1)]
            elif method == 2:
                count = u16(data, cmap + 24)
                assert u16(data, cmap + 26) == 0
                pairs = [struct.unpack_from('<IH', data, cmap + 28 + i * 8) for i in range(count)]
            else:
                raise ValueError(f'Unsupported CMAP method {method}')
            for code, index in pairs:
                if index == 65535:
                    continue
                assert start <= code <= end and index in self.metrics and (chr(code) not in self.cmap)
                self.cmap[chr(code)] = index
            cmap = nxt - 8
        bntx_size = u32(data, self.bntx_off + 28)
        assert bntx_size // self.sheets == self.sheet_size
        assert self.bntx_off + bntx_size == tglp + u32(data, tglp + 4)
        self.bntx = data[self.bntx_off:self.bntx_off + bntx_size]
        b = self.bntx
        assert b[:8] == b'BNTX\x00\x00\x00\x00' and b[12:14] == b'\xff\xfe'
        assert len(b) == u32(b, 28) and b[32:36] == b'NX  ' and (u32(b, 36) == 1)
        table = u64(b, 40)
        self.brti = p = u64(b, table)
        assert b[p:p + 4] == b'BRTI'
        self.tile, self.dimension, flags, swizzle, self.mips = struct.unpack_from('<BBHHH', b, p + 16)
        self.tex_format = u32(b, p + 28)
        self.tex_w, self.tex_h, self.depth, self.arrays, self.block_log2 = struct.unpack_from('<5I', b, p + 36)
        self.image_size, self.align, self.comp_sel, self.tex_type = struct.unpack_from('<4I', b, p + 80)
        self.ptrs = u64(b, p + 112)
        self.pixel_off = u64(b, self.ptrs)
        assert (self.tex_format, self.tile, self.mips, self.depth) == (7425, 1, 1, 1)
        assert self.tex_w == self.sheet_w and self.tex_h == self.sheet_h and (self.arrays == self.sheets)
        assert self.comp_sel == 33620225
        self.layer_size = self.image_size // self.arrays
        assert self.layer_size * self.arrays == self.image_size
        assert self.pixel_off + self.image_size <= len(b)
        assert (self.cell_w + 1) * self.cols + 1 <= self.sheet_w
        assert (self.cell_h + 1) * self.rows + 1 <= self.sheet_h
        assert max(self.metrics) < self.cols * self.rows * self.sheets
        self.offsets = self.block_addresses()
        assert self.offsets.max() + 8 <= self.layer_size
        self.decoded = {}

    def block_addresses(self):
        bw, bh = ((self.tex_w + 3) // 4, (self.tex_h + 3) // 4)
        y, x = np.mgrid[:bh, :bw]
        xb = x.astype(np.int64) * 8
        block_height = 1 << self.block_log2
        width_gobs = (bw * 8 + 63) // 64
        return y // (8 * block_height) * 512 * block_height * width_gobs + xb // 64 * 512 * block_height + y % (8 * block_height) // 8 * 512 + xb % 64 // 32 * 256 + y % 8 // 2 * 64 + xb % 32 // 16 * 32 + y % 2 * 16 + xb % 16

    def linear_bc4(self, layer):
        off = self.pixel_off + layer * self.layer_size
        src = np.frombuffer(self.bntx[off:off + self.layer_size], dtype=np.uint8)
        return src[self.offsets[..., None] + np.arange(8)].tobytes()

    def sheet(self, layer):
        if layer not in self.decoded:
            raw = texture2ddecoder.decode_bc4(self.linear_bc4(layer), self.tex_w, self.tex_h)
            bgra = np.frombuffer(raw, np.uint8).reshape(self.tex_h, self.tex_w, 4)
            self.decoded[layer] = Image.fromarray(bgra[::-1, :, 2].copy())
        return self.decoded[layer]

    def glyph(self, char):
        index = self.cmap[char]
        sheet, slot = divmod(index, self.cols * self.rows)
        y, x = divmod(slot, self.cols)
        x = 1 + x * (self.cell_w + 1)
        y = 1 + y * (self.cell_h + 1)
        return self.sheet(sheet).crop((x, y, x + self.cell_w, y + self.cell_h))

    def summary(self):
        return {'sha256': hashlib.sha256(self.data).hexdigest(), 'bytes': len(self.data), 'width': self.width, 'height': self.height, 'ascent': self.ascent, 'line_feed': self.line_feed, 'baseline': self.baseline, 'cell': [self.cell_w, self.cell_h], 'grid': [self.cols, self.rows], 'sheets': self.sheets, 'texture': [self.tex_w, self.tex_h], 'bc4_block_height_log2': self.block_log2, 'comp_sel': hex(self.comp_sel), 'layer_size': self.layer_size, 'glyphs': len(self.metrics), 'mappings': len(self.cmap), 'blocks': self.blocks}

def main():
    out = WORK / 'analysis' / 'fonts'
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    for lang in ('jaJP', 'enUS'):
        path = WORK / f'original/effective/members/font.nxonnx32.{lang}.bea/font/main.bffnt'
        font = NativeFont(path.read_bytes())
        result[lang] = font.summary()
        (out / f'{lang}_cmap.json').write_text(json.dumps({c: {'index': i, 'metric': font.metrics[i]} for c, i in font.cmap.items()}, ensure_ascii=False, indent=2), encoding='utf-8')
        sample = '月夜物語心思人世界愛立花夏美綺龍千影雪之丞！？……0123456789Agjy'
        chars = [c for c in sample if c in font.cmap]
        image = Image.new('RGB', (10 * 80, (len(chars) + 9) // 10 * 104), '#fff9ef')
        draw = ImageDraw.Draw(image)
        label = ImageFont.truetype(_ptp_config.value('input_35b4ceeddf'), 13)
        for j, c in enumerate(chars):
            x, y = (j % 10 * 80, j // 10 * 104)
            im = font.glyph(c)
            image.paste((34, 30, 40), (x + 10, y + 6), im)
            draw.text((x + 5, y + 72), f'{c} {font.cmap[c]}', font=label, fill='black')
        image.save(out / f'{lang}_original_contact.png')
        font.sheet(0).save(out / f'{lang}_sheet0.png')
    (out / 'native_font_inventory.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({lang: {k: v for k, v in row.items() if k != 'blocks'} for lang, row in result.items()}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
