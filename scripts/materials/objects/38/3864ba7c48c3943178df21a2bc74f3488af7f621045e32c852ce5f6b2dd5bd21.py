"""Native-format B raster trials; vector rerasterization, padded clipping checks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from pathlib import Path
import hashlib
import json
import math
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from PIL import Image, ImageDraw, ImageFont, __version__ as PILLOW_VERSION, features
from fontTools.ttLib import TTFont
from native_font import read_gim, glyph_record, inspect_lfd
from make_font_preview import literal_lzss, write_gim_pixels, assemble
from inspect_native import unpack_lzss
from intake import REPORT, record
OUT = REPORT / '字体预览/B重栅格化_v2'
FONT = Path(_ptp_config.value('input_d4f1ced592'))
SAMPLE = '世界未来相思心中明月'
CHECKS = '警察機構鬱響鐘翻譯讀取確認保存選項姓名，。！？「」『』……——０１２３４５６７８９ABCWgjpqy'
TRIALS = {'S4_area': {'samples': 4, 'filter': 'BOX', 'gamma': 1.0, 'contrast': 0.0}, 'S8_area': {'samples': 8, 'filter': 'BOX', 'gamma': 1.0, 'contrast': 0.0}, 'S8_soft_crisp': {'samples': 8, 'filter': 'BOX', 'gamma': 0.92, 'contrast': 0.5}, 'S8_lanczos': {'samples': 8, 'filter': 'LANCZOS', 'gamma': 1.0, 'contrast': 0.0}, 'S8_clear': {'samples': 8, 'filter': 'BOX', 'gamma': 0.96, 'contrast': 1.0}, 'S8_clear_phase': {'samples': 8, 'filter': 'BOX', 'gamma': 0.96, 'contrast': 1.0, 'phase_x': 0.25}}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def quantize(alpha, palette):
    lut = [palette[min(range(16), key=lambda k: abs(palette[k][3] - value))][3] for value in range(256)]
    return alpha.point(lut)

def raster(char, config, palette):
    samples = config['samples']
    pad = 6
    side = 32
    hi = Image.new('L', ((side + 2 * pad) * samples, (side + 2 * pad) * samples))
    face = ImageFont.truetype(str(FONT), 16 * samples)
    draw = ImageDraw.Draw(hi)
    draw.text(((pad + config.get('phase_x', 0)) * samples, (pad + 14) * samples), char, font=face, fill=255, anchor='ls')
    low = hi.resize((side + 2 * pad, side + 2 * pad), getattr(Image.Resampling, config['filter']))
    lut = []
    for v in range(256):
        a = (v / 255) ** config['gamma']
        a += config['contrast'] * a * (1 - a) * (a - 0.5)
        lut.append(round(max(0, min(1, a)) * 255))
    transformed = low.point(lut)
    final = quantize(transformed, palette)
    bbox = final.getbbox()
    assert bbox is not None, char
    relative = [bbox[0] - pad, bbox[1] - pad, bbox[2] - pad, bbox[3] - pad]
    return (final, relative, pad)

def write_trial(key, config, hfd, originals, sample=SAMPLE):
    stage = OUT / key
    stage.mkdir(parents=True, exist_ok=True)
    original_info = inspect_lfd(hfd)
    page_id = original_info['pages']
    assert page_id == 67 and page_id < 127
    template = (WORK / 'decoded/font/MIDDLE_00.GIM').read_bytes()
    _, meta = read_gim(template)
    atlas = Image.new('L', (128, 128))
    old_records = hfd[original_info['records_start']:]
    records = bytearray(old_records)
    samples = []
    for number, char in enumerate(sample):
        glyph_id, old = glyph_record(hfd, char)
        rendered, bbox, pad = raster(char, config, meta['palette'])
        fits = bbox[0] >= 0 and bbox[1] >= 0 and (bbox[3] <= 16)
        width = max(old[6] - old[4], bbox[2])
        x = number % 5 * 24
        y = number // 5 * 24
        if not fits:
            return {'status': 'REJECTED_CLIPPING', 'char': char, 'bbox': bbox, 'config': config}
        assert width <= 22
        glyph = rendered.crop((pad, pad, pad + width, pad + 16))
        assert sum(glyph.tobytes()) == sum(rendered.tobytes()), (key, char, bbox)
        atlas.paste(glyph, (x, y))
        new = (page_id, old[1], old[2], old[3], x, y, x + width, y + 16)
        struct.pack_into('<4b4h', records, glyph_id * 12, *new)
        samples.append({'char': char, 'glyph_id': glyph_id, 'old_record': old, 'new_record': new, 'padded_ink_bbox': bbox, 'cropping_loss': 0})
    rebuilt = bytearray(hfd[:original_info['records_start']])
    rebuilt[5] += 1
    name = b'middle_67\x00'.ljust(32, b'\x00')
    rebuilt.extend(name)
    rebuilt.extend(records)
    path_hfd = stage / 'MIDDLE.HFD'
    path_gim = stage / 'MIDDLE_67.GIM'
    decoded_gim = write_gim_pixels(template, atlas)
    path_hfd.write_bytes(literal_lzss(bytes(rebuilt)))
    path_gim.write_bytes(literal_lzss(decoded_gim))
    read_hfd = unpack_lzss(path_hfd.read_bytes())
    read_info = inspect_lfd(read_hfd)
    read_atlas, read_meta = read_gim(unpack_lzss(path_gim.read_bytes()))
    assert read_meta['palette'] == meta['palette']
    assert read_atlas.getchannel('A').tobytes() == atlas.tobytes()
    assert read_hfd[12:original_info['names_start']] == hfd[12:original_info['names_start']]
    edited = {x['glyph_id'] for x in samples}
    for i in range(original_info['count']):
        before = old_records[i * 12:i * 12 + 12]
        after = read_hfd[read_info['records_start'] + i * 12:read_info['records_start'] + i * 12 + 12]
        if i not in edited:
            assert before == after
        else:
            assert before[1:4] == after[1:4]
    glyphs = []
    total_ink = 0
    for item in samples:
        glyph_id, desc = glyph_record(read_hfd, item['char'])
        assert list(desc) == list(item['new_record'])
        _, _, _, _, x0, y0, x1, y1 = desc
        image = read_atlas.crop((x0, y0, x1, y1))
        glyphs.append(image)
        item['pixel_sha256'] = digest(image.tobytes())
        item['metric_sha256'] = digest(struct.pack('<4b4h', *desc))
        item['alpha_sum_pixels'] = sum(image.getchannel('A').tobytes()) / 255
        total_ink += item['alpha_sum_pixels']
    strip = assemble(glyphs)
    strip.save(stage / 'readback_ten.png')
    return {'status': 'PASS', 'config': config, 'samples': samples, 'alpha_sum_pixels': total_ink, 'sample_hfd_sha256': digest(path_hfd.read_bytes()), 'sample_gim_sha256': digest(path_gim.read_bytes()), 'native_cell_height': 16, 'native_baseline': 14, 'lookup_unchanged': True, 'bearings_body_widths_and_advances_unchanged': True, 'palette_unchanged': True, 'untargeted_records_unchanged': True, 'atlas_dimensions_unchanged': True}

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assert digest(FONT.read_bytes()) == '1d4dc4b757c07034e2412d6edf48f54f94ec7172d4deb3b90a3e4fc9dcb94f5d'
    hfd = (WORK / 'decoded/font/MIDDLE.HFD').read_bytes()
    originals = []
    previous = []
    old_clip = []
    for char in SAMPLE:
        _, desc = glyph_record(hfd, char)
        page, left, body, right, x0, y0, x1, y1 = desc
        path = WORK / f'decoded/font/MIDDLE_{page:02d}.GIM'
        originals.append(read_gim(path.read_bytes())[0].crop((x0, y0, x1, y1)))
        old = REPORT / f'字体预览/Medium_原生样字/MIDDLE_{page:02d}.GIM'
        previous.append(read_gim(unpack_lzss(old.read_bytes()))[0].crop((x0, y0, x1, y1)))
        rendered, bbox, pad = raster(char, {'samples': 1, 'filter': 'BOX', 'gamma': 1.0, 'contrast': 0.0}, read_gim(path.read_bytes())[1]['palette'])
        lost = sum(rendered.tobytes()) - sum(rendered.crop((pad, pad, pad + x1 - x0, pad + y1 - y0)).tobytes())
        if lost:
            old_clip.append({'char': char, 'bbox': bbox, 'old_slot': [x1 - x0, y1 - y0], 'alpha_lost': lost})
    results = {}
    styles = [('原字库 MIDDLE / 16 px', assemble(originals)), ('B 初版 / Medium 直接栅格化', assemble(previous))]
    for key, config in TRIALS.items():
        result = write_trial(key, config, hfd, originals)
        results[key] = result
        if result['status'] == 'PASS':
            styles.append((key, Image.open(OUT / key / 'readback_ten.png').convert('RGBA')))
    font = ImageFont.truetype(_ptp_config.value('input_261b669221'), 21)
    small = ImageFont.truetype(_ptp_config.value('input_261b669221'), 17)
    canvas = Image.new('RGB', (1320, 100 + 176 * len(styles)), '#f3f5f8')
    draw = ImageDraw.Draw(canvas)
    draw.text((36, 18), 'B 重新栅格化试验 / 相同 Medium，16 px，原生格式回读', font=font, fill='#182737')
    draw.text((36, 54), '世界未来相思心中明月 · 原尺寸与6倍放大 · 比较格排列', font=small, fill='#4a5b70')
    for i, (name, strip) in enumerate(styles):
        y = 92 + i * 176
        draw.text((36, y), name, font=font, fill='#182737')
        bg = Image.new('RGBA', strip.size, (42, 48, 61, 255))
        bg.alpha_composite(strip)
        canvas.paste(bg.convert('RGB'), (720, y + 2))
        canvas.paste(bg.resize((1200, 120), Image.Resampling.NEAREST).convert('RGB'), (48, y + 40))
    canvas.save(OUT / '内部栅格化试验.png')
    evidence = {'status': 'RASTER_TRIALS_COMPLETE', 'family_selected_by_user': 'B / SourceHanSerifSC-Medium', 'user_requested': 'rerasterize for stroke clarity and smooth edges', 'font_sha256': digest(FONT.read_bytes()), 'pillow_version': PILLOW_VERSION, 'pillow_path': str(sys.modules['PIL'].__file__), 'freetype_version': features.version_module('freetype2'), 'old_preview_clipping': old_clip, 'results': results, 'runtime_tested': False, 'release_built': False}
    (OUT / '栅格化试验核验.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'old_clipping': old_clip, 'results': {k: {x: v for x, v in r.items() if x != 'samples'} for k, r in results.items()}}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
