"""Keep the approved B font intact, add only this volume's missing Han glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_f19fb60a64 as _ptp_config
import collections
import json
import math
import struct
from pathlib import Path
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from font_codec import block_pixels, encode_blocks, expand_vertical, independent_decode, keep_palette_encode
from native_font import NativeFont
from patch_codecs import aligned
from project_io import REPORT, WORK, progress, save_json, sha
PARENT = Path(_ptp_config.value('input_bd5d3fbc76'))
FACE = Path(_ptp_config.value('input_207d4ab2b3'))
OUT = WORK / 'build/font'

def raster(char, face, native):
    s, pad, width, height = (8, 16, native.cell_w + 8, native.cell_h)
    size = ((width + pad * 2) * s, (height + pad * 2) * s)
    fill, expanded = (Image.new('L', size), Image.new('L', size))
    origin = (pad * s, (pad + 47) * s)
    ImageDraw.Draw(fill).text(origin, char, font=face, anchor='ls', fill=255)
    ImageDraw.Draw(expanded).text(origin, char, font=face, anchor='ls', fill=255, stroke_width=12, stroke_fill=255)
    fill = expand_vertical(fill, 5).resize((width + pad * 2, height + pad * 2), Image.Resampling.LANCZOS).point(lambda v: 0 if v <= 2 else v)
    expanded = expand_vertical(expanded, 5).resize((width + pad * 2, height + pad * 2), Image.Resampling.LANCZOS).point(lambda v: 0 if v <= 2 else v)
    f = np.asarray(fill, np.int32)
    e = np.maximum(np.asarray(expanded, np.int32), f)
    combined = np.minimum(255, f + ((e - f) * 128 + 127) // 255).astype(np.uint8)
    combined[combined <= 4] = 0
    image = Image.fromarray(combined)
    box = image.getbbox()
    assert box and box[1] >= pad and (box[3] <= pad + height), (char, box)
    left, natural_width = (box[0] - pad, box[2] - box[0])
    assert natural_width <= native.cell_w + 2, (char, natural_width)
    mask = image.crop((box[0], pad, box[2], pad + height))
    fitted_width = min(native.cell_w, natural_width)
    if fitted_width != natural_width:
        mask = mask.resize((fitted_width, height), Image.Resampling.LANCZOS).point(lambda v: 0 if v <= 4 else v)
    cell = Image.new('L', (native.cell_w, native.cell_h))
    cell.paste(mask, (0, 0))
    return (cell, (left, fitted_width, 47), {'natural_width': natural_width, 'stored_width': fitted_width, 'ink_bounds_before_fit': list(box), 'raster_sha256': sha(cell.tobytes())})

def main():
    parent_release = json.loads((PARENT / 'analysis/fontweight_v015/release_final.json').read_text(encoding='utf-8'))
    assert sha(Path(parent_release['path']).read_bytes()) == parent_release['sha256']
    native = NativeFont((PARENT / 'build/fontweight_v015/font/main.bffnt').read_bytes())
    assert sha(native.data) == parent_release['font_sha256'] == 'e578127e64c686f0f16e293e7b931266db76c8895329cbf9b7650364f8539e1d'
    original = NativeFont((WORK / 'original/effective/members/font.nxonnx32.jaJP.bea/font/main.bffnt').read_bytes())
    assert sha(original.data) == '0913f0ac02087c8e0a7d8483ba6a393a9292ad0d9092e9e6608d94677c7f0e72'
    assert (original.cell_w, original.cell_h, original.baseline, original.line_feed) == (native.cell_w, native.cell_h, native.baseline, native.line_feed)
    required = set((WORK / 'analysis/required_characters.txt').read_text(encoding='utf-8'))
    extra = sorted(required - native.cmap.keys(), key=ord)
    assert len(extra) == 106
    cmap = TTFont(FACE).getBestCmap()
    assert all((ord(c) in cmap for c in extra))
    assert sha(FACE.read_bytes()) == '706b8c0de2deff6cbc0c87e2cdedfd33a78b7ffd76cebb4549012f197ba611fe'
    mapping, metrics = (dict(native.cmap), dict(native.metrics))
    for c in extra:
        mapping[c] = len(metrics)
        metrics[mapping[c]] = (0, 50, 47)
    assert math.ceil(len(metrics) / (native.cols * native.rows)) == native.sheets
    face = ImageFont.truetype(str(FACE), 50 * 8)
    masks, new_audit = ({}, {})
    for c in extra:
        masks[c], metrics[mapping[c]], new_audit[c] = raster(c, face, native)
    bntx = bytearray(native.bntx)
    per_layer = collections.defaultdict(list)
    for c in extra:
        per_layer[mapping[c] // (native.cols * native.rows)].append(c)
    for layer, chars in sorted(per_layer.items()):
        before_image = native.sheet(layer)
        image = before_image.copy()
        lock = np.ones((native.tex_h, native.tex_w), dtype=np.uint8)
        for c in chars:
            slot = mapping[c] % (native.cols * native.rows)
            y, x = divmod(slot, native.cols)
            x, y = (1 + x * (native.cell_w + 1), 1 + y * (native.cell_h + 1))
            assert not before_image.crop((x, y, x + native.cell_w, y + native.cell_h)).getbbox()
            image.paste(masks[c], (x, y))
            lock[y:y + native.cell_h, x:x + native.cell_w] = 0
        before, after = (block_pixels(before_image), block_pixels(image))
        protected = block_pixels(Image.fromarray(lock)).astype(bool)
        dirty = np.any(before != after, axis=1)
        free, boundary = (dirty & ~protected.any(axis=1), dirty & protected.any(axis=1))
        encoded = np.frombuffer(native.linear_bc4(layer), np.uint8).reshape(-1, 8).copy()
        encoded[free] = encode_blocks(after[free])
        encoded[boundary] = keep_palette_encode(after[boundary], encoded[boundary], protected[boundary])
        decoded = independent_decode(encoded[dirty])
        assert np.array_equal(decoded[protected[dirty]], before[dirty][protected[dirty]])
        start = native.pixel_off + layer * native.layer_size
        for offset, packed in zip(native.offsets.reshape(-1)[dirty], encoded[dirty]):
            bntx[start + int(offset):start + int(offset) + 8] = packed.tobytes()
    prefix = bytearray(native.data[:native.bntx_off])
    end = len(prefix) + len(bntx)
    count = len(metrics)
    cwdh = bytearray(struct.pack('<4sIHHI', b'CWDH', aligned(16 + count * 3, 4), 0, count - 1, 0))
    for i in range(count):
        cwdh.extend(struct.pack('<bBB', *metrics[i]))
    cwdh.extend(b'\x00' * (aligned(len(cwdh), 4) - len(cwdh)))
    pairs = sorted(mapping.items(), key=lambda item: ord(item[0]))
    cmap_data = bytearray(struct.pack('<4sIIIHHIHH', b'CMAP', 28 + len(pairs) * 8, ord(pairs[0][0]), ord(pairs[-1][0]), 2, 0, 0, len(pairs), 0))
    for c, i in pairs:
        cmap_data.extend(struct.pack('<IHH', ord(c), i, 0))
    krng = b''.join((native.data[o:o + n] for tag, o, n in native.blocks if tag == 'KRNG'))
    struct.pack_into('<II', prefix, 20 + 24, end + 8, end + len(cwdh) + 8)
    result = prefix + bntx + cwdh + cmap_data + krng
    struct.pack_into('<I', result, 12, len(result))
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / 'main.bffnt').write_bytes(result)
    final = NativeFont((OUT / 'main.bffnt').read_bytes())
    assert final.cmap == mapping and final.metrics == metrics
    for c, i in native.cmap.items():
        assert final.cmap[c] == i and final.metrics[i] == native.metrics[i]
        assert final.glyph(c).tobytes() == native.glyph(c).tobytes(), c
    for c in extra:
        box = final.glyph(c).getbbox()
        assert box and box[2] <= final.metrics[final.cmap[c]][1], (c, box)
        new_audit[c].update(index=final.cmap[c], metric=list(final.metrics[final.cmap[c]]), decoded_sha256=sha(final.glyph(c).tobytes()))
    assert not required - final.cmap.keys()
    audit = {'passed': True, 'sha256': sha(result), 'bytes': len(result), 'baseline_B_font_sha256': sha(native.data), 'font_source_sha256': sha(FACE.read_bytes()), 'source_face': str(FACE), 'same_B_design_approved_by_user': True, 'existing_B_glyphs_pixels_and_metrics_exact': len(native.cmap), 'new_glyphs': new_audit, 'new_mapping_count': len(extra), 'total_mappings': len(final.cmap), 'required_codepoints': len(required), 'required_missing': [], 'clipping_errors': [], 'native': final.summary(), 'raster_em': 50, 'baseline': 47, 'supersample': 8, 'vertical_radius_samples': 5, 'horizontal_radius_samples': 0, 'outline_radius': 1.5, 'outline_level': 128, 'global_final_alpha_cutoff': 4, 'runtime_tested': False}
    save_json(OUT / 'audit.json', audit)
    save_json(REPORT / 'B字库核验.json', audit)
    (OUT / 'required_characters.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    progress(f'本篇B字库完成：保留8288个已批准B字形像素/度量，新增{len(extra)}字，所需{len(required)}字无缺失；仍为31层，字号/基线/字距及原生几何保持，裁切检查通过。')
    print(json.dumps({k: v for k, v in audit.items() if k not in ('native', 'new_glyphs')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
