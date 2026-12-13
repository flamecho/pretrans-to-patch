"""Build the approved raster in the title's native LFD/GIM/LZSS formats."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zlib
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from PIL import Image, ImageDraw, ImageFont, __version__ as PILLOW_VERSION, features
from fontTools.ttLib import TTFont
from native_font import read_gim, inspect_lfd, lookup_index
from inspect_native import unpack_lzss
from make_font_preview import write_gim_pixels
from refine_b_raster import FONT, TRIALS, quantize
from intake import REPORT, record
OUT = WORK / 'build/font_v1'
CONFIG = TRIALS['S8_clear_phase']
CONVERSION_TABLE_OFFSET = 1419556

def sha(data):
    return hashlib.sha256(data).hexdigest()

def ccc_index(code):
    """Exact scalar reader 0xC8888; the table base is segment-1-relative."""
    if code < 256:
        return code
    lead, trail = (code >> 8, code & 255)
    flag = 0
    if 129 <= lead <= 159:
        row = 2 * lead - 257
    elif 224 <= lead <= 239:
        row = 2 * lead - 385
    elif 240 <= lead <= 252:
        flag = 2 * lead - 411
        row = 2 * lead - 473 if lead < 244 else flag
    else:
        raise ValueError(hex(code))
    if 64 <= trail <= 126:
        cell = trail - 63
    elif 128 <= trail <= 158:
        cell = trail - 64
    elif 159 <= trail <= 252:
        cell = trail - 158
        row += 1
    else:
        raise ValueError(hex(code))
    if flag:
        row = {7: 1, 11: 5, 77: 15}.get(row, row)
    return (flag << 15 | row + 32 << 8 | cell + 32) & 65535

def lzss(data):
    """Title ring origin 0xFF0; greedy overlap-safe 3..18 byte matches."""
    result = bytearray(b'LZSS' + struct.pack('<I', len(data)))
    positions = collections.defaultdict(collections.deque)
    cursor = 0
    while cursor < len(data):
        flag_at = len(result)
        result.append(0)
        flags = 0
        for bit in range(8):
            if cursor >= len(data):
                break
            key = data[cursor:cursor + 3]
            queue = positions[key]
            while queue and cursor - queue[0] > 4096:
                queue.popleft()
            best_length, best_pos = (0, 0)
            for previous in list(queue)[-64:][::-1]:
                length = 0
                while length < 18 and cursor + length < len(data) and (data[previous + length] == data[cursor + length]):
                    length += 1
                if length > best_length:
                    best_length, best_pos = (length, previous)
                    if length == 18:
                        break
            consumed = best_length if best_length >= 3 else 1
            if best_length >= 3:
                index = 4080 + best_pos & 4095
                result.extend((index & 255, index >> 4 & 240 | best_length - 3))
            else:
                flags |= 1 << bit
                result.append(data[cursor])
            for pos in range(cursor, cursor + consumed):
                q = positions[data[pos:pos + 3]]
                while q and pos - q[0] > 4096:
                    q.popleft()
                q.append(pos)
            cursor += consumed
        result[flag_at] = flags
    assert unpack_lzss(bytes(result)) == data
    return bytes(result)

def encode(text, mapping):
    out = bytearray()
    for char in text:
        if ord(char) < 128:
            out.append(ord(char))
        else:
            out.extend(bytes.fromhex(mapping[char]['bytes']))
    return bytes(out)

def raster(char, face, palette):
    samples, pad, side = (8, 6, 32)
    hi = Image.new('L', ((side + pad * 2) * samples, (side + pad * 2) * samples))
    ImageDraw.Draw(hi).text(((pad + 0.25) * samples, (pad + 14) * samples), char, font=face, fill=255, anchor='ls')
    low = hi.resize((side + 2 * pad, side + 2 * pad), Image.Resampling.BOX)
    lut = []
    for value in range(256):
        alpha = (value / 255) ** 0.96
        alpha += alpha * (1 - alpha) * (alpha - 0.5)
        lut.append(round(max(0, min(1, alpha)) * 255))
    final = quantize(low.point(lut), palette)
    box = final.getbbox()
    relative = [box[0] - pad, box[1] - pad, box[2] - pad, box[3] - pad] if box else [0, 0, 0, 0]
    return (final, relative, pad)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assert sha(FONT.read_bytes()) == '1d4dc4b757c07034e2412d6edf48f54f94ec7172d4deb3b90a3e4fc9dcb94f5d'
    assert PILLOW_VERSION == '13.0.0' and features.version('freetype2') == '2.14.3'
    approved = REPORT / '字体预览/B重栅格化_v2/B重栅格化_新版十字对比.png'
    assert sha(approved.read_bytes()) == 'd730e5b5e7010c09199dbc2a16b1197f96333665d4d6a4fd9af8f691e11fb13c'
    original = (WORK / 'decoded/font/MIDDLE.HFD').read_bytes()
    info = inspect_lfd(original)
    lookup = list(struct.unpack_from('<12844H', original, 12))
    reverse = collections.defaultdict(list)
    mapping = {}
    converter_used = set()
    for lead in [0] + list(range(129, 160)) + list(range(224, 253)):
        for trail in range(32 if lead == 0 else 64, 253):
            if lead and trail == 127:
                continue
            raw = bytes([trail]) if not lead else bytes([lead, trail])
            code = int.from_bytes(raw, 'big')
            try:
                index = lookup_index(code)
                char = raw.decode('cp932')
                if len(char) != 1 or index >= len(lookup) or lookup[index] == 65535:
                    continue
            except (ValueError, UnicodeDecodeError):
                continue
            gid = lookup[index]
            reverse[gid].append(char)
            converter_used.add(ccc_index(code))
            mapping.setdefault(char, {'bytes': raw.hex(), 'lookup': index, 'glyph_id': gid, 'original': True})
    assert set(reverse) == set(range(info['count']))
    ledger = json.loads((WORK / 'translation_ledger.json').read_text('utf-8'))
    native = json.loads((WORK / 'native_translation_ledger.json').read_text('utf-8'))
    corpus = ''.join((r['target_frozen'] for r in ledger['records'])) + ''.join((r['target'] for r in native))
    chars = {c for c in corpus if ord(c) >= 128}
    cmap = TTFont(FONT).getBestCmap()
    assert all((ord(c) in cmap for c in chars)), [c for c in chars if ord(c) not in cmap]
    available = []
    for lead in range(240, 253):
        for trail in list(range(64, 127)) + list(range(128, 253)):
            code = lead * 256 + trail
            try:
                index = lookup_index(code)
            except ValueError:
                continue
            ci = ccc_index(code)
            if index < len(lookup) and lookup[index] == 65535 and (ci not in converter_used):
                available.append((code, index, ci))
    next_gid = info['count']
    new_glyph_chars = {}
    converter_edits = []
    elf = (WORK / 'source/EBOOT.ELF').read_bytes()
    for char in sorted(chars):
        if char in mapping:
            continue
        raw = None
        try:
            candidate = char.encode('cp932')
            candidate_code = int.from_bytes(candidate, 'big')
            li = lookup_index(candidate_code)
            ci = ccc_index(candidate_code)
            if len(candidate) == 2 and li < len(lookup) and (lookup[li] == 65535) and (ci not in converter_used):
                raw = candidate
        except (ValueError, UnicodeEncodeError):
            pass
        if raw is None:
            while available:
                code, li, ci = available.pop(0)
                if lookup[li] == 65535 and ci not in converter_used:
                    raw = code.to_bytes(2, 'big')
                    break
            assert raw is not None, 'Native glyph/alias capacity exhausted'
        converter_used.add(ci)
        mapping[char] = {'bytes': raw.hex(), 'lookup': li, 'glyph_id': next_gid, 'original': False, 'converter_index': ci}
        lookup[li] = next_gid
        new_glyph_chars[next_gid] = char
        table_offset = CONVERSION_TABLE_OFFSET + ci * 2
        before = struct.unpack_from('<H', elf, table_offset)[0]
        if before != ord(char):
            converter_edits.append({'code_bytes': raw.hex(), 'char': char, 'file_offset': table_offset, 'original_u16': before, 'target_u16': ord(char)})
        next_gid += 1
    (WORK / 'glyph_map.json').write_text(json.dumps(mapping, ensure_ascii=False, indent=2), 'utf-8')
    (WORK / 'ccc_table_edits.json').write_text(json.dumps(converter_edits, ensure_ascii=False, indent=2), 'utf-8')
    face = ImageFont.truetype(str(FONT), 128)
    template = (WORK / 'decoded/font/MIDDLE_00.GIM').read_bytes()
    _, meta = read_gim(template)
    pages = []
    records = []
    evidence = []
    page, x, y, row_height = (-1, 128, 128, 0)
    for gid in range(next_gid):
        old = info['records'][gid] if gid < info['count'] else None
        char = new_glyph_chars.get(gid)
        if char is None:
            char = next((c for c in reverse[gid] if ord(c) in cmap), None)
        if char is None:
            assert old is not None
            source_page = read_gim((WORK / f'decoded/font/MIDDLE_{old[0]:02d}.GIM').read_bytes())[0]
            glyph = source_page.crop(old[4:8]).getchannel('A')
            crop_x = 0
            bbox = list(glyph.getbbox() or (0, 0, 0, 0))
            left, body, right = old[1:4]
            status = 'unreferenced_private_native_glyph_retained'
        else:
            image, bbox, pad = raster(char, face, meta['palette'])
            if not (bbox[1] >= 0 and bbox[3] <= 20):
                assert old is not None and char not in chars, (char, bbox)
                source_page = read_gim((WORK / f'decoded/font/MIDDLE_{old[0]:02d}.GIM').read_bytes())[0]
                glyph = source_page.crop(old[4:8]).getchannel('A')
                crop_x = 0
                left, body, right = old[1:4]
                status = 'unreferenced_native_accent_retained_no_vertical_bearing'
            else:
                crop_x = min(0, bbox[0])
                width = max(bbox[2], old[6] - old[4] if old else 16) - crop_x
                height = max(16, bbox[3])
                glyph = image.crop((pad + crop_x, pad, pad + crop_x + width, pad + height))
                assert sum(glyph.tobytes()) == sum(image.tobytes()), (char, bbox, 'clipping')
                if old:
                    left, body, right = (old[1] + crop_x, old[2], old[3] - crop_x)
                else:
                    left, body, right = (crop_x, 16, -crop_x)
                status = 'approved_raster'
        if status != 'approved_raster':
            glyph = quantize(glyph, meta['palette'])
            status += '_requantized_to_template_palette'
        width, height = glyph.size
        assert width <= 30 and height <= 24
        if x + width > 128:
            x = 0
            y += row_height + 1
            row_height = 0
        if y + height > 128:
            page += 1
            pages.append(Image.new('L', (128, 128)))
            x, y, row_height = (0, 0, 0)
        assert page < 127
        pages[page].paste(glyph, (x, y))
        descriptor = (page, left, body, right, x, y, x + width, y + height)
        records.append(descriptor)
        assert not old or sum(descriptor[1:4]) == sum(old[1:4])
        evidence.append({'glyph_id': gid, 'char': char, 'record': descriptor, 'ink_bbox': bbox, 'pixel_alpha_sha256': sha(glyph.tobytes()), 'crop_x': crop_x, 'status': status})
        x += width + 1
        row_height = max(row_height, height)
        if gid and gid % 1000 == 0:
            print('Raster glyphs', gid, 'pages', len(pages), flush=True)
    rebuilt = bytearray(original[:info['names_start']])
    rebuilt[5] = len(pages)
    struct.pack_into('<H', rebuilt, 10, next_gid)
    struct.pack_into('<12844H', rebuilt, 12, *lookup)
    for i in range(len(pages)):
        rebuilt.extend(f'middle_{i:02d}'.encode('ascii').ljust(32, b'\x00'))
    for descriptor in records:
        rebuilt.extend(struct.pack('<4b4h', *descriptor))
    (OUT / 'MIDDLE.HFD').write_bytes(lzss(bytes(rebuilt)))
    for i, atlas in enumerate(pages):
        data = write_gim_pixels(template, atlas)
        (OUT / f'MIDDLE_{i:02d}.GIM').write_bytes(lzss(data))
    read_hfd = unpack_lzss((OUT / 'MIDDLE.HFD').read_bytes())
    read_info = inspect_lfd(read_hfd)
    atlases = [read_gim(unpack_lzss((OUT / f'MIDDLE_{i:02d}.GIM').read_bytes()))[0] for i in range(len(pages))]
    for item in evidence:
        desc = read_info['records'][item['glyph_id']]
        assert list(desc) == list(item['record'])
        glyph = atlases[desc[0]].crop(desc[4:8]).getchannel('A')
        assert sha(glyph.tobytes()) == item['pixel_alpha_sha256'], (item, sorted(set(glyph.tobytes())))
    approved_matches = []
    for sample_dir in ('S8_clear_phase', 'S8_clear_phase_dense'):
        folder = REPORT / f'字体预览/B重栅格化_v2/{sample_dir}'
        sample_hfd = unpack_lzss((folder / 'MIDDLE.HFD').read_bytes())
        sample_info = inspect_lfd(sample_hfd)
        sample_atlas = read_gim(unpack_lzss((folder / 'MIDDLE_67.GIM').read_bytes()))[0]
        sample_chars = '世界未来相思心中明月' if sample_dir == 'S8_clear_phase' else '警機組織選'
        for char in sample_chars:
            gid = mapping[char]['glyph_id']
            a, b = (sample_info['records'][gid], records[gid])
            before = sample_atlas.crop(a[4:8])
            after = atlases[b[0]].crop(b[4:8])
            assert before.size == after.size and before.tobytes() == after.tobytes(), char
            assert a[1:4] == b[1:4], char
            approved_matches.append(char)
    for char in chars:
        entry = mapping[char]
        actual_id = struct.unpack_from('<H', read_hfd, 12 + 2 * lookup_index(int(entry['bytes'], 16)))[0]
        assert actual_id == entry['glyph_id']
        desc = records[actual_id]
        if not char.isspace():
            assert atlases[desc[0]].crop(desc[4:8]).getchannel('A').getbbox(), char
    preview_chars = '世界未来相思心中明月，。！？gjpqy警機組織選'
    preview = Image.new('RGBA', (480, 66), (38, 43, 55, 255))
    cursor, row = (8, 5)
    for char in preview_chars:
        entry = mapping[char]
        desc = records[entry['glyph_id']]
        if cursor + 24 > preview.width:
            cursor, row = (8, row + 28)
        preview.alpha_composite(atlases[desc[0]].crop(desc[4:8]), (cursor + desc[1], row))
        cursor += sum(desc[1:4])
    preview.resize((1440, 198), Image.Resampling.NEAREST).save(REPORT / '字体预览/完整字库_边界回读_v1.png')
    report = {'status': 'PASS_NATIVE_RESOURCES_NOT_YET_PACKAGED', 'glyph_count': next_gid, 'pages': len(pages), 'translated_characters': len(chars), 'missing_glyphs': [], 'source_font_sha256': sha(FONT.read_bytes()), 'config': CONFIG, 'nominal_px': 16, 'baseline_px': 14, 'cropped_ink': 0, 'approved_15_glyph_pixels_and_advances_identical': approved_matches, 'placement_evidence': '0xB9B4..0xBA10 and 0xBF14..0xBF68: top=Y+nominal-scale*nominal; bitmap height affects lower quad only', 'ccc_conversion_edits': len(converter_edits), 'conversion_table_evidence': '0x2E1B0 HI16/LO16 relocations target segment1; base offset0x424 -> file0x15A924', 'pillow': PILLOW_VERSION, 'freetype': features.version('freetype2'), 'runtime_tested': False, 'glyphs': evidence}
    (REPORT / '完整字库静态核验_v1.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    print({k: v for k, v in report.items() if k != 'glyphs'})
    record(f'完整B字库已生成并原生回读：{next_gid}字形/{len(pages)}页，译文缺字零，量化轮廓裁切零；批准15字像素和advance逐字相同。逗号/Latin下伸部通过扩展存储保留共同基线，未缩字号。尚未封包与运行。')
if __name__ == '__main__':
    main()
