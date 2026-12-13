"""Bake the approved serif into the existing expanded native font geometry."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from dataclasses import asdict
from pathlib import Path
import hashlib
import json
import struct
import unicodedata
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from intake import ROOT, REPORT, progress, save
from native_font_sample import NativeFont

def encode_blocks(sheet):
    blocks = np.asarray(sheet, dtype=np.uint8).reshape(256, 4, 256, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
    hi = blocks.max(axis=1).astype(np.int16)
    lo = blocks.min(axis=1).astype(np.int16)
    palette = np.stack([hi, lo] + [((7 - k) * hi + k * lo) // 7 for k in range(1, 7)], axis=1)
    ix = np.abs(blocks.astype(np.int16)[:, :, None] - palette[:, None, :]).argmin(axis=2).astype(np.uint64)
    bits = np.sum(ix << 3 * np.arange(16, dtype=np.uint64), axis=1)
    out = np.zeros((len(blocks), 8), dtype=np.uint8)
    out[:, 0], out[:, 1] = (hi, lo)
    for k in range(6):
        out[:, k + 2] = bits >> k * 8 & 255
    return out

def main():
    output = ROOT / 'font_full_v3'
    assert not output.exists()
    approved = json.loads((REPORT / '字体浅色描边预览_v3.json').read_text('utf-8'))
    assert approved['revised_preview_approved']
    sample = NativeFont(Path(approved['native_sample_file']).read_bytes())
    original = NativeFont((ROOT / 'original_font_members/main.bffnt').read_bytes())
    base = NativeFont((ROOT / 'baseline_font_members/main.bffnt').read_bytes())
    assert (base.tglp.cell_width, base.tglp.cell_height, base.tglp.baseline) == (55, 62, 48)
    font_path = _ptp_config.value('input_04052c1048')
    faces = {size: ImageFont.truetype(font_path, size * 4) for size in (46, 48)}
    atlas = [Image.new('L', (1024, 1024)) for _ in range(base.texture.array_count)]
    data = bytearray(base.data)
    cwdh = base.font.finf.cwdh_offset - 8
    assert len(base.font.cwdh_list) == 1 and base.font.cwdh_list[0].first_index == 0
    metrics, clipping = ({}, [])
    sample_chars = set(approved['sample_text'])
    for number, (cp, index) in enumerate(sorted(base.font.char_map.items(), key=lambda p: p[1])):
        char = chr(cp)
        width = original.font.get_char_width(original.font.char_map[cp]) if cp in original.font.char_map else None
        fullwidth = unicodedata.east_asian_width(char) in ('F', 'W')
        latin_or_cyrillic = cp < 8192 or 65313 <= cp <= 65370
        raster_size = 46 if latin_or_cyrillic else 48
        face = faces[raster_size]
        advance = width.char_width if width else 47 if fullwidth else round(face.getlength(char) / 4)
        if char in sample_chars:
            mask = sample.glyph(char)
            sw = sample.font.get_char_width(sample.font.char_map[cp])
            left, bitmap_width = (sw.left, sw.glyph_width)
        else:
            padding = 16
            high = Image.new('L', ((55 + padding * 2) * 4, (62 + padding * 2) * 4))
            origin_x = 1 if fullwidth else 0
            draw = ImageDraw.Draw(high)
            pos = ((padding + origin_x) * 4, (padding + 48) * 4)
            draw.text(pos, char, font=face, fill=255, anchor='ls', stroke_width=5, stroke_fill=255)
            bbox = high.getbbox()
            if bbox and (bbox[1] < padding * 4 or bbox[3] > (padding + 62) * 4):
                clipping.append({'char': char, 'codepoint': cp, 'axis': 'vertical', 'bbox': bbox})
                continue
            stroke = high.resize((55 + padding * 2, 62 + padding * 2), Image.Resampling.LANCZOS)
            high.paste(0, (0, 0, high.width, high.height))
            ImageDraw.Draw(high).text(pos, char, font=face, fill=255, anchor='ls')
            fill = high.resize(stroke.size, Image.Resampling.LANCZOS)
            a = np.asarray(fill, dtype=np.uint32)
            edge = np.asarray(stroke, dtype=np.uint32)
            combined = a + ((255 - a) * edge * 127 + 32512) // 65025
            whole = Image.fromarray(combined.astype(np.uint8))
            bbox = whole.getbbox()
            if bbox:
                first, last = (bbox[0] - padding, bbox[2] - padding)
                if last - first > 55:
                    high_width = (high.getbbox()[2] - high.getbbox()[0]) / 4
                    crop_start = (bbox[0] + bbox[2] - 55) // 2
                    discarded = combined.copy()
                    discarded[:, crop_start:crop_start + 55] = 0
                    if int(discarded.max()) > 8 or high_width > 55:
                        clipping.append({'char': char, 'codepoint': cp, 'axis': 'horizontal', 'width': last - first, 'discarded_max': int(discarded.max())})
                        continue
                    first, last = (crop_start - padding, crop_start + 55 - padding)
                    bbox = (crop_start, bbox[1], crop_start + 55, bbox[3])
                left = first
                bitmap_width = last - first
                mask = Image.new('L', (55, 62))
                mask.paste(whole.crop((bbox[0], padding, bbox[2], padding + 62)), (0, 0))
            else:
                left, bitmap_width = (0, 0)
                mask = Image.new('L', (55, 62))
        assert -128 <= left <= 127 and 0 <= advance <= 255 and (bitmap_width <= 55)
        _, sheet, x, y = base.box(char)
        atlas[sheet].paste(mask, (x, y))
        struct.pack_into('<bBB', data, cwdh + 16 + index * 3, left, bitmap_width, advance)
        metrics[char] = {'glyph_index': index, 'left': left, 'glyph_width': bitmap_width, 'advance': advance, 'raster_size': 48 if char in sample_chars else raster_size, 'mask_sha256': hashlib.sha256(mask.tobytes()).hexdigest(), 'bbox': mask.getbbox()}
        if number and number % 1500 == 0:
            progress(f'获批字库完整栅格化进行中：已检查{number}/{len(base.font.char_map)}映射；逐字保留共同基线，标点按自然bearing放置，当前边界候选{len(clipping)}项。')
            print('RASTER', number, 'clipping', len(clipping), flush=True)
    save(REPORT / '完整字库边界预检.json', {'clipping': clipping, 'rendered': len(metrics), 'total': len(base.font.char_map)})
    assert not clipping, clipping[:10]
    addresses = np.array([base.address(0, x, y) - base.data_start for y in range(256) for x in range(256)], dtype=np.int64)
    assert len(set(addresses)) == 65536
    for i, sheet in enumerate(atlas):
        encoded = encode_blocks(sheet.transpose(Image.Transpose.FLIP_TOP_BOTTOM))
        swizzled = np.zeros((base.texture.image_size // 8, 8), dtype=np.uint8)
        swizzled[addresses // 8] = encoded
        start = base.data_start + i * base.texture.image_size
        data[start:start + base.texture.image_size] = swizzled.tobytes()
    pinned = set()
    for char in sample_chars:
        _, dest_sheet, x, y = base.box(char)
        _, sample_sheet, sx, sy = sample.box(char)
        assert (dest_sheet, x, y) == (sample_sheet, sx, sy)
        for yy in range(62):
            for xx in range(55):
                address = base.address(dest_sheet, (x + xx) // 4, (1023 - y - yy) // 4)
                src = sample.address(sample_sheet, (x + xx) // 4, (1023 - y - yy) // 4)
                data[address:address + 8] = sample.data[src:src + 8]
                pinned.add(address)
    output.mkdir()
    target = output / 'main.bffnt'
    target.write_bytes(data)
    readback = NativeFont(target.read_bytes())
    assert readback.font.char_map == base.font.char_map
    for item in approved['samples']:
        assert hashlib.sha256(readback.glyph(item['char']).tobytes()).hexdigest() == item['native_decoded_sha256']
        assert asdict(readback.font.get_char_width(readback.font.char_map[ord(item['char'])])) == item['native_widths']
    save(output / 'metrics.json', metrics)
    save(REPORT / '完整字库构建记录.json', {'file': str(target), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'mapped_characters': len(metrics), 'approved_samples_exact': True, 'pinned_blocks': len(pinned), 'font_family': 'Source Han Serif SC SemiBold', 'raster_size': 48, 'outline_radius': 1.25, 'outline_strength': 127, 'runtime_tested': False})
    progress('完整字库已写入，十个获批样本原生位图及宽度字段逐字相同；继续独立全字形回读、相邻字格及最终文字覆盖核验。')
    print('BAKED', target, len(data), flush=True)
if __name__ == '__main__':
    main()
