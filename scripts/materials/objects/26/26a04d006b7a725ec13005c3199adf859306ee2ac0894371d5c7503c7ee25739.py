"""Sample-only native font revision: fix bearings and thicken horizontal strokes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import math
import shutil
import struct
import sys
import unicodedata
from intake import WORK, REPORT, record
sys.path.insert(0, str(WORK / 'pydeps'))
from PIL import Image, ImageChops, ImageDraw, ImageFont, __version__ as PILLOW_VERSION, features
from build_font import lzss
from build_resources import read_pack, sampled_crc
from inspect_native import unpack_lzss
from native_font import read_gim, inspect_lfd
from make_font_preview import write_gim_pixels
from refine_b_raster import FONT, quantize
OUT = REPORT / '字体预览/标点横画修订_v0.1.1_preview1'
NATIVE = OUT / 'native_samples'
BASE_ZIP = Path(_ptp_config.value('input_87fa1fed6a'))
TEN = '系统数据正在检查继续'
PUNCT = '“”‘’，。！？：；'
SENTENCES = ['“Memory Stick Duo”插槽正在检查。', '“存储媒体”中不存在系统数据，', '无法读取系统数据。', '要直接继续游戏吗？', '「明天见！」（真的……？）']
CHECKS = '一二三十未无上正，。！？：；……——「」『』【】《》ABCWMWim0123456789gjpqy警察機構鬱響鐘翻译读'
BASE_FONT_HASH = 'd49eb3f36fc5910b1586cd7e6c2aea3ddb5a958278989e15b83a375006b341f4'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def revised_raster(char, face, palette):
    samples, pad, side = (8, 6, 32)
    image = Image.new('L', ((side + 2 * pad) * samples, (side + 2 * pad) * samples))
    ImageDraw.Draw(image).text(((pad + 0.25) * samples, (pad + 14) * samples), char, font=face, fill=255, anchor='ls')
    expanded = image.copy()
    for dy in range(1, 5):
        shifted = Image.new('L', image.size)
        shifted.paste(image, (0, dy))
        expanded = ImageChops.lighter(expanded, shifted)
    low = expanded.resize((side + 2 * pad, side + 2 * pad), Image.Resampling.BOX)
    lut = []
    for value in range(256):
        alpha = (value / 255) ** 0.96
        alpha += alpha * (1 - alpha) * (alpha - 0.5)
        lut.append(round(max(0, min(1, alpha)) * 255))
    final = quantize(low.point(lut), palette)
    box = final.getbbox()
    assert box, char
    return (final, (box[0] - pad, box[1] - pad, box[2] - pad, box[3] - pad), pad)

def assemble(members):
    names = sorted(members, key=lambda n: __import__('zlib').crc32(n.upper().encode('cp932')))
    align16 = lambda n: (n + 15) // 16 * 16
    blob = bytearray(align16(12 + len(names) * 144))
    blob[:12] = b'PACK' + struct.pack('<II', len(names), 0)
    import zlib
    for i, name in enumerate(names):
        data = members[name]
        offset = align16(len(blob))
        blob.extend(bytes(offset - len(blob)))
        blob.extend(data)
        row = struct.pack('<4I', sampled_crc(data), zlib.crc32(name.upper().encode('cp932')), offset, len(data))
        row += name.encode('cp932').ljust(128, b'\x00')
        blob[12 + 144 * i:12 + 144 * (i + 1)] = row
    struct.pack_into('<I', blob, 8, sampled_crc(blob[12:12 + len(names) * 144]))
    return bytes(blob)

def main():
    assert len(TEN) == len(PUNCT) == 10
    assert not NATIVE.exists() or not any(NATIVE.iterdir()), 'Keep earlier preview bytes'
    OUT.mkdir(parents=True, exist_ok=True)
    NATIVE.mkdir(exist_ok=True)
    assert sha(BASE_ZIP.read_bytes()) == 'b14f3358df80a0730b7466ff06a24ba3410f15f2561ac487d9b82dd1cd658154'
    base = (WORK / 'build/resources_v1/FONT.BIN').read_bytes()
    assert sha(base) == BASE_FONT_HASH
    assert sha(FONT.read_bytes()) == '1d4dc4b757c07034e2412d6edf48f54f94ec7172d4deb3b90a3e4fc9dcb94f5d'
    assert PILLOW_VERSION == '13.0.0' and features.version('freetype2') == '2.14.3'
    mapping = json.loads((WORK / 'glyph_map.json').read_text('utf-8'))
    members = {r['name']: base[r['offset']:r['offset'] + r['size']] for r in read_pack(base)}
    decoded = {name: unpack_lzss(data) for name, data in members.items()}
    current = inspect_lfd(decoded['MIDDLE.HFD'])
    original = inspect_lfd((WORK / 'decoded/font/MIDDLE.HFD').read_bytes())
    old_pages = [read_gim((WORK / f'decoded/font/MIDDLE_{i:02d}.GIM').read_bytes())[0] for i in range(original['pages'])]
    current_pages = [read_gim(decoded[f'MIDDLE_{i:02d}.GIM'])[0] for i in range(current['pages'])]
    template = decoded['MIDDLE_00.GIM']
    palette = read_gim(template)[1]['palette']
    face = ImageFont.truetype(str(FONT), 128)
    sample = ''.join(dict.fromkeys(TEN + PUNCT + ''.join(SENTENCES) + CHECKS)).replace(' ', '')
    assert all((c in mapping for c in sample)), [c for c in sample if c not in mapping]
    records = list(current['records'])
    extra_pages = []
    x, y, row_height = (128, 128, 0)
    evidence = []
    seen = set()
    for char in sample:
        gid = mapping[char]['glyph_id']
        if gid in seen:
            continue
        seen.add(gid)
        before = current['records'][gid]
        rendered, box, pad = revised_raster(char, face, palette)
        assert 0 <= box[1] < box[3] <= 20, (char, box, 'unsupported vertical bearing')
        advance = sum(before[1:4])
        if 33 <= ord(char) <= 126:
            crop_x = min(0, box[0])
            advance = max(math.ceil(face.getlength(char) / 8), box[2])
            left, body, right = (crop_x, advance, -crop_x)
            rule = 'natural_latin_advance_and_bearing'
        elif unicodedata.category(char).startswith('P') or char in '…—－':
            crop_x = box[0]
            if gid < original['count']:
                source = original['records'][gid]
                source_box = old_pages[source[0]].crop(source[4:8]).getchannel('A').getbbox()
                left = source[1] + (source_box[0] if source_box else 0)
            else:
                left = box[0]
            left = min(left, max(0, advance - (box[2] - box[0])))
            body = before[2]
            right = advance - left - body
            rule = 'native_punctuation_ink_anchor_once'
        else:
            crop_x = min(0, box[0])
            left, body, right = before[1:4]
            rule = 'existing_han_advance_and_bearing'
        width = max(1, box[2] - crop_x)
        height = max(16, box[3])
        if rule == 'existing_han_advance_and_bearing':
            width = max(width, before[6] - before[4])
        glyph = rendered.crop((pad + crop_x, pad, pad + crop_x + width, pad + height))
        assert sum(glyph.tobytes()) == sum(rendered.tobytes()), (char, 'cropped ink')
        if x + width > 128:
            x, y, row_height = (0, y + row_height + 1, 0)
        if y + height > 128:
            extra_pages.append(Image.new('L', (128, 128)))
            x, y, row_height = (0, 0, 0)
        page_id = current['pages'] + len(extra_pages) - 1
        assert page_id < 127
        extra_pages[-1].paste(glyph, (x, y))
        after = (page_id, left, body, right, x, y, x + width, y + height)
        assert all((-128 <= v < 128 for v in after[:4]))
        records[gid] = after
        evidence.append({'char': char, 'glyph_id': gid, 'old_record': before, 'new_record': after, 'advance_before': sum(before[1:4]), 'advance_after': sum(after[1:4]), 'crop_x': crop_x, 'ink_bbox': box, 'placement_rule': rule, 'clipped_pixels': 0, 'alpha_sha256': sha(glyph.tobytes())})
        x += width + 1
        row_height = max(row_height, height)
    hfd = bytearray(decoded['MIDDLE.HFD'][:current['records_start']])
    hfd[5] += len(extra_pages)
    for page_id in range(current['pages'], current['pages'] + len(extra_pages)):
        hfd.extend(f'middle_{page_id:02d}'.encode('ascii').ljust(32, b'\x00'))
    for descriptor in records:
        hfd.extend(struct.pack('<4b4h', *descriptor))
    members['MIDDLE.HFD'] = lzss(bytes(hfd))
    for i, page in enumerate(extra_pages, current['pages']):
        members[f'MIDDLE_{i:02d}.GIM'] = lzss(write_gim_pixels(template, page))
    sample_pack = assemble(members)
    (NATIVE / 'FONT.sample_only.BIN').write_bytes(sample_pack)
    back_members = {r['name']: unpack_lzss(sample_pack[r['offset']:r['offset'] + r['size']]) for r in read_pack(sample_pack)}
    back_font = inspect_lfd(back_members['MIDDLE.HFD'])
    back_pages = [read_gim(back_members[f'MIDDLE_{i:02d}.GIM'])[0] for i in range(back_font['pages'])]
    for item in evidence:
        r = back_font['records'][item['glyph_id']]
        assert list(r) == list(item['new_record'])
        assert sha(back_pages[r[0]].crop(r[4:8]).getchannel('A').tobytes()) == item['alpha_sha256']
    assert all((back_font['records'][i] == r for i, r in enumerate(current['records']) if i not in seen))
    for name, data in decoded.items():
        if name != 'MIDDLE.HFD':
            assert data == back_members[name]

    def draw_line(text, font, pages, ink='#151515', width=480, height=25):
        image = Image.new('RGBA', (width, height), '#c7c3c3')
        cursor = 3
        for c in text:
            if c == ' ':
                cursor += 8
                continue
            desc = font['records'][mapping[c]['glyph_id']]
            mask = pages[desc[0]].crop(desc[4:8]).getchannel('A')
            glyph = Image.new('RGBA', mask.size, ink)
            glyph.putalpha(mask)
            image.alpha_composite(glyph, (cursor + desc[1], 3))
            cursor += sum(desc[1:4])
        assert cursor <= width, (text, cursor, width)
        return image.convert('RGB')
    caption = ImageFont.truetype(str(FONT), 24)
    small = ImageFont.truetype(str(FONT), 20)
    canvas = Image.new('RGB', (1320, 1580), '#eef0f3')
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 15), '标点定位与横画加粗预览（实际字库回读，非游戏截图）', font=caption, fill='#172134')
    draw.text((24, 53), '沿用B字体：思源宋体 SC Medium，名义16px；横画增加0.50px覆盖，竖画宽度不扩张。', font=small, fill='#26354a')
    draw.text((24, 87), '消除标点重复偏移；英文按当前字体自然字宽前进。下方放大均为最近邻，不再平滑。', font=small, fill='#26354a')
    y = 132
    for title, text in [('十字对比：系统数据正在检查继续', TEN), ('标点对比：引号、逗句号、问叹号与冒分号', PUNCT)]:
        draw.text((24, y), title, font=caption, fill='#172134')
        y += 38
        for label, font, pages in [('当前 v0.1.0', current, current_pages), ('建议调整后', back_font, back_pages)]:
            draw.text((24, y + 18), label, font=small, fill='#26354a')
            sample_img = draw_line(text, font, pages, width=220, height=25)
            canvas.paste(sample_img.resize((880, 100), Image.Resampling.NEAREST), (220, y))
            y += 111
        y += 10
    draw.text((24, y), '连续句对比（上：当前，下：建议调整后；字号与基线相同）', font=caption, fill='#172134')
    y += 42
    for sentence in [SENTENCES[0], SENTENCES[1], '无法读取系统数据。要直接继续游戏吗？', '「明天见！」（真的……？）\u3000——'.replace('\u3000', ' ')]:
        for font, pages in [(current, current_pages), (back_font, back_pages)]:
            image = draw_line(sentence, font, pages, width=480, height=26)
            canvas.paste(image.resize((1056, 57), Image.Resampling.NEAREST), (220, y))
            y += 62
        y += 10
    draw.text((24, y), '16px原尺寸回读（建议调整后）：', font=small, fill='#26354a')
    canvas.paste(draw_line(TEN + '，。！？', back_font, back_pages, width=480, height=25), (380, y + 3))
    y += 48
    draw.text((24, y), '密字与英文下伸部检查（建议调整后）：', font=small, fill='#26354a')
    image = draw_line('警察機構鬱響鐘翻译读 gjpqy WMW', back_font, back_pages, width=420, height=26)
    canvas.paste(image.resize((1050, 65), Image.Resampling.NEAREST), (220, y + 34))
    y += 110
    draw.text((24, y), '当前只生成样字预览，尚未制作或覆盖新版补丁。', font=small, fill='#26354a')
    canvas.crop((0, 0, 1320, y + 44)).save(OUT / '标点与横画_调整前后.png')
    feedback = REPORT / '用户反馈/20261206_标点横画'
    feedback.mkdir(parents=True, exist_ok=True)
    screenshot_paths = [Path(_ptp_config.value('input_60caf843c2')), Path(_ptp_config.value('input_5513727823'))]
    screenshots = []
    for i, src in enumerate(screenshot_paths, 1):
        dst = feedback / f'用户截图_{i}.png'
        if not dst.exists():
            shutil.copyfile(src, dst)
        assert sha(src.read_bytes()) == sha(dst.read_bytes())
        screenshots.append({'path': str(dst), 'sha256': sha(dst.read_bytes())})
    freeze_names = ['translation_ledger.json', 'translation_layout.json', 'native_translation_ledger.json', 'glyph_map.json', 'build/native_v1/EBOOT.BIN', 'build/native_v1/EBOOT.edited.ELF', 'build/release_inputs/payload.zip']
    report = {'status': 'NATIVE_SAMPLE_PREVIEW_AWAITING_USER_APPROVAL', 'version': '0.1.1-preview1', 'baseline_release': str(BASE_ZIP), 'baseline_release_sha256': sha(BASE_ZIP.read_bytes()), 'baseline_font_sha256': BASE_FONT_HASH, 'font_source_sha256': sha(FONT.read_bytes()), 'font_family': '思源宋体 SC Medium 2.003', 'font_family_changed': False, 'nominal_px': 16, 'baseline_px': 14, 'coverage': 'Same source face and mapping as v0.1.0, zero missing glyphs for frozen translation corpus; full revised bake still pending', 'parameters': {'samples': 8, 'filter': 'BOX', 'gamma': 0.96, 'contrast': 1.0, 'phase_x': 0.25, 'vertical_coverage_expansion_px': 0.5, 'expansion_direction': 'downward', 'horizontal_expansion_px': 0}, 'root_causes': ["Punctuation's new internal left bearing was added a second time to the native descriptor inset", 'New Latin bitmaps were wider than unchanged old advance, causing visible English overlaps', 'Small Song-style horizontal strokes have low coverage after native palette quantization'], 'sample_pack': str(NATIVE / 'FONT.sample_only.BIN'), 'sample_pack_sha256': sha(sample_pack), 'sample_glyphs': len(evidence), 'sample_ink_clipping': 0, 'sample_native_roundtrip': True, 'non_sample_records_and_atlas_bytes_unchanged': True, 'sample_evidence': evidence, 'frozen_files': {n: sha((WORK / n).read_bytes()) for n in freeze_names}, 'user_screenshots': screenshots, 'runtime_tested': False, 'preview_is_game_screenshot': False, 'subsequent_work_after_approval': ['Full revised font bake and palette/lookup/clipping audit', 'Remeasure text and repair only necessary soft wraps; flattened wording stays identical', 'Rebuild new versioned patch and independently verify final ZIP and actual ISO'], 'pillow': PILLOW_VERSION, 'freetype': features.version('freetype2')}
    (OUT / '字库修订_预览与冻结.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    (REPORT / '字体缺陷与修订状态_v0.1.1.md').write_text(f"{_ptp_config.value('text_data_570c7ebd20')}{OUT / '标点与横画_调整前后.png'}{_ptp_config.value('text_data_b174a7189e')}", 'utf-8')
    record(f"字体修订预览已完成：{len(evidence)}{_ptp_config.value('text_data_411341a672')}")
    print(json.dumps({'preview': str(OUT / '标点与横画_调整前后.png'), 'sample_glyphs': len(evidence), 'native_roundtrip': True, 'status': report['status']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
