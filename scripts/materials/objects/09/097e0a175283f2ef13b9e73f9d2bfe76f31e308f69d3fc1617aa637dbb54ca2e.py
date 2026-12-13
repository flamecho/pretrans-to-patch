"""Write tiny native-format samples, independently decode and compare their pixels."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2e42e111e8 as _ptp_config
import argparse
from copy import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parent
FONTS = Path(_ptp_config.value('input_5f3b3eac83'))
sys.path.insert(0, str(WORK))
from inspect_fonts_and_donor import SAMPLE, decode_native, read_uf, write_uf
spec = importlib.util.spec_from_file_location('senjou_native_raster', _ptp_config.value('input_e2ab0038c0'))
raster = importlib.util.module_from_spec(spec)
spec.loader.exec_module(raster)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def source(member):
    path = WORK / 'original_members/SYSTEM/window/font' / member
    blob = path.read_bytes()
    font = read_uf(blob)
    assert write_uf(font) == blob
    scheme = 'utf-8' if member.startswith('utf_') else 'cp932'
    return (blob, font, scheme)

def candidate(member, family, settings, out):
    original, native, scheme = source(member)
    path = FONTS / family
    with TTFont(path) as face:
        cmap = face.getBestCmap()
        assert all((ord(c) in cmap and cmap[ord(c)] != '.notdef' for c in SAMPLE))
    palette = [(255, 255, 255, i * 17) for i in range(16)]
    if native.prefix:
        palette = [(native.prefix[8 + 4 * i + 2], native.prefix[8 + 4 * i + 1], native.prefix[8 + 4 * i], native.prefix[8 + 4 * i + 3]) for i in range(16)]
    sample = copy(native)
    sample.mapping = {}
    sample.glyphs = []
    for c in sorted(SAMPLE, key=lambda c: int.from_bytes(c.encode(scheme), 'big')):
        code = int.from_bytes(c.encode(scheme), 'big')
        width, height, _ = native.glyphs[native.mapping[code]]
        pixels = raster.bake_glyph_round(c, path, width, height, palette, supersample=4, **settings)
        sample.mapping[code] = len(sample.glyphs)
        sample.glyphs.append((width, height, pixels))
    packed = write_uf(sample)
    assert write_uf(read_uf(packed)) == packed
    assert not out.exists()
    out.write_bytes(packed)
    rows = {}
    for c in SAMPLE:
        image, record = decode_native(out.read_bytes(), c, scheme)
        original_image, original_record = decode_native(original, c, scheme)
        assert image.size == original_image.size
        rows[c] = {'candidate': record, 'original': original_record, 'candidate_ink_bbox': image.getchannel('A').getbbox(), 'original_ink_bbox': original_image.getchannel('A').getbbox()}
    return {'member': member, 'family_file': family, 'font_sha256': sha(path.read_bytes()), 'settings': settings, 'source_sha256': sha(original), 'sample_ffu': str(out), 'sample_ffu_sha256': sha(packed), 'sample': SAMPLE, 'scheme': scheme, 'glyphs': rows, 'runtime_tested': False, 'original_dimensions_preserved': True, 'no_horizontal_stretch': True, 'approved': False}

def strip(blob, scheme):
    glyphs = [decode_native(blob, c, scheme)[0] for c in SAMPLE]
    image = Image.new('RGBA', (sum((g.width for g in glyphs)), max((g.height for g in glyphs))))
    x = 0
    for glyph in glyphs:
        image.paste(glyph, (x, 0))
        x += glyph.width
    return image

def calibration():
    out = WORK / 'previews/calibration_v1'
    out.mkdir()
    panel = Image.new('RGB', (1440, 1400), '#252936')
    draw = ImageDraw.Draw(panel)
    label = ImageFont.truetype(_ptp_config.value('input_e5446a7d99'), 22)
    y = 20
    audit = []
    for member, family, choices in (('msgfont.ffu', 'ChillRoundFRegular.otf', [(64, 57, 1.5), (66, 57, 1.5), (68, 58, 1.0)]), ('sysfont.ffu', 'SourceHanSerifSC-Bold.otf', [(29, 27, 0), (30, 27, 0), (31, 27, 0)]), ('sysfont.ffu', 'SourceHanSerifSC-SemiBold.otf', [(30, 27, 0)])):
        original, _, scheme = source(member)
        draw.text((30, y), f'Original {member}', font=label, fill='white')
        image = strip(original, scheme)
        panel.paste(image, (580, y), image)
        y += 88
        for size, baseline, outline in choices:
            settings = {'raster_size': size, 'baseline': baseline, 'outline': outline, 'embolden': 0}
            try:
                row = candidate(member, family, settings, out / f'{family}-{size}-{outline}.ffu')
                audit.append(row)
                draw.text((30, y), f'{family} {size}px / baseline {baseline}', font=label, fill='#cfdeee')
                image = strip(Path(row['sample_ffu']).read_bytes(), scheme)
                panel.paste(image, (580, y), image)
            except raster.GlyphClippingError as error:
                draw.text((30, y), f'Rejected: {family} {size}: {error}', font=label, fill='#ff9393')
                audit.append({'member': member, 'family_file': family, 'settings': settings, 'rejected': str(error)})
            y += 88
    panel.crop((0, 0, 1440, y + 30)).save(out / 'calibration.png')
    (out / 'calibration.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(str(out / 'calibration.png'))

def approval():
    out = WORK / 'previews/font_approval_v1'
    out.mkdir()
    audit = []
    for member, family, title, settings in (('msgfont.ffu', 'ChillRoundFRegular.otf', '正文字库 → 寒蝉全圆体 Regular', {'raster_size': 66, 'baseline': 57, 'outline': 1.5, 'embolden': 0}), ('sysfont.ffu', 'SourceHanSerifSC-SemiBold.otf', '系统字库 → 思源宋体简体 SemiBold', {'raster_size': 30, 'baseline': 27, 'outline': 0, 'embolden': 0.5}), ('utf_msgfont.ffu', 'ChillRoundFRegular.otf', 'UTF字库 → 寒蝉全圆体 Regular', {'raster_size': 66, 'baseline': 57, 'outline': 0, 'embolden': 0})):
        row = candidate(member, family, settings, out / (member + '.sample.ffu'))
        original, _, scheme = source(member)
        images = [('原版 / ' + member, strip(original, scheme)), ('拟用中文 / ' + family, strip(Path(row['sample_ffu']).read_bytes(), scheme))]
        panel = Image.new('RGB', (1440, 800), '#252936')
        draw = ImageDraw.Draw(panel)
        label = ImageFont.truetype(_ptp_config.value('input_e5446a7d99'), 24)
        small = ImageFont.truetype(_ptp_config.value('input_e5446a7d99'), 20)
        draw.text((30, 18), '戦場の円舞曲 · ' + title, font=label, fill='white')
        draw.text((30, 55), '同一十字：天地日月山川花草春秋；原字库与候选原生FFU样本均写入后独立解码', font=small, fill='#c0c9d8')
        y = 100
        for text, image in images:
            draw.text((30, y), text + '（1×原字格像素）', font=small, fill='white')
            panel.paste(image, (30, y + 30), image)
            y += image.height + 51
        factor = 4 if member == 'sysfont.ffu' else 2
        for text, image in images:
            draw.text((30, y), text + f'（{factor}×最近邻放大）', font=small, fill='white')
            enlarged = image.resize((image.width * factor, image.height * factor), Image.Resampling.NEAREST)
            panel.paste(enlarged, (30, y + 30), enlarged)
            y += enlarged.height + 46
        fill_note = f"字芯微加粗 {settings['embolden']}px" if settings['embolden'] else '字芯不额外加粗'
        detail = f"栅格 {settings['raster_size']}px；共用基线 {settings['baseline']}；独立外描边 {settings['outline']}px；{fill_note}"
        draw.text((30, y), detail, font=small, fill='#c0c9d8')
        draw.text((30, y + 29), '保留原字格尺寸，不横向压缩。此为原生字库像素预览，非游戏运行截图；等待确认。', font=small, fill='#c0c9d8')
        target = out / (member + '.png')
        panel.crop((0, 0, 1440, y + 70)).save(target)
        row['preview_png'] = str(target)
        row['preview_sha256'] = sha(target.read_bytes())
        audit.append(row)
    (out / 'font_approval_manifest.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'AWAITING_FONT_APPROVAL', 'images': [row['preview_png'] for row in audit]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--calibration', action='store_true')
    arguments = parser.parse_args()
    calibration() if arguments.calibration else approval()
