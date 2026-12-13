"""Write only ten candidate cells per face, reopen PNG resources, show comparison."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_572209b4cf as _ptp_config
import struct
from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo
from fontTools.ttLib import TTFont
from project import *
from inspect_fonts import adapter
from preview_raster import CONFIG, CELL, SUPERSAMPLE, raster
SAMPLE = '天地世界王子公主人心'

def paint_tile(canvas, tile, x, y, scale):
    panel = Image.new('RGBA', (CELL * scale, CELL * scale), '#393b40')
    panel.alpha_composite(tile.resize(panel.size, Image.Resampling.NEAREST))
    canvas.paste(panel.convert('RGB'), (x, y))

def main():
    required = load(WORK / 'preview-required-han.json')
    checks = []
    for parameters in CONFIG:
        with TTFont(parameters['font']) as font:
            cmap = font.getBestCmap()
        missing = [c for c in required if ord(c) not in cmap]
        clipped = []
        empty = []
        opaque_missing = []
        for c in required:
            if c in missing:
                continue
            tile, metrics = raster(c, parameters)
            if metrics['outside_cell']:
                clipped.append({'character': c, **metrics})
            if not metrics['ink_box']:
                empty.append(c)
            if not metrics['opaque_pixels']:
                opaque_missing.append(c)
        checks.append({'resource': parameters['resource'], 'font_sha256': file_sha(parameters['font']), 'checked_han': len(required), 'missing': missing, 'clipped_han': clipped, 'blank_han': empty, 'no_opaque_pixel_han': opaque_missing, 'scope': 'all current donor Han plus stated preview/default-name candidates; repeat after final supplement freeze'})
        progress(f"{parameters['resource']}候选已检查{len(required)}个汉字：缺字{len(missing)}、越界{len(clipped)}、空字{len(empty)}；仅检查候选，未制作完整字库。")
    save(WORK / 'candidate-han-preflight.json', checks)
    assert all((not r['missing'] and (not r['clipped_han']) and (not r['blank_han']) for r in checks)), checks
    _, _, lookup = adapter.glyph_mapping((WORK / 'original/main.flat').read_bytes())
    native_out = WORK / 'preview_native_v1'
    native_out.mkdir(exist_ok=True)
    canvas = Image.new('RGB', (1260, 1270), '#eeebe5')
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(_ptp_config.value('input_ae679f496d'), 28)
    label = ImageFont.truetype(_ptp_config.value('input_ae679f496d'), 23)
    small = ImageFont.truetype(_ptp_config.value('input_ae679f496d'), 18)
    draw.text((24, 14), '月影の鎖 -狂爛モラトリアム-\u3000原版 / 中文候选', font=title, fill='#24262a')
    draw.text((24, 58), '同组十字：天地世界王子公主人心；每组上方为原版，下方为候选，逐字对应。', font=small, fill='#51545a')
    draw.text((24, 88), '原版图集与写入后的游戏PNG字库回读；含1×、2×字格展示，非游戏截图。', font=small, fill='#51545a')
    digits = Image.new('RGB', (1390, 640), '#eeebe5')
    dd = ImageDraw.Draw(digits)
    dd.text((24, 14), '数字与标点：候选样本保留各套原版字形', font=title, fill='#24262a')
    records = []
    previous = load(ROOT / '解析报告/月影の鎖錯乱パラノイア_补译字体排版_20261206/字体预览参数与样本_v4.json')
    for row, parameters in enumerate(CONFIG):
        name = parameters['resource']
        original_path = WORK / 'original/fonts' / (name + '.bin')
        png = Image.open(original_path)
        original = png.convert('RGBA')
        candidate = original.copy()
        cells = []
        for c in SAMPLE:
            code = c.encode('cp932')
            index = lookup(int.from_bytes(code, 'big'))
            assert index is not None
            box = adapter.cell_box(index)
            tile, metrics = raster(c, parameters)
            assert not metrics['outside_cell']
            candidate.paste(tile, box)
            cells.append({'character': c, 'index': index, 'cp932': code.hex(), 'cell_box': box, 'candidate_rgba_sha256': digest(tile.tobytes()), 'original_rgba_sha256': digest(original.crop(box).tobytes()), **metrics})
        info = PngInfo()
        if 'gamma' in png.info:
            info.add(b'gAMA', struct.pack('>I', round(png.info['gamma'] * 100000)))
        if 'Software' in png.info:
            info.add_text('Software', png.info['Software'])
        destination = native_out / (name + '.bin')
        candidate.save(destination, format='PNG', pnginfo=info, compress_level=6)
        decoded = Image.open(destination).convert('RGBA')
        assert decoded.size == original.size == (4256, 2432)
        inverse = decoded.copy()
        for record in cells:
            box = tuple(record['cell_box'])
            assert digest(decoded.crop(box).tobytes()) == record['candidate_rgba_sha256']
            inverse.paste(original.crop(box), box)
        assert inverse.tobytes() == original.tobytes()
        assert [r['candidate_rgba_sha256'] for r in cells] == [r['candidate_rgba_sha256'] for r in previous['records'][row]['records']]
        y = 138 + row * 365
        draw.text((24, y), f"{row + 1}. {name}\u3000→\u3000{parameters['label']}", font=label, fill='#24262a')
        note = f"38×38字格 / 绘制{parameters['size_px']}px / 不额外烘焙描边 / 8倍栅格采样"
        if row == 0:
            note += ' / 轮廓内收0.25px'
        if row == 2:
            note += ' / 白色覆盖×1.5'
        draw.text((24, y + 34), note, font=small, fill='#51545a')
        for group, image in enumerate((original, decoded)):
            yy = y + 74 + group * 132
            draw.text((24, yy + 6), '原版' if group == 0 else '候选', font=label, fill='#24262a')
            draw.text((113, yy + 8), '1×', font=small, fill='#51545a')
            for col, record in enumerate(cells):
                tile = image.crop(tuple(record['cell_box']))
                paint_tile(canvas, tile, 160 + col * 43, yy, 1)
                paint_tile(canvas, tile, 160 + col * 94, yy + 44, 2)
            draw.text((1130, yy + 62), '2×', font=small, fill='#51545a')
        dy = 76 + row * 178
        dd.text((24, dy), name + '：0123456789「」、。！？（2×）', font=label, fill='#24262a')
        for col, c in enumerate('0123456789「」、。！？'):
            index = lookup(int.from_bytes(c.encode('cp932'), 'big'))
            box = adapter.cell_box(index)
            before, after = (original.crop(box), decoded.crop(box))
            assert before.tobytes() == after.tobytes()
            paint_tile(digits, after, 24 + col * 83, dy + 42, 2)
        records.append({'resource': name, 'label': parameters['label'], 'parameters': parameters, 'font_sha256': file_sha(parameters['font']), 'original_png_sha256': file_sha(original_path), 'native_candidate_path': str(destination), 'native_candidate_sha256': file_sha(destination), 'sample_only': True, 'records': cells, 'outside_sample_pixels_unchanged': True, 'pixels_identical_to_accepted_paranoia_v4_sample': True})
    image_path = REPORT / '三字体_原版与中文候选_十字预览_v1.png'
    canvas.save(image_path)
    digits_path = REPORT / '数字标点_原生字形保留检查_v1.png'
    digits.save(digits_path)
    result = {'sample': SAMPLE, 'records': records, 'preview_path': str(image_path), 'digits_preview_path': str(digits_path), 'approval': 'pending', 'preview_kind': 'written native PNG atlas cell readback; not GPU/in-game screenshot', 'display_spacing_claimed': False, 'full_patch_built': False, 'runtime_tested': False, 'font_preflight': checks, 'source_evidence': str(REPORT / '资源与译库初盘.json')}
    save(REPORT / '字体预览参数与样本_v1.json', result)
    save(WORK / 'preview-stage.json', result)
    progress('三套实际PNG字库十字预览已完成并独立读回；样本外像素与数字标点保持原版。候选需用汉字预检通过，等待用户确认，不制作完整字库及新补丁。')
    print(image_path, flush=True)
if __name__ == '__main__':
    main()
