"""Bake approved Han glyphs into a strict expanded FFNT/BNTX array."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import json
import math
import struct
import unicodedata
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageFont
from make_font_preview import FONTS, RASTER_EM, SUPERSAMPLE, SAMPLE, encode_blocks, independent_decode
from make_outline_preview import outlined_raster
from native_font import NativeFont
from patch_codecs import aligned
from project_io import WORK, progress, save_json, sha
OUT = WORK / 'build/font'

def han(c):
    return 13312 <= ord(c) <= 40959 or 63744 <= ord(c) <= 64255

def block_pixels(image):
    a = np.asarray(image)[::-1].copy()
    h, w = a.shape
    return a.reshape(h // 4, 4, w // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16)

def keep_palette_encode(targets, existing, lock):
    """Preserve original endpoints and protected pixel indices at cell borders."""
    out = existing.copy()
    for i in range(len(out)):
        a, b = map(int, out[i, :2])
        palette = [a, b] + [((7 - j) * a + j * b) // 7 for j in range(1, 7)] if a > b else [a, b] + [((5 - j) * a + j * b) // 5 for j in range(1, 5)] + [0, 255]
        codes = np.abs(targets[i, :, None].astype(np.int32) - np.array(palette)[None, :]).argmin(axis=1)
        bits = int.from_bytes(bytes(out[i, 2:]), 'little')
        for j in range(16):
            if not lock[i, j]:
                bits = bits & ~(7 << 3 * j) | int(codes[j]) << 3 * j
        out[i, 2:] = list(bits.to_bytes(6, 'little'))
    return out

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    original = NativeFont((WORK / 'original/effective/members/font.nxonnx32.jaJP.bea/font/main.bffnt').read_bytes())
    approved = NativeFont((WORK / 'preview/font_v2_A_outline/candidate_A_outline_sample_only.bffnt').read_bytes())
    assert sha(approved.data) == '7e53369b5762e5e37c10c5b6d17bf27f3956de527b12a22afe0ba1b9ceb9ddf1'
    required = set()
    for line in (WORK / 'analysis/text_plan/wording_frozen.jsonl').open(encoding='utf-8'):
        r = json.loads(line)
        required.update(r['translation_name'] + r['translation_body'])
    ui = json.loads((WORK / 'analysis/ui_plan/plan.json').read_text(encoding='utf-8'))
    for r in ui['translations']:
        required.update(r['target'])
    required.update('立花夏美')
    required = {c for c in required if c not in '\r\n\t'}
    face_path = FONTS / 'SourceHanSerifSC-Bold.otf'
    cmap_source = TTFont(face_path).getBestCmap()
    assert all((ord(c) in cmap_source for c in required)), 'Source font coverage failure'
    mapping = dict(original.cmap)
    metrics = dict(approved.metrics)
    extra = sorted(required - mapping.keys(), key=ord)
    for c in extra:
        mapping[c] = len(metrics)
        metrics[mapping[c]] = (0, 50, 47 if unicodedata.east_asian_width(c) in 'WF' else 27)
    assert max(mapping.values()) < 32768
    count = len(metrics)
    layers = math.ceil(count / (original.cols * original.rows))
    assert layers < 256
    face = ImageFont.truetype(str(face_path), RASTER_EM * SUPERSAMPLE)
    reraster = {c for c in mapping if (han(c) or c in extra) and c not in SAMPLE and (not c.isspace())}
    per_layer = collections.defaultdict(list)
    for c, i in mapping.items():
        per_layer[i // (original.cols * original.rows)].append(c)
    bntx = bytearray(approved.bntx)
    old_rlt = struct.unpack_from('<I', bntx, 24)[0]
    growth = (layers - original.sheets) * original.layer_size
    bntx[old_rlt:old_rlt] = b'\x00' * growth
    new_rlt = old_rlt + growth
    image_bytes = layers * original.layer_size
    struct.pack_into('<II', bntx, 24, new_rlt, len(bntx))
    struct.pack_into('<I', bntx, original.brti + 48, layers)
    struct.pack_into('<I', bntx, original.brti + 80, image_bytes)
    struct.pack_into('<Q', bntx, original.pixel_off - 8, image_bytes + 16)
    struct.pack_into('<I', bntx, new_rlt + 4, new_rlt)
    struct.pack_into('<I', bntx, new_rlt + 52, image_bytes + 16)
    audit, glyphs = ([], {})
    progress(f'完整字库制作开始：原7111映射，新增{len(extra)}映射，共{layers}层BC4；沿用已批准的50px Bold700和1.5px浅边。')
    for layer in range(layers):
        base = approved.sheet(layer).copy() if layer < original.sheets else Image.new('L', (original.tex_w, original.tex_h))
        before = block_pixels(base)
        lock = np.zeros((original.tex_h, original.tex_w), dtype=np.uint8)
        for c in per_layer[layer]:
            i = mapping[c]
            slot = i % (original.cols * original.rows)
            y, x = divmod(slot, original.cols)
            x, y = (1 + x * (original.cell_w + 1), 1 + y * (original.cell_h + 1))
            if c in reraster:
                mask, left, width = outlined_raster(face, c, original.cell_w + 8, original.cell_h)
                raw_width = width
                if width > original.cell_w:
                    assert width <= original.cell_w + 2, (c, width)
                    fitted = mask.crop((0, 0, width, original.cell_h)).resize((original.cell_w, original.cell_h), Image.Resampling.LANCZOS)
                    mask = fitted
                    width = original.cell_w
                else:
                    mask = mask.crop((0, 0, original.cell_w, original.cell_h))
                metrics[i] = (left, width, metrics[i][2])
                base.paste(mask, (x, y))
                glyphs[c] = {'index': i, 'metrics': metrics[i], 'raster_sha256': sha(mask.tobytes()), 'horizontal_ink_fit': [raw_width, width] if raw_width != width else None}
            else:
                lock[y:y + original.cell_h, x:x + original.cell_w] = 1
        after = block_pixels(base)
        dirty = np.any(after != before, axis=1)
        protected = block_pixels(Image.fromarray(lock)).astype(bool)
        free = dirty & ~protected.any(axis=1)
        boundary = dirty & protected.any(axis=1)
        existing = np.frombuffer(approved.linear_bc4(layer), np.uint8).reshape(-1, 8).copy() if layer < original.sheets else np.zeros((len(after), 8), dtype=np.uint8)
        existing[free] = encode_blocks(after[free])
        existing[boundary] = keep_palette_encode(after[boundary], existing[boundary], protected[boundary])
        decoded = independent_decode(existing[dirty])
        assert np.array_equal(decoded[protected[dirty]], before[dirty][protected[dirty]])
        native = original.pixel_off + layer * original.layer_size
        for off, packed in zip(original.offsets.reshape(-1)[dirty], existing[dirty]):
            bntx[native + int(off):native + int(off) + 8] = packed.tobytes()
        audit.append({'layer': layer, 'changed_blocks': int(dirty.sum()), 'protected_boundary_blocks': int(boundary.sum()), 'protected_pixels_equal': True})
        if layer % 4 == 3 or layer == layers - 1:
            progress(f'完整字库已栅格化并核验{layer + 1}/{layers}层；保留样本与英数字/标点的边界像素。')
    prefix = bytearray(approved.data[:approved.bntx_off])
    tglp = next((off for tag, off, _ in approved.blocks if tag == 'TGLP'))
    tglp_end = len(prefix) + len(bntx)
    struct.pack_into('<I', prefix, tglp + 4, tglp_end - tglp)
    prefix[tglp + 10] = layers
    struct.pack_into('<I', prefix, tglp + 12, len(bntx) // layers)
    cwdh = bytearray(struct.pack('<4sIHHI', b'CWDH', aligned(16 + count * 3, 4), 0, count - 1, 0))
    for i in range(count):
        cwdh.extend(struct.pack('<bBB', *metrics[i]))
    cwdh.extend(b'\x00' * (aligned(len(cwdh), 4) - len(cwdh)))
    pairs = sorted(mapping.items(), key=lambda x: ord(x[0]))
    cmap = bytearray(struct.pack('<4sIIIHHIHH', b'CMAP', 28 + len(pairs) * 8, ord(pairs[0][0]), ord(pairs[-1][0]), 2, 0, 0, len(pairs), 0))
    for c, i in pairs:
        cmap.extend(struct.pack('<IHH', ord(c), i, 0))
    krng = b''.join((approved.data[o:o + n] for tag, o, n in approved.blocks if tag == 'KRNG'))
    struct.pack_into('<II', prefix, 20 + 24, tglp_end + 8, tglp_end + len(cwdh) + 8)
    output = prefix + bntx + cwdh + cmap + krng
    struct.pack_into('<I', output, 12, len(output))
    struct.pack_into('<H', output, 16, 5)
    path = OUT / 'main.bffnt'
    path.write_bytes(output)
    final = NativeFont(path.read_bytes())
    assert final.cmap == mapping and final.metrics == metrics
    assert not required - final.cmap.keys()
    assert (final.height, final.width, final.ascent, final.line_feed, final.baseline) == (original.height, original.width, original.ascent, original.line_feed, original.baseline)
    failures, retained, sample_equal = ([], 0, [])
    for c, i in mapping.items():
        glyph = final.glyph(c)
        if c in reraster:
            box = glyph.getbbox()
            if not box or box[2] > metrics[i][1]:
                failures.append({'char': c, 'index': i, 'bbox': box, 'metric': metrics[i]})
        elif c in original.cmap:
            assert glyph.tobytes() == approved.glyph(c).tobytes(), (c, 'protected glyph changed')
            assert metrics[i] == approved.metrics[i]
            retained += 1
        if c in SAMPLE:
            assert glyph.tobytes() == approved.glyph(c).tobytes() and metrics[i] == approved.metrics[i]
            sample_equal.append(c)
    assert not failures, failures[:20]
    save_json(OUT / 'glyphs.json', glyphs)
    save_json(OUT / 'audit.json', {'file': str(path), 'sha256': sha(output), 'bytes': len(output), 'original_mappings': len(original.cmap), 'new_mappings': len(extra), 'total_mappings': len(mapping), 'required_codepoints': len(required), 'required_missing': [], 'rerasterized': len(reraster), 'retained_exact_glyphs': retained, 'approved_sample_pixels_and_metrics_equal': sample_equal, 'clipping_errors': failures, 'layers': layers, 'font_source_sha256': sha(face_path.read_bytes()), 'native': final.summary(), 'bc4': audit, 'runtime_tested': False})
    (OUT / 'required_characters.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    progress(f'完整字库回读通过：{len(mapping)}映射，所需{len(required)}字符无缺字；{len(sample_equal)}个批准样本像素/度量相等，裁切错误0。')
if __name__ == '__main__':
    main()
