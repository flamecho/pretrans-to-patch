"""N2 full required repertoire with strict native tile and sample identity checks."""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import ast
import hashlib
import json
import struct
import sys
from native_font_check import W, Native, FONT_ADDR, CACHE, Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_CPU_MIPS32_24KF
from garnet_font import Font
from smooth_palette_v7 import smooth_palette, native_patch, ADDRESS
from raster_smooth_v7 import bake_smooth, GlyphClippingError
SOURCE = Path(_ptp_config.value('input_0cd2aa5e67'))
BUILD = W / 'build'
CACHE_DIR = W / 'n2_glyph_cache'
PARAMETERS = dict(size=16, baseline=22, outline=1.5, scale=64, core_saturation=0.55, fill_gamma=0.85, x_offset=0)

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def pack_indices(indices):
    h, w = (len(indices), len(indices[0]))
    stride = (w + 7) // 8 * 4
    raw = bytearray(stride * h)
    for y in range(h):
        for x in range(w):
            raw[y * stride + x // 2] |= indices[y][x] << (4 if x % 2 == 0 else 0)
    return bytes(raw)

class FullFont:

    def __init__(self, data, mapping):
        self.data = bytes(data)
        assert self.data[:2] == b'UF'
        self.nr, self.count = struct.unpack_from('<HI', self.data, 2)
        self.end, self.ranges, self.table, self.pixels = struct.unpack_from('<4I', self.data, 16)
        assert self.end == len(self.data)
        assert self.ranges == 32 and self.table == 32 + self.nr * 12
        assert self.pixels == self.table + self.count * 8
        self.mapping = {}
        for i in range(self.nr):
            a, b, first = struct.unpack_from('<3I', self.data, self.ranges + i * 12)
            assert 0 < a < b <= 65536 and first + b - a <= self.count
            for key in range(a, b):
                assert key not in self.mapping
                self.mapping[key] = first + key - a
        assert len(self.mapping) == self.count
        self.character_keys = {c: int(k) for c, k in mapping.items()}
        assert set(self.character_keys.values()) == set(self.mapping)
        for i in range(self.count):
            width, height, length, off = self.record(i)
            assert 0 < width <= 32 and 0 < height <= 36
            assert length == (width + 7) // 8 * 4 * height
            assert 0 <= off and self.pixels + off + length <= self.end

    def record(self, index):
        return struct.unpack_from('<BBHI', self.data, self.table + index * 8)

    def index(self, char):
        return self.mapping[self.character_keys[char]]

    def indices(self, char):
        width, height, length, off = self.record(self.index(char))
        raw = self.data[self.pixels + off:self.pixels + off + length]
        stride = length // height
        return [[raw[y * stride + x // 2] >> (4 if not x % 2 else 0) & 15 for x in range(width)] for y in range(height)]

    def encode(self, text):
        out = bytearray()
        for char in text:
            if char in '\r\n\t':
                out.extend(char.encode('ascii'))
            else:
                key = self.character_keys[char]
                out.extend(key.to_bytes(1 if key < 256 else 2, 'big'))
        return bytes(out)

    def decode(self, raw):
        inverse = {key: char for char, key in self.character_keys.items()}
        out = []
        i = 0
        while i < len(raw):
            first = raw[i]
            if first in (9, 10, 13):
                out.append(chr(first))
                i += 1
                continue
            key = first
            if first >= 128 and (not 161 <= first <= 223):
                assert i + 1 < len(raw)
                key = first << 8 | raw[i + 1]
                i += 1
            out.append(inverse[key])
            i += 1
        return ''.join(out)

class NativeFull(Native):

    def __init__(self, data, mapping):
        self.font = FullFont(data, mapping)
        self.uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        self.uc.ctl_set_cpu_model(UC_CPU_MIPS32_24KF)
        self.uc.mem_map(142606336, 12582912)
        self.uc.mem_map(166723584, 1048576)
        elf = (W / 'EBOOT.elf').read_bytes()
        self.uc.mem_write(142622720, elf[84:2325604])
        self.uc.mem_write(FONT_ADDR, data)
        old, new = native_patch()
        assert bytes(self.uc.mem_read(ADDRESS, len(old))) == old
        self.uc.mem_write(ADDRESS, new)

    def decoded_cache_indices(self, char):
        key = self.font.character_keys[char]
        self.call(142777140, key, 0)
        width, height, _, _ = self.font.record(self.font.index(char))
        raw = self.uc.mem_read(CACHE, 128 * height)
        return [[raw[y * 128 + x // 2] >> (0 if not x % 2 else 4) & 15 for x in range(width)] for y in range(height)]

def bake_one(job):
    char, width, palette = job
    stem = f'U{ord(char):06X}'
    data_path, json_path = (CACHE_DIR / (stem + '.bin'), CACHE_DIR / (stem + '.json'))
    if data_path.exists() and json_path.exists():
        metadata = json.loads(json_path.read_text(encoding='utf8'))
        raw = data_path.read_bytes()
        assert metadata['source_sha256'] == '068ef590265f6e11b67e69b2ea1acdffed7cf9983b1efca17a7a6efed1e26a9c'
        assert hashlib.sha256(raw).hexdigest() == metadata['sha256']
        return metadata
    if char.isspace():
        height = 25
        raw = bytes((width + 7) // 8 * 4 * height)
        proof = {'intentional_whitespace': True}
    else:
        height = 25
        attempts = []
        while True:
            try:
                raw, proof = bake_smooth(char, SOURCE, width, height, palette, **PARAMETERS)
                break
            except GlyphClippingError as exc:
                overflow = ast.literal_eval(str(exc).split(': ', 1)[1])
                attempts.append(dict(width=width, height=height, overflow=overflow))
                if any((y < 0 for _, y, _ in overflow)):
                    raise ValueError(('unresolved_top_overflow', char, overflow))
                if any((x < 0 or x >= width for x, _, _ in overflow)):
                    width += 2
                if any((y >= height for _, y, _ in overflow)):
                    height += 1
                assert width <= 32 and height <= 36, (char, width, height)
        proof['clipping_diagnostics_before_storage_extension'] = attempts
    data_path.write_bytes(raw)
    metadata = dict(char=char, width=width, height=height, bytes=len(raw), parameters=PARAMETERS, source_sha256='068ef590265f6e11b67e69b2ea1acdffed7cf9983b1efca17a7a6efed1e26a9c', sha256=hashlib.sha256(raw).hexdigest(), proof=proof)
    write_json(json_path, metadata)
    return metadata

def build():
    BUILD.mkdir(exist_ok=True)
    CACHE_DIR.mkdir(exist_ok=True)
    original = Font((W / 'font_original.uf').read_bytes())
    corpus = json.loads((W / 'translation/corpus_frozen.json').read_text(encoding='utf8'))
    ui = json.loads((W / 'translation/native_ui_frozen.json').read_text(encoding='utf8'))
    required = set(''.join((g['target'] for g in corpus if g['kind'] != 'legacy_internal_resource_false_positive')))
    required.update(''.join((g['target'] for g in ui if g['encoding'] != 'utf8')))
    import re
    required.update(''.join((tag for g in corpus for r in g['records'] for tag in re.findall('#[A-Za-z]+\\[[^\\]]*\\]', r['source']))))
    required -= set('\r\n\t')
    native_chars = {key: key.to_bytes(1 if key < 256 else 2, 'big').decode('cp932') for key in original.mapping}
    required.update((c for c in native_chars.values() if not '㐀' <= c <= '鿿'))
    approved = Font((W / 'font_samples_v7/N2_five_level_edge_sample.uf').read_bytes())
    preview_audit = json.loads((W.parents[1] / 'outputs/garnet_cradle_psp/字体重选与顺滑描边_核验_v7.json').read_text(encoding='utf8'))
    approved_chars = preview_audit['written_sample_characters']
    required.update(approved_chars)
    from fontTools.ttLib import TTFont
    face = TTFont(SOURCE)
    cmap = face.getBestCmap()
    assert not [c for c in required if ord(c) not in cmap or cmap[ord(c)] == '.notdef']
    mapping = {}
    for char in sorted(required):
        try:
            key = int.from_bytes(char.encode('cp932'), 'big')
        except UnicodeEncodeError:
            continue
        if key in original.mapping and key not in mapping.values():
            mapping[char] = key
    available = [key for key, char in native_chars.items() if key > 255 and key not in mapping.values() and ('㐀' <= char <= '鿿') and (original.record(original.mapping[key])[0] == 18)]
    missing = sorted(required - set(mapping))
    assert len(missing) <= len(available), (len(required), len(missing), len(available))
    for char, key in zip(missing, available):
        mapping[char] = key
    assert len(set(mapping.values())) == len(mapping)
    write_json(BUILD / 'character_keys.json', mapping)
    elf = (W / 'EBOOT.elf').read_bytes()
    palette = smooth_palette(elf[1062088:1062096])
    jobs = []
    results = {}
    for char in sorted(required):
        if char in approved_chars:
            width, height, length, offset = approved.record(approved.index(char))
            raw = approved.data[approved.pixels + offset:approved.pixels + offset + length]
            (CACHE_DIR / f'U{ord(char):06X}.bin').write_bytes(raw)
            results[char] = dict(char=char, width=width, height=height, bytes=length, sha256=hashlib.sha256(raw).hexdigest(), approved_v7_exact_bytes=True)
        else:
            width = original.record(original.mapping[mapping[char]])[0]
            jobs.append((char, width, palette))
    print('required', len(required), 'new aliases', len(missing), 'bake jobs', len(jobs), flush=True)
    with ProcessPoolExecutor(max_workers=4) as pool:
        for index, result in enumerate(pool.map(bake_one, jobs, chunksize=4)):
            results[result['char']] = result
            if index % 100 == 0:
                print('baked', index, '/', len(jobs), flush=True)
    ordered = sorted(mapping, key=mapping.__getitem__)
    ranges = []
    for i, char in enumerate(ordered):
        key = mapping[char]
        if ranges and ranges[-1][1] == key:
            ranges[-1][1] = key + 1
        else:
            ranges.append([key, key + 1, i])
    table = 32 + 12 * len(ranges)
    pixels = table + len(ordered) * 8
    payload = bytearray()
    records = []
    duplicates = {}
    for char in ordered:
        info = results[char]
        raw = (CACHE_DIR / f'U{ord(char):06X}.bin').read_bytes()
        assert len(raw) == info['bytes'] and hashlib.sha256(raw).hexdigest() == info['sha256']
        identity = (info['width'], info['height'], raw)
        offset = duplicates.get(identity)
        if offset is None:
            offset = len(payload)
            payload.extend(raw)
            duplicates[identity] = offset
        records.append((info['width'], info['height'], len(raw), offset))
    header = bytearray(original.data[:32])
    struct.pack_into('<HI', header, 2, len(ranges), len(ordered))
    end = pixels + len(payload)
    struct.pack_into('<4I', header, 16, end, 32, table, pixels)
    data = bytes(header) + b''.join((struct.pack('<3I', *r) for r in ranges)) + b''.join((struct.pack('<BBHI', *r) for r in records)) + payload
    assert len(data) == end <= len(original.data), (len(data), len(original.data))
    font = FullFont(data, mapping)
    for group in corpus:
        if group['kind'] != 'legacy_internal_resource_false_positive':
            assert font.decode(font.encode(group['target'])) == group['target']
    for char in approved_chars:
        assert font.indices(char) == approved.indices(char)
        assert font.record(font.index(char))[:3] == approved.record(approved.index(char))[:3]
    path = BUILD / 'N2_full_required.uf'
    path.write_bytes(data)
    write_json(BUILD / 'font_bake_audit.json', dict(font=str(path), sha256=hashlib.sha256(data).hexdigest(), glyphs=len(ordered), ranges=len(ranges), bytes=len(data), original_font_capacity=len(original.data), original_header_metrics_preserved=True, aliased_characters={c: mapping[c] for c in missing}, source_font=str(SOURCE), native_name_input_non_ideographs_preserved=True, unused_native_ideographs_omitted=len(set(native_chars.values()) - required), approved_sample_pixels_and_dimensions_identical=approved_chars, padded_quantized_clipping_passed=True, native_cache_tile_limits={'width_max': 32, 'height_max': 36}, glyph_records=results, formal_patch_built=False, runtime_tested=False))
    print('FULL FONT', len(ordered), 'glyphs', len(data), 'bytes', flush=True)
if __name__ == '__main__':
    build()
