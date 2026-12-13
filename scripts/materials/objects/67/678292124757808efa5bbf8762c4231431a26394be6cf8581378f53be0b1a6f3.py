"""Native FNT sample-only approval previews; does not build a game patch."""
from __future__ import annotations
import _ptp_source_config_54f3a0874c as _ptp_config
import collections
import hashlib
import json
import shutil
import struct
import sys
from pathlib import Path
from hyakki_intake import REPORT, WORK, progress, save_json, sha256
sys.path.insert(0, str(WORK / 'python_deps'))
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
SHARED = Path(_ptp_config.value('input_ca8fa496e4'))
PREVIEW = REPORT / '字体预览_v1'
ORIGINAL_TEXT = '百鬼夜行龍田宮前慎二'
CHINESE_TEXT = '百鬼夜行龙田宫前慎二'
FACES = _ptp_config.value('text_mapping_f235ce03ee')

def read_fnt(blob: bytes) -> dict:
    depth, size, count = struct.unpack_from('<BBH', blob)
    assert depth == 4
    buckets = struct.unpack_from('<16H', blob, 4)
    assert sum(buckets) == count
    glyphs = {}
    current_bucket = 0
    consumed_bucket = 0
    for index in range(count):
        while consumed_bucket == buckets[current_bucket]:
            current_bucket += 1
            consumed_bucket = 0
        consumed_bucket += 1
        position = 36 + index * 10
        cp, advance, width, height, left, top = struct.unpack_from('<H5b', blob, position)
        pointer = int.from_bytes(blob[position + 7:position + 10], 'little')
        length = (width * height + 1) // 2
        assert cp & 15 == current_bucket
        assert width > 0 and height > 0 and (pointer + length <= len(blob))
        assert cp not in glyphs
        payload = blob[pointer:pointer + length]
        glyphs[cp] = {'cp': cp, 'advance': advance, 'width': width, 'height': height, 'left': left, 'top': top, 'payload': payload, 'record': blob[position:position + 10], 'offset': pointer}
    ordered = list(glyphs.values())
    assert ordered[0]['offset'] == 36 + count * 10
    for index, glyph in enumerate(ordered):
        end = ordered[index + 1]['offset'] if index + 1 < count else len(blob)
        assert end - glyph['offset'] == len(glyph['payload'])
    return {'size': size, 'depth': depth, 'buckets': list(buckets), 'glyphs': glyphs}

def write_fnt(size: int, glyphs: list[dict]) -> bytes:
    glyphs = sorted(glyphs, key=lambda glyph: (glyph['cp'] & 15, glyph['cp']))
    counts = collections.Counter((glyph['cp'] & 15 for glyph in glyphs))
    out = bytearray(struct.pack('<BBH16H', 4, size, len(glyphs), *(counts[i] for i in range(16))))
    pointer = 36 + len(glyphs) * 10
    data = bytearray()
    for glyph in glyphs:
        assert 0 <= pointer < 16777216
        values = [glyph[k] for k in ('advance', 'width', 'height', 'left', 'top')]
        assert all((-128 <= v <= 127 for v in values))
        out.extend(struct.pack('<H5b', glyph['cp'], *values))
        out.extend(pointer.to_bytes(3, 'little'))
        out_length = (glyph['width'] * glyph['height'] + 1) // 2
        assert len(glyph['payload']) == out_length
        data.extend(glyph['payload'])
        pointer += out_length
    return bytes(out + data)

def decode_mask(glyph: dict) -> Image.Image:
    values = []
    for byte in glyph['payload']:
        values.extend((byte >> 4, byte & 15))
    return Image.frombytes('L', (glyph['width'], glyph['height']), bytes((value * 17 for value in values[:glyph['width'] * glyph['height']])))

def raster_glyph(font_path: Path, character: str, size: int, baseline: int, advance: int) -> dict:
    supersampling = 8
    font = ImageFont.truetype(str(font_path), size * supersampling)
    span = max(size * 4, 80)
    origin_x = size
    mask = Image.new('L', (span * supersampling, span * supersampling))
    painter = ImageDraw.Draw(mask)
    painter.text((origin_x * supersampling, baseline * supersampling), character, font=font, fill=255, anchor='ls', stroke_width=0)
    native = mask.resize((span, span), Image.Resampling.LANCZOS)
    quantized = native.point(lambda value: min(15, (value + 8) // 17) * 17)
    bounds = quantized.getbbox()
    assert bounds is not None, f'Blank required preview character {character!r}'
    left, top, right, bottom = bounds
    cropped = quantized.crop(bounds)
    pixels = list(cropped.get_flattened_data())
    payload = bytearray()
    for index in range(0, len(pixels), 2):
        high = pixels[index] // 17
        low = pixels[index + 1] // 17 if index + 1 < len(pixels) else 0
        payload.append(high << 4 | low)
    assert left > 0 and top > 0 and (right < span) and (bottom < span)
    return {'cp': ord(character), 'advance': advance, 'width': cropped.width, 'height': cropped.height, 'left': left - origin_x, 'top': top, 'payload': bytes(payload)}

def independent_native_readback(blob: bytes, text: str) -> dict:
    """Independent scalar implementation of native lookup 0x1177c and source bit order.

    It deliberately does not use read_fnt/decode_mask. Rendering is CPU preview,
    not an emulator/game execution or a claim about final GPU/UI scaling.
    """
    count = int.from_bytes(blob[2:4], 'little')
    counts = [int.from_bytes(blob[4 + i * 2:6 + i * 2], 'little') for i in range(16)]
    assert count == sum(counts)
    pen = 0
    positions = []
    pixels = []
    for character in text:
        cp = ord(character)
        bucket = cp & 15
        begin = sum(counts[:bucket])
        lo, hi = (0, counts[bucket] - 1)
        record = None
        while lo <= hi:
            middle = (lo + hi) // 2
            offset = 36 + (begin + middle) * 10
            stored_cp = int.from_bytes(blob[offset:offset + 2], 'little')
            if stored_cp == cp:
                record = blob[offset:offset + 10]
                break
            if stored_cp < cp:
                lo = middle + 1
            else:
                hi = middle - 1
        assert record is not None, f'Native binary search misses {character}'
        signed = lambda value: value - 256 if value >= 128 else value
        advance, width, height, left, top = [signed(value) for value in record[2:7]]
        address = record[7] + (record[8] << 8) + (record[9] << 16)
        values = []
        for index in range(width * height):
            packed = blob[address + index // 2]
            value = packed >> 4 if index % 2 == 0 else packed & 15
            values.append(value * 17)
        pixels.append({'character': character, 'x': pen + left, 'y': top, 'width': width, 'height': height, 'pixels': bytes(values)})
        positions.append({'character': character, 'pen': pen, 'advance': advance, 'left': left, 'top': top, 'width': width, 'height': height, 'payload_sha256': sha256(blob[address:address + (width * height + 1) // 2]), 'record_hex': record.hex()})
        pen += advance
    return {'pen_width': pen, 'positions': positions, 'pixels': pixels}

def line_image(blob: bytes, text: str) -> tuple[Image.Image, dict]:
    readback = independent_native_readback(blob, text)
    size = blob[1]
    image = Image.new('RGB', (max(readback['pen_width'] + 16, 16), size + 14), (25, 31, 43))
    for glyph in readback.pop('pixels'):
        mask = Image.frombytes('L', (glyph['width'], glyph['height']), glyph['pixels'])
        image.paste((247, 245, 235), (8 + glyph['x'], 4 + glyph['y']), mask)
    return (image, readback)

def native_font_path(name: str) -> Path:
    manifest = json.loads((REPORT / 'selected_members_by_id.json').read_text(encoding='utf-8'))
    return Path(next((row['path'] for row in manifest if row['name'].lower() == name.lower())))

def archive_font_evidence() -> list[dict]:
    SHARED.mkdir(parents=True, exist_ok=True)
    evidence = []
    for face, config in FACES.items():
        data = config['source'].read_bytes()
        target = SHARED / config['file']
        if target.exists():
            assert target.read_bytes() == data
        else:
            target.write_bytes(data)
        record = {'face': face, 'family': config['family'], 'path': str(target), 'bytes': len(data), 'sha256': sha256(data), 'git_blob_sha1': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest(), 'reused_shared_official_download': True, 'fresh_font_download': False}
        if face in 'ac':
            name = 'serif_semibold_metadata.json' if face == 'a' else 'serif_regular_metadata.json'
            metadata = json.loads((WORK / 'font_search' / name).read_text(encoding='utf-8'))
            assert record['git_blob_sha1'] == metadata['sha'] and len(data) == metadata['size']
            record['online_official_identity_verified'] = True
            record['source_url'] = metadata['html_url']
        else:
            reread = WORK / 'font_search' / 'resource_round_release_readback' / config['file']
            assert reread.read_bytes() == data
            record['source_url'] = 'https://github.com/CyanoHao/Resource-Han-Rounded/releases/tag/v0.990'
            record['official_release_metadata_checked_online'] = True
            record['matches_retained_release_archive'] = True
            record['retained_archive_sha256'] = 'e7005f7b4a7a0b8352d32c4a1358ff47564eb73be7fdb2db00d9f792755e9dc7'
        evidence.append(record)
    for name, source in {'LICENSE-SourceHanSerif.txt': WORK / 'font_search' / 'serif_license.txt', 'LICENSE-ResourceHanRounded.md': WORK / 'font_search' / 'resource_round_license.txt', 'ResourceHanRounded-release.json': WORK / 'font_search' / 'resource_round_release.json', 'official_queries.json': WORK / 'font_search' / 'font_official_queries.json'}.items():
        shutil.copy2(source, SHARED / name)
    save_json(SHARED / '本作字体来源与授权.json', {'fonts': evidence, 'license': 'SIL OFL 1.1', 'selection_basis': "Native FNT A/C serif and B/D rounded, with distinct weights; latest user's closest-style request overrides the earlier workspace's blanket Wenkai preference."})
    return evidence

def main() -> None:
    PREVIEW.mkdir(parents=True, exist_ok=True)
    font_sources = archive_font_evidence()
    rows = [json.loads(line) for line in (REPORT / 'donor_rows.jsonl').read_text(encoding='utf-8').splitlines()]
    damaged = [row for row in rows if '�' in row['translation'] or '�' in row['source']]
    assert len(damaged) == 1 and damaged[0]['id'] == 19070
    correction = _ptp_config.value('text_mapping_6fe49ca51b')
    save_json(REPORT / 'translation_corruption_review.json', correction)
    repertoire = set((REPORT / 'preview_conservative_repertoire.txt').read_text(encoding='utf-8'))
    repertoire.discard('�')
    repertoire.update(correction['after'])
    required = sorted((ord(character) for character in repertoire if not character.isspace()))
    coverage = []
    for face, config in FACES.items():
        path = SHARED / config['file']
        font = TTFont(path)
        cmap = font.getBestCmap()
        missing = [chr(cp) for cp in required if cp not in cmap or cmap[cp] in {'.notdef', 'glyph00000'}]
        coverage.append({'face': face, 'font': str(path), 'required_visible_code_points': len(required), 'cmap_missing': missing, 'font_cmap_count': len(cmap), 'font_version': font['name'].getDebugName(5), 'corpus_scope': 'All donor Japanese and Chinese plus extracted KS text and explicit nameplate values. Native UI inventory and final supplements still pending; final native-encoding coverage is not yet asserted.'})
        font.close()
    assert all((not row['cmap_missing'] for row in coverage)), coverage
    save_json(PREVIEW / 'coverage_current_corpus.json', coverage)
    results = []
    source_roundtrips = []
    previews = {}
    for source_metadata in json.loads((REPORT / 'selected_members_by_id.json').read_text(encoding='utf-8')):
        name = source_metadata['name'].lower()
        if not name.endswith('.fnt'):
            continue
        original = Path(source_metadata['path']).read_bytes()
        parsed = read_fnt(original)
        source_roundtrips.append({'file': name, 'source_sha256': sha256(original), 'glyphs': len(parsed['glyphs']), 'exact_roundtrip': write_fnt(parsed['size'], list(parsed['glyphs'].values())) == original})
        assert source_roundtrips[-1]['exact_roundtrip']
        face = name[-5] if name[-5] in FACES else 'a'
        config = FACES[face]
        size = parsed['size']
        if size == 28:
            source_text = '「恥ずかしいっ…！」'
            target_text = '「羞死人了……啊！」'
            assert len(source_text) == len(target_text) == 10
            baseline = 29 if face in 'ac' else 30
        else:
            source_text, target_text = (ORIGINAL_TEXT, CHINESE_TEXT)
            cap_h = parsed['glyphs'][ord('H')]
            baseline = cap_h['top'] + cap_h['height']
        glyphs = []
        for index, character in enumerate(target_text):
            source_glyph = parsed['glyphs'][ord(source_text[index])]
            glyphs.append(raster_glyph(SHARED / config['file'], character, size, baseline, source_glyph['advance']))
        glyphs = list({glyph['cp']: glyph for glyph in glyphs}.values())
        candidate = write_fnt(size, glyphs)
        candidate_file = PREVIEW / 'native_samples' / name
        candidate_file.parent.mkdir(parents=True, exist_ok=True)
        candidate_file.write_bytes(candidate)
        readback = read_fnt(candidate)
        assert write_fnt(size, list(readback['glyphs'].values())) == candidate
        source_image, source_positions = line_image(original, source_text)
        candidate_image, candidate_positions = line_image(candidate_file.read_bytes(), target_text)
        assert source_positions['pen_width'] == candidate_positions['pen_width']
        previews[name] = (source_image, candidate_image)
        results.append({'source_font': name, 'face': face, 'candidate_family': config['family'], 'raster_px': size, 'supersampling': 8, 'extra_bold': 0, 'baked_outline': 0, 'baseline': baseline, 'source_sample': source_text, 'chinese_sample': target_text, 'sample_characters': len(target_text), 'sample_native_fnt': str(candidate_file), 'sample_native_fnt_sha256': sha256(candidate), 'original_font_sha256': sha256(original), 'source_positions': source_positions, 'candidate_positions': candidate_positions, 'native_source_order': 'High nibble first, continuous across rows, proven at VA 0x119f4–0x11a7c', 'presentation': 'CPU reconstruction from FNT records; neutral foreground/background, native raster 1:1, enlarged copies nearest-neighbor. Surface/GPU scale not asserted.'})
    save_json(PREVIEW / 'original_font_roundtrips.json', source_roundtrips)
    save_json(PREVIEW / 'native_sample_evidence.json', {'source_fonts': font_sources, 'samples': results, 'font_approval': 'pending', 'patch_produced': False, 'runtime_tested': False})
    label = ImageFont.truetype(_ptp_config.value('input_aef1b24452'), 20)
    small = ImageFont.truetype(_ptp_config.value('input_aef1b24452'), 17)
    bold = ImageFont.truetype(_ptp_config.value('input_61afff1e09'), 26)
    canvas = Image.new('RGB', (1180, 1590), (241, 243, 246))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 24), '百鬼夜行 PSP｜四种字体的实际 FNT 十字对比', font=bold, fill=(20, 29, 44))
    draw.text((28, 65), '原版：百鬼夜行龍田宮前慎二 → 中文：百鬼夜行龙田宫前慎二', font=label, fill=(35, 48, 67))
    draw.text((28, 98), '21px｜小行 1:1，大行 ×3 最近邻｜只制作十字小样，未写入游戏', font=small, fill=(70, 83, 101))
    for index, face in enumerate('abcd'):
        y = 152 + index * 350
        config = FACES[face]
        draw.rounded_rectangle((20, y, 1160, y + 326), radius=15, fill='white')
        draw.text((40, y + 18), f"{config['original']} → {config['family']}", font=label, fill=(17, 39, 61))
        original, candidate = previews[f'font21{face}.fnt']
        for row_index, (title, image) in enumerate((('原版', original), ('拟用中文', candidate))):
            row_y = y + 61 + row_index * 125
            draw.text((42, row_y + 4), title, font=label, fill=(41, 51, 68))
            canvas.paste(image, (150, row_y))
            canvas.paste(image.resize((image.width * 3, image.height * 3), Image.Resampling.NEAREST), (425, row_y))
    draw.text((28, 1560), 'CPU 字库回读预览；保留原生样本步进。游戏运行时描边、UI缩放与画面效果另行核验。', font=small, fill=(70, 83, 101))
    canvas.save(PREVIEW / '01_四种字体_21px_十字对比.png')
    small_canvas = Image.new('RGB', (1150, 3000), (241, 243, 246))
    draw = ImageDraw.Draw(small_canvas)
    draw.text((24, 22), '小字号核对｜原字库与中文 FNT 小样', font=bold, fill=(20, 29, 44))
    draw.text((24, 66), '每组同样十字；左为 1:1 原始像素，右为 ×4 最近邻放大。', font=label, fill=(46, 59, 79))
    y = 120
    for size in (11, 12, 14):
        faces = [''] if size == 12 else list('abcd')
        for face in faces:
            name = f'font{size}{face}.fnt'
            original, candidate = previews[name]
            config = FACES.get(face, FACES['a'])
            draw.text((24, y), f"{name} → {config['family']}  {size}px", font=label, fill=(20, 36, 58))
            y += 35
            for title, image in (('原版', original), ('拟用中文', candidate)):
                draw.text((24, y + 2), title, font=small, fill=(55, 68, 86))
                small_canvas.paste(image, (130, y))
                small_canvas.paste(image.resize((image.width * 4, image.height * 4), Image.Resampling.NEAREST), (350, y))
                y += 100 if size < 14 else 112
            y += 14
    small_canvas = small_canvas.crop((0, 0, 1150, y + 20))
    small_canvas.save(PREVIEW / '02_小字号_11_12_14px_十字对比.png')
    large_canvas = Image.new('RGB', (1210, 1900), (241, 243, 246))
    draw = ImageDraw.Draw(large_canvas)
    draw.text((24, 22), '28px 演出字体｜有限原字库与中文十字小样', font=bold, fill=(20, 29, 44))
    draw.text((24, 65), '原库只有13个字形，另取其实际可用的十字演出短句；每组展示1:1与×3。', font=small, fill=(55, 68, 86))
    y = 115
    for face in 'abcd':
        original, candidate = previews[f'font28{face}.fnt']
        draw.text((24, y), f"font28{face}.fnt → {FACES[face]['family']}", font=label, fill=(20, 36, 58))
        y += 38
        for title, image in (('原版十字', original), ('中文十字', candidate)):
            draw.text((24, y + 5), title, font=small, fill=(55, 68, 86))
            large_canvas.paste(image, (130, y))
            large_canvas.paste(image.resize((image.width * 3, image.height * 3), Image.Resampling.NEAREST), (130, y + 48))
            y += 180
        y += 16
    large_canvas = large_canvas.crop((0, 0, 1210, y + 15))
    large_canvas.save(PREVIEW / '03_28px演出字体_十字对比.png')
    progress(f"18个原版FNT全量读写字节一致；已生成全部尺寸/样式的实际FNT十字中文小样并独立回读。当前原文/译库/显式名札有效非空白用字{len(required)}{_ptp_config.value('text_data_7565154fed')}")
    print(json.dumps({'preview': str(PREVIEW), 'native_font_samples': len(results), 'coverage': coverage}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
