"""Small approval samples with reproducible native-mask whitening.

Keep the original masks and outline masks immutable. The proposed correction is
an explicit uint8 LUT over native glyph coverage, with zero/255 fixed. Exercise
the same LUT in an isolated x86 loop and compare it with an independent readback.
No game, completed font or patch is produced.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import hashlib
import json
import math
import sys
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, progress, save
from native_gdi_preview import NativeFonts
SAMPLES = WORK / 'font-previews-v2'
OUTPUT = WORK / 'font-previews-v3-whiteness'
FAMILY = 'Source Han Sans SC Regular 400'
LEVELS = [('moderate', 0.65, '提白（建议）'), ('strong', 0.45, '更白')]
STYLE = {'background': '#465466', 'text_color': '#ffffff', 'edge_color': '#000000'}

def sha256(raw):
    return hashlib.sha256(raw).hexdigest()

def label(draw, xy, text, size=21, fill='#26354a'):
    draw.text(xy, text, font=ImageFont.truetype(_ptp_config.value('input_9687a3eb22'), size), fill=fill)

def panel(fill, edge, scale=1):
    canvas = Image.new('RGB', (edge.width + 12, max(edge.height + 10, 32)), STYLE['background'])
    x, y = (6, (canvas.height - edge.height) // 2)
    canvas.paste(STYLE['edge_color'], (x, y), edge)
    canvas.paste(STYLE['text_color'], (x + 1, y + 1), fill)
    if scale != 1:
        canvas = canvas.resize((canvas.width * scale, canvas.height * scale), Image.Resampling.NEAREST)
    return canvas

def stats(raw):
    nonzero = [value for value in raw if value]
    return {'nonzero_pixel_count': len(nonzero), 'mean_nonzero_coverage': sum(nonzero) / len(nonzero), 'pixels_at_least_224': sum((value >= 224 for value in raw)), 'opaque_pixels': raw.count(255)}

def main():
    assert not OUTPUT.exists(), 'Use a new versioned directory for another proposed revision.'
    OUTPUT.mkdir()
    progress(_ptp_config.value('text_data_e7a044e284'))
    baseline = json.loads((REPORT / 'native-font-preview-raster-evidence.json').read_text(encoding='utf8'))
    original_hashes = {}
    for row in baseline['samples']:
        p = Path(row['path'])
        edge_path = p.with_stem(p.stem + '-edge')
        fill = Image.open(p).convert('L')
        edge = Image.open(edge_path).convert('L')
        assert sha256(fill.tobytes()) == row['sha256']
        assert sha256(edge.tobytes()) == row['native_edge_sha256']
        original_hashes[str(p)] = sha256(p.read_bytes())
        original_hashes[str(edge_path)] = sha256(edge_path.read_bytes())
    native = NativeFonts()
    code = bytes.fromhex('535657 8b7c2410 8b4c2414 8b5c2418 85c9 740c 0fb607 8a0403 8807 47 49 75f4 5f5e5bc3')
    native.uc.mem_write(51449856, code)
    corrected = {}
    metrics = []
    for key, gamma, title in LEVELS:
        lut = bytes((int(math.floor(255 * (value / 255) ** gamma + 0.5)) for value in range(256)))
        assert lut[0] == 0 and lut[255] == 255
        assert all((left <= right for left, right in zip(lut, lut[1:])))
        assert all((value >= index for index, value in enumerate(lut)))
        (OUTPUT / f'{key}-coverage-lut.bin').write_bytes(lut)
        native.uc.mem_write(51453952, lut)
        for suffix in ['16', '20', '24', '29', 'diagnostic']:
            source_path = SAMPLES / f'candidate-sans-{suffix}.png'
            source = Image.open(source_path).convert('L')
            edge = Image.open(SAMPLES / f'candidate-sans-{suffix}-edge.png').convert('L')
            raw = source.tobytes()
            pointer = native.allocate(len(raw))
            native.uc.mem_write(pointer, raw)
            native.call(51449856, pointer, len(raw), 51453952)
            result = bytes(native.uc.mem_read(pointer, len(raw)))
            assert result == bytes((lut[value] for value in raw))
            assert all(((old == 0) == (new == 0) for old, new in zip(raw, result)))
            target = OUTPUT / f'candidate-sans-{suffix}-{key}.png'
            target_image = Image.frombytes('L', source.size, result)
            assert target_image.getbbox() == source.getbbox()
            target_image.save(target)
            decoded = Image.open(target).convert('L')
            assert decoded.tobytes() == result
            corrected[suffix, key] = (decoded, edge)
            metrics.append({'level': key, 'gamma': gamma, 'sample': suffix, 'source_native_mask_sha256': sha256(raw), 'output_mask_sha256': sha256(result), 'unchanged_outline_mask_sha256': sha256(edge.tobytes()), 'output_path': str(target), 'lut_sha256': sha256(lut), 'source_stats': stats(raw), 'output_stats': stats(result), 'dimensions': source.size, 'ink_support_and_bounds_unchanged': True, 'x86_and_independent_lut_results_equal': True})
    for path, digest in original_hashes.items():
        assert sha256(Path(path).read_bytes()) == digest
    canvas = Image.new('RGB', (1260, 1150), '#f4f6fa')
    draw = ImageDraw.Draw(canvas)
    label(draw, (34, 23), '文字提白对照｜思源黑体 SC Regular', 31)
    label(draw, (34, 72), '相同十字：少女世界物語運命夢愛\u3000｜\u300020px\u3000｜\u3000左侧原尺寸，右侧 ×4', 20)
    label(draw, (34, 106), '字号、字距与黑色描边相同；“提白”提高笔画灰色像素的白色覆盖。离线效果预览。', 18, '#5b697b')
    cases = [('原字体参考', 'MS Gothic', Image.open(SAMPLES / 'original-body-20.png').convert('L'), Image.open(SAMPLES / 'original-body-20-edge.png').convert('L')), ('中文：上一版', '白色填充，原灰度覆盖', Image.open(SAMPLES / 'candidate-sans-20.png').convert('L'), Image.open(SAMPLES / 'candidate-sans-20-edge.png').convert('L')), ('中文：提白（建议）', '笔画更亮，保留灰阶过渡', *corrected['20', 'moderate']), ('中文：更白', '白色更强，过渡更硬', *corrected['20', 'strong'])]
    for index, (title, description, fill, edge) in enumerate(cases):
        top = 151 + index * 193
        draw.rounded_rectangle((24, top, 1236, top + 179), radius=12, fill='white', outline='#d9e0ea')
        label(draw, (43, top + 15), title, 22)
        label(draw, (43, top + 52), description, 17, '#5b697b')
        canvas.paste(panel(fill, edge), (43, top + 103))
        canvas.paste(panel(fill, edge, 4), (358, top + 27))
    label(draw, (35, 944), '16px 系统小字（×3）', 22)
    label(draw, (35, 981), '上一版', 19)
    label(draw, (672, 981), '提白（建议）', 19)
    fill16 = Image.open(SAMPLES / 'candidate-sans-16.png').convert('L')
    edge16 = Image.open(SAMPLES / 'candidate-sans-16-edge.png').convert('L')
    canvas.paste(panel(fill16, edge16, 3), (35, 1018))
    canvas.paste(panel(*corrected['16', 'moderate'], 3), (672, 1018))
    image_path = REPORT / 'GrimmDC_PC_字体提白对比_v3.png'
    canvas.save(image_path)
    detail = Image.new('RGB', (1260, 1320), '#f4f6fa')
    draw = ImageDraw.Draw(detail)
    label(draw, (34, 23), '提白补充检查｜标点、数字与其他字号', 29)
    label(draw, (34, 67), '每组上行为上一版，下行为建议提白；保持相同字形位置和描边。', 19)
    top = 111
    for size in ['16', '24', '29']:
        fill = Image.open(SAMPLES / f'candidate-sans-{size}.png').convert('L')
        edge = Image.open(SAMPLES / f'candidate-sans-{size}-edge.png').convert('L')
        old_panel, new_panel = (panel(fill, edge, 3), panel(*corrected[size, 'moderate'], 3))
        label(draw, (35, top + 8), f'{size}px｜上一版', 20)
        detail.paste(old_panel, (309, top))
        top += old_panel.height + 12
        label(draw, (35, top + 8), f'{size}px｜提白', 20)
        detail.paste(new_panel, (309, top))
        top += new_panel.height + 29
    label(draw, (35, top + 4), '20px 标点混排 ×2', 22)
    top += 44
    fill = Image.open(SAMPLES / 'candidate-sans-diagnostic.png').convert('L')
    edge = Image.open(SAMPLES / 'candidate-sans-diagnostic-edge.png').convert('L')
    label(draw, (35, top + 10), '上一版', 19)
    detail.paste(panel(fill, edge, 2), (213, top))
    top += 84
    label(draw, (35, top + 10), '提白', 19)
    detail.paste(panel(*corrected['diagnostic', 'moderate'], 2), (213, top))
    detail_path = REPORT / 'GrimmDC_PC_提白字号与标点对照_v3.png'
    detail.save(detail_path)
    result = {'stage': 'revised_font_preview_awaiting_approval', 'user_feedback': '感觉字不够白', 'family': FAMILY, 'proposal_type': 'Coverage lookup after native glyph extraction; not yet installed or packaged', 'recommended': 'moderate', 'style': STYLE, 'baseline_native_masks_and_outlines_unchanged': True, 'glyph_size_weight_geometry_and_advance_unchanged': True, 'x86_lut_function_hex': code.hex(), 'samples': metrics, 'font_preview_approved': False, 'patch_built': False, 'runtime_tested': False, 'outputs': [{'path': str(p), 'sha256': sha256(p.read_bytes()), 'bytes': p.stat().st_size} for p in [image_path, detail_path]], 'full_font_boundary_issues_from_v2_still_pending': True}
    save(REPORT / 'font-whiteness-preview-v3.json', result)
    stage = json.loads((REPORT / 'current-stage.json').read_text(encoding='utf8'))
    stage.update({'stage': 'awaiting_user_revised_font_preview_approval', 'preview_image': str(image_path), 'font_preview_approved': False, 'whiteness_proposal': 'moderate gamma0.65 coverage LUT', 'whiteness_alternative': 'strong gamma0.45 coverage LUT', 'patch_built': False, 'runtime_tested': False})
    save(REPORT / 'current-stage.json', stage)
    progress(_ptp_config.value('text_data_2825208ec3'))
    print(json.dumps({'outputs': result['outputs'], '20px_metrics': [x for x in metrics if x['sample'] == '20']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
