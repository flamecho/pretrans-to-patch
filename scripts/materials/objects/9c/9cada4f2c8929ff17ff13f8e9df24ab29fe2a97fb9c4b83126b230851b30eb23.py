"""Bake approved native DDS faces with explicit BC3 and retain original metrics."""
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_ff05f4eaa1'))
from revision_common import *
import native_font_preview as preview
import numpy as np
import gzip, struct, mmap, shutil, time, unicodedata, copy
from PIL import Image, ImageDraw, ImageFont, ImageChops
from fontTools.ttLib import TTFont
OUT = WORK / 'full_fonts'

def decode_key(k):
    value = k.to_bytes(4, 'big')[1:].rstrip(b'\x00').decode('utf8')
    assert len(value) == 1
    return value

def bc3(image):
    """Vectorized exact equivalent of the preview encoder, checked on every sample."""
    a = np.array(image, dtype=np.int32)
    height, width = a.shape[:2]
    blocks = a.reshape(height // 4, 4, width // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4)
    count = len(blocks)
    idx = np.arange(count)
    alpha = blocks[:, :, 3]
    a0 = alpha.max(axis=1)
    a1 = alpha.min(axis=1)
    a1 = np.where(a0 == a1, np.where(a0 == 0, 1, 0), a1)
    palette = np.stack([a0, a1] + [np.where(a0 > a1, ((7 - n) * a0 + n * a1) // 7, ((5 - min(n, 4)) * a0 + min(n, 4) * a1) // 5) for n in range(1, 7)], axis=1)
    palette[:, 6] = np.where(a0 > a1, palette[:, 6], 0)
    palette[:, 7] = np.where(a0 > a1, palette[:, 7], 255)
    acodes = np.abs(alpha[:, :, None] - palette[:, None, :]).argmin(axis=2).astype(np.uint64)
    abits = (acodes << np.arange(16, dtype=np.uint64) * 3).sum(axis=1, dtype=np.uint64)
    visible = alpha > 16
    luminance = blocks[:, :, 0] * 299 + blocks[:, :, 1] * 587 + blocks[:, :, 2] * 114
    lo = blocks[idx, np.where(visible, luminance, 2 ** 30).argmin(axis=1), :3]
    hi = blocks[idx, np.where(visible, luminance, -1).argmax(axis=1), :3]
    lo[~visible.any(axis=1)] = 0
    hi[~visible.any(axis=1)] = 0

    def pack(c):
        return (c[:, 0] * 31 + 127) // 255 << 11 | (c[:, 1] * 63 + 127) // 255 << 5 | (c[:, 2] * 31 + 127) // 255
    c0, c1 = (pack(hi), pack(lo))
    fix = c0 <= c1
    c0 = np.where(fix & (c1 < 65535), c1 + 1, c0)
    c1 = np.where(fix & (c1 == 65535), c0 - 1, c1)

    def unpack(c):
        r, g, b = (c >> 11, c >> 5 & 63, c & 31)
        return np.stack([r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2], axis=1)
    color0, color1 = (unpack(c0), unpack(c1))
    colors = np.stack([color0, color1, (2 * color0 + color1) // 3, (color0 + 2 * color1) // 3], axis=1)
    distances = ((blocks[:, :, :3, None].transpose(0, 1, 3, 2) - colors[:, None, :, :]) ** 2).sum(axis=3)
    codes = distances.argmin(axis=2).astype(np.uint64)
    cbits = (codes << np.arange(16, dtype=np.uint64) * 2).sum(axis=1, dtype=np.uint64)
    out = np.zeros((count, 16), dtype=np.uint8)
    out[:, 0] = a0
    out[:, 1] = a1
    for n in range(6):
        out[:, 2 + n] = abits >> n * 8 & 255
    out[:, 8] = c0 & 255
    out[:, 9] = c0 >> 8
    out[:, 10] = c1 & 255
    out[:, 11] = c1 >> 8
    for n in range(4):
        out[:, 12 + n] = cbits >> n * 8 & 255
    return out.tobytes()

def raster(character, profile, font, width, height):
    scale = preview.SCALE
    pad = 40
    cell = profile['cell']
    g = profile['raster']
    fill = Image.new('L', ((width + 2 * pad) * scale, (height + 2 * pad) * scale))
    x = g['x'] + (width - cell) / 2
    if character.isalpha() and unicodedata.east_asian_width(character) not in ('W', 'F'):
        natural_advance = font.getlength(character) / scale
        optical_offset = g['x'] - (cell - g['em']) / 2
        x = (width - natural_advance) / 2 + optical_offset
    anchor = ((pad + x) * scale, (pad + g['baseline']) * scale)
    ImageDraw.Draw(fill).text(anchor, character, font=font, fill=255, anchor='ls', stroke_width=round(profile['embolden_radius'] * scale), stroke_fill=255)
    if profile['outline_radius']:
        edge = Image.new('L', fill.size)
        ImageDraw.Draw(edge).text(anchor, character, font=font, fill=255, anchor='ls', stroke_width=round((profile['outline_radius'] + profile['embolden_radius']) * scale), stroke_fill=255)
        padded = Image.new('RGBA', fill.size, (*profile['outline_rgb'], 255))
        padded.putalpha(edge)
    else:
        padded = Image.new('RGBA', fill.size)
    white = Image.new('RGBA', fill.size, 'white')
    white.putalpha(fill)
    padded = Image.alpha_composite(padded, white)
    full = padded.resize((width + 2 * pad, height + 2 * pad), Image.Resampling.LANCZOS)
    box = preview.bbox(full.getchannel('A'), 8)
    allowed = (pad, pad, pad + width, pad + height)
    if box is not None:
        assert box[0] >= pad and box[1] >= pad and (box[2] <= pad + width) and (box[3] <= pad + height), ('GLYPH_CLIPPING', profile['id'], character, box, allowed)
    else:
        assert character.isspace(), ('EMPTY_GLYPH', profile['id'], character, hex(ord(character)))
    return full.crop(allowed)

def native_rows(path):
    data = path.read_bytes()
    n = struct.unpack_from('<I', data)[0]
    assert len(data) == 4 + 28 * n
    return [bytearray(data[4 + i * 28:4 + (i + 1) * 28]) for i in range(n)]

def required():
    records = json.loads(gzip.decompress((WORK / 'frozen-reviewed-messages.json.gz').read_bytes()))
    text = ''.join((r['frozen'] + r['name_frozen'] for r in records))
    text += ''.join((e['chinese'] for e in json.loads((REPORT / 'native-ui-translation-ledger.json').read_text('utf8'))['strings']))
    if (WORK / 'core_choice_required_characters.txt').is_file():
        text += (WORK / 'core_choice_required_characters.txt').read_text('utf8')
    if (WORK / 'core_aux_required_characters.txt').is_file():
        text += (WORK / 'core_aux_required_characters.txt').read_text('utf8')
    return {c for c in text.replace('&', '纮可') if not c.isascii()} - set('#\\%s\x00\r\n$@~^')

def main():
    assert (REPORT / 'font-preview-approval.json').is_file()
    manifest = json.loads((REPORT / 'font-preview-manifest-r2-bold700.json').read_text('utf8'))
    OUT.mkdir(exist_ok=True)
    needed = required()
    all_details = []
    for profile in manifest['profiles']:
        done = OUT / f"{profile['map']}.audit.json"
        prior = None
        if done.exists():
            record = json.loads(done.read_text('utf8'))
            assert sha((OUT / profile['atlas']).read_bytes()) == record['atlas_sha256']
            assert sha((OUT / profile['map']).read_bytes()) == record['map_sha256']
            completed_chars = set((g['character'] for g in record['glyphs']))
            if needed <= completed_chars:
                all_details.append(record)
                print('Reused completed face', profile['id'], flush=True)
                continue
            prior = record
        rows = native_rows(OUT / profile['map'] if prior else WORK / f"original_{profile['map']}")
        by_key = {struct.unpack_from('<I', r)[0]: r for r in rows}
        native_chars = set((decode_key(k) for k in by_key))
        allchars = native_chars | needed
        cmap = TTFont(profile['font_metadata']['path']).getBestCmap()
        assert all((ord(c) in cmap for c in allchars)), [(c, hex(ord(c))) for c in allchars if ord(c) not in cmap]
        raw = (OUT / profile['atlas'] if prior else WORK / f"original_{profile['atlas']}").read_bytes()
        assert sha(raw) == (prior['atlas_sha256'] if prior else profile['source_atlas_sha256'])
        atlas = OUT / profile['atlas']
        if not prior:
            atlas.write_bytes(raw)
        occupied = np.zeros((2048, 2048), dtype=np.bool_)
        relocate = []
        for row in rows:
            x0, y0, x1, y1 = preview.rectangle(row)
            if not (0 <= x0 < x1 <= 8192 and 0 <= y0 < y1 <= 8192) or any((v % 4 for v in (x0, y0, x1, y1))):
                relocate.append(row)
                if 0 <= y0 < y1 <= 8192:
                    occupied[y0 // 4:(y1 + 3) // 4, max(0, x0 // 4):min(2048, (x1 + 3) // 4)] = True
            else:
                occupied[y0 // 4:y1 // 4, x0 // 4:x1 // 4] = True
        cell = profile['cell']
        slots = []
        for y in range(0, 8192 - cell + 1, cell):
            for x in range(0, 8192 - cell + 1, cell):
                if not occupied[y // 4:(y + cell) // 4, x // 4:(x + cell) // 4].any():
                    slots.append((x, y))
        missing = sorted(needed - native_chars, key=ord)
        native_repairs = []
        for row, (x, y) in zip(relocate, slots, strict=False):
            c = decode_key(struct.unpack_from('<I', row)[0])
            old = bytes(row)
            if struct.unpack_from('<H', row, 8)[0] == 65535:
                struct.pack_into('<H', row, 8, cell // 2)
            struct.pack_into('<4f', row, 12, x / 8192, y / 8192, (x + cell) / 8192, (y + cell) / 8192)
            native_repairs.append({'character': c, 'original_record_hex': old.hex(), 'repaired_record_hex': row.hex(), 'reason': '原版名札11条UV未按BC3块对齐，其中乃的宽度为65535且UV超图集；移入独立整字格并修正无效宽度'})
        slots = slots[len(relocate):]
        used_codes = {struct.unpack_from('<I', r, 4)[0] for r in rows}
        baseline = {struct.unpack_from('<I', r)[0]: struct.unpack_from('<I', r, 4)[0] for r in native_rows(WORK / f"patch_{profile['map']}")}
        available = [lead * 256 + trail for lead in range(240, 250) for trail in range(64, 253) if trail != 127 and lead * 256 + trail not in used_codes]
        assert len(slots) >= len(missing) and len(available) >= len(missing)
        extensions = []
        for c, (x, y) in zip(missing, slots, strict=False):
            k = preview.key(c)
            oldcode = baseline.get(k)
            code = oldcode if oldcode in available else available[0]
            available.remove(code)
            used_codes.add(code)
            row = bytearray(struct.pack('<IIHH4f', k, code, cell // 2, cell // 2, x / 8192, y / 8192, (x + cell) / 8192, (y + cell) / 8192))
            rows.append(row)
            extensions.append({'character': c, 'key': k, 'cp932': code, 'rectangle': [x, y, x + cell, y + cell]})
        rows.sort(key=lambda r: struct.unpack_from('<I', r)[0])
        font = ImageFont.truetype(profile['font_metadata']['path'], round(profile['raster']['em'] * preview.SCALE))
        samples = profile['samples']
        seen_rect = {}
        glyphs = [] if prior is None else list(prior['glyphs'])
        expansion_exceptions = []
        start = time.monotonic()
        with atlas.open('r+b') as stream:
            mapping = mmap.mmap(stream.fileno(), 0)
            for number, row in enumerate(rows, 1):
                k = struct.unpack_from('<I', row)[0]
                c = decode_key(k)
                rect = preview.rectangle(row)
                if prior is not None and c in completed_chars:
                    continue
                if rect in seen_rect:
                    assert seen_rect[rect] == c, ('SHARED_NATIVE_RECT', c, seen_rect[rect], rect)
                    continue
                seen_rect[rect] = c
                x0, y0, x1, y1 = rect
                width, height = (x1 - x0, y1 - y0)
                try:
                    tile = raster(c, profile, font, width, height)
                except AssertionError as failure:
                    assert profile['id'] == 'name_white' and c not in needed and (c not in samples) and (failure.args[0][0] == 'GLYPH_CLIPPING'), failure
                    special = copy.deepcopy(profile)
                    for radius in (3.75, 3.5, 3.25, 3, 2.75, 2.5, 2.25, 2, 1.75, 1.5, 1.25, 1, 0.75, 0.5, 0.25, 0):
                        special['embolden_radius'] = radius
                        try:
                            tile = raster(c, special, font, width, height)
                        except AssertionError:
                            continue
                        expansion_exceptions.append({'character': c, 'radius': radius, 'original_radius': 4, 'reason': '未用于本次译文的原生输入扩展字符，白色遮罩按字格余量限制扩张；字体/字号/共同基线/advance保持，未裁字。'})
                        break
                    else:
                        raise failure
                compressed = bc3(tile)
                assert len(compressed) == width * height
                if c in samples:
                    assert bytes(row).hex() == samples[c]['native_map_record_hex']
                    assert sha(compressed) == samples[c]['candidate_bc3_sha256'], ('APPROVED_SAMPLE_MISMATCH', profile['id'], c)
                    assert compressed == preview.bc3_tile(tile)
                stride = width * 4
                for y in range(height // 4):
                    offset = 128 + ((y0 // 4 + y) * 2048 + x0 // 4) * 16
                    mapping[offset:offset + stride] = compressed[y * stride:(y + 1) * stride]
                glyphs.append({'character': c, 'key': k, 'rectangle': rect, 'bc3_sha256': sha(compressed), 'nonempty': tile.getchannel('A').getbbox() is not None})
                if number % 500 == 0:
                    print(profile['id'], number, '/', len(rows), 'elapsed', round(time.monotonic() - start), flush=True)
                if number % 1500 == 0:
                    progress(f"完整字库烘焙：{profile['face_zh']}（{profile['id']}）已处理{number}/{len(rows)}条原生记录；逐字检查裁切，十字批准样本压缩字块哈希保持。")
            mapping.flush()
            mapping.close()
        map_path = OUT / profile['map']
        map_path.write_bytes(struct.pack('<I', len(rows)) + b''.join((bytes(r) for r in rows)))
        record = {'id': profile['id'], 'face': profile['face_zh'], 'font_sha256': profile['font_metadata']['sha256'], 'raster': profile['raster'], 'source_rows': len(native_rows(WORK / f"original_{profile['map']}")), 'output_rows': len(rows), 'original_unique_characters': 6936, 'required_characters': len(needed), 'added': len(missing) + (prior['added'] if prior else 0), 'all_original_glyphs_repainted': True, 'missing_required': [], 'clipping_count': 0, 'approved_samples_identical': True, 'extensions': (prior['extensions'] if prior else []) + extensions, 'native_mapping_repairs': (prior.get('native_mapping_repairs', []) if prior else []) + native_repairs, 'nonrequired_input_expansion_exceptions': (prior.get('nonrequired_input_expansion_exceptions', []) if prior else []) + expansion_exceptions, 'glyphs': glyphs, 'map': str(map_path), 'atlas': str(atlas), 'map_sha256': sha(map_path.read_bytes()), 'atlas_sha256': sha(atlas.read_bytes()), 'runtime_tested': False}
        save(done, record)
        all_details.append(record)
        print('Completed', profile['id'], len(glyphs), 'tiles', flush=True)
    save(REPORT / 'full-font-bake-manifest.json', {'profiles': all_details, 'approved_preview_manifest_sha256': sha((REPORT / 'font-preview-manifest-r2-bold700.json').read_bytes()), 'runtime_tested': False})
    (WORK / 'final_required_characters.txt').write_text(''.join(sorted(needed)) + '\n', encoding='utf8')
    progress(_ptp_config.value('text_data_0e460b5036'))
if __name__ == '__main__':
    main()
