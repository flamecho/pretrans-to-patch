"""Strict reader/writer for this title's indexed, swizzled GIM bitmaps.

The writer preserves every original byte other than explicitly changed index
pixels. Palette/header/stride/padding/metadata remain byte-identical.
"""
from pathlib import Path
import struct
import numpy as np
from PIL import Image

class GIM:

    def __init__(self, path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        assert self.data[:12] == b'MIG.00.1PSP\x00'
        blocks = {}
        at = 16
        while at + 16 <= len(self.data):
            kind, reserved, size, next_offset, data_offset = struct.unpack_from('<HHIII', self.data, at)
            assert reserved == 0 and size >= 16 and (at + size <= len(self.data))
            if kind in (4, 5):
                assert kind not in blocks
                blocks[kind] = (at, size, at + data_offset)
            assert next_offset >= 16
            at += next_offset
        assert at == len(self.data)
        self.image_block, self.palette_block = (blocks[4], blocks.get(5))
        self.fmt, self.order, self.width, self.height, self.bpp, self.pitch_align, self.height_align, _ = struct.unpack_from('<8H', self.data, self.image_block[2] + 4)
        assert self.fmt in (4, 5) and self.bpp == (4 if self.fmt == 4 else 8)
        assert self.order in (0, 1) and self.palette_block
        self.stride = ((self.width * self.bpp + 7) // 8 + self.pitch_align - 1) // self.pitch_align * self.pitch_align
        self.rows = (self.height + self.height_align - 1) // self.height_align * self.height_align
        self.pixel_start = self.image_block[2] + struct.unpack_from('<I', self.data, self.image_block[2] + 28)[0]
        self.pixel_size = self.stride * self.rows
        assert self.pixel_start + self.pixel_size == self.image_block[0] + self.image_block[1]
        packed = np.frombuffer(self.data[self.pixel_start:self.pixel_start + self.pixel_size], dtype=np.uint8)
        if self.order:
            assert self.stride % 16 == 0 and self.rows % 8 == 0
            self.linear = packed.reshape(self.rows // 8, self.stride // 16, 8, 16).transpose(0, 2, 1, 3).reshape(self.rows, self.stride).copy()
        else:
            self.linear = packed.reshape(self.rows, self.stride).copy()
        if self.bpp == 8:
            self.indices = self.linear[:self.height, :self.width].copy()
        else:
            values = np.stack([self.linear & 15, self.linear >> 4], axis=-1).reshape(self.rows, self.stride * 2)
            self.indices = values[:self.height, :self.width].copy()
        pal_at = self.palette_block[2]
        self.palette_format, _, self.palette_count = struct.unpack_from('<3H', self.data, pal_at + 4)
        self.palette_start = pal_at + struct.unpack_from('<I', self.data, pal_at + 28)[0]
        if self.palette_format == 3:
            self.palette = np.frombuffer(self.data, dtype=np.uint8, count=self.palette_count * 4, offset=self.palette_start).reshape(-1, 4).copy()
        else:
            assert self.palette_format in (0, 1, 2)
            values = np.frombuffer(self.data, dtype='<u2', count=self.palette_count, offset=self.palette_start)
            if self.palette_format == 2:
                self.palette = np.stack([(values >> shift & 15) * 17 for shift in (0, 4, 8, 12)], axis=-1).astype(np.uint8)
            elif self.palette_format == 1:
                self.palette = np.stack([(values & 31) * 255 // 31, (values >> 5 & 31) * 255 // 31, (values >> 10 & 31) * 255 // 31, (values >> 15) * 255], axis=-1).astype(np.uint8)
            else:
                self.palette = np.stack([(values & 31) * 255 // 31, (values >> 5 & 63) * 255 // 63, (values >> 11 & 31) * 255 // 31, np.full_like(values, 255)], axis=-1).astype(np.uint8)
        assert self.indices.max() < len(self.palette)
        self.image = Image.fromarray(self.palette[self.indices], 'RGBA')

    def encode_indices(self, indices):
        assert indices.shape == self.indices.shape and int(indices.max()) < self.palette_count
        linear = self.linear.copy()
        if self.bpp == 8:
            linear[:self.height, :self.width] = indices
        else:
            for x in range(self.width):
                if x % 2:
                    linear[:self.height, x // 2] = linear[:self.height, x // 2] & 15 | indices[:, x] << 4
                else:
                    linear[:self.height, x // 2] = linear[:self.height, x // 2] & 240 | indices[:, x]
        if self.order:
            packed = linear.reshape(self.rows // 8, 8, self.stride // 16, 16).transpose(0, 2, 1, 3).tobytes()
        else:
            packed = linear.tobytes()
        out = bytearray(self.data)
        out[self.pixel_start:self.pixel_start + self.pixel_size] = packed
        return bytes(out)

    def quantize_changed(self, image, changed):
        rgba = np.asarray(image.convert('RGBA'), dtype=np.float32)
        palette = self.palette.astype(np.float32)
        rgba[..., :3] *= rgba[..., 3:4] / 255
        palette[:, :3] *= palette[:, 3:4] / 255
        wanted = rgba[changed]
        result = self.indices.copy()
        chunks = []
        for at in range(0, len(wanted), 4096):
            distance = (wanted[at:at + 4096, None, :] - palette[None, :, :]) ** 2
            distance[..., 3] *= 1.5
            chunks.append(distance.sum(axis=2).argmin(axis=1).astype(np.uint8))
        if chunks:
            result[changed] = np.concatenate(chunks)
        assert np.array_equal(result[~changed], self.indices[~changed])
        return self.encode_indices(result)
