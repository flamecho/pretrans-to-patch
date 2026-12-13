"""Compare the sealed native formula with the approved CPU appearance target.

This is deliberately labelled a CPU formula render, never a GPU screenshot.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import json
import math
import re
import struct
import sys
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_06bb3bef2f')]
from empty_common import *
from correct_effect_preview import read_font
from preview_continuous_outline import sentence_mask, round_expansion, glyph_mask
from preview_a_wraparound import shifted
from preview_a_contour_shadow_1px import make_shadow, compose_shadow
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageStat
OUT = ROOT / 'appearance_v1'
DIRECTIONS = [(1, 0), (-1, 0), (0, 1), (0, -1), (2 ** (-0.5), 2 ** (-0.5)), (2 ** (-0.5), -2 ** (-0.5)), (-2 ** (-0.5), 2 ** (-0.5)), (-2 ** (-0.5), -2 ** (-0.5)), (1, -1)]

def move(a, dx, dy):
    result = Image.new('L', a.size)
    result.paste(a, (round(dx), round(dy)))
    return result

def sample(a, dx, dy):
    """UV y increases toward the top of the original character quad."""
    return a.transform(a.size, Image.Transform.AFFINE, (1, 0, dx, 0, 1, -dy), Image.Resampling.BILINEAR)

def effects(mask, weights):
    a = mask
    contour = a.copy()
    shadow = a.copy()
    for dx, dy in DIRECTIONS:
        contour = ImageChops.lighter(contour, sample(a, dx, dy))
    for radius, weight in weights:
        for dx, dy in DIRECTIONS:
            weighted = sample(a, dx * radius, dy * radius).point(lambda value: round(value * weight))
            shadow = ImageChops.lighter(shadow, weighted)
    shadow = shadow.point(lambda value: round(value * 96 / 255))
    return (a, contour, move(shadow, 1, 1))

def compose_formula(values, background):
    fill, contour, shadow = values
    light = move(fill, 1, 1)
    image = Image.new('RGBA', fill.size, (*background, 255))
    for alpha, color in [(shadow, 0), (light, 200), (contour, 128), (fill, 255)]:
        layer = Image.new('RGBA', fill.size, (color, color, color, 255))
        layer.putalpha(alpha)
        image = Image.alpha_composite(image, layer)
    return image.convert('RGB')

def main():
    OUT.mkdir(exist_ok=True)
    source = ROOT / 'bounded_shader_v1/bounded_fragment_compact_v2.cg'
    text = source.read_text('utf8')
    report = json.loads(source.with_suffix('.json').read_text('utf8'))
    assert sha(source) == report['source_sha256'] and (not report['diagnostics'])
    assert sha(source.with_suffix('.gxp')) == report['sha256']
    shadow_text = text[text.index('float shadow('):text.index('float4 main(')]
    weights = []
    for weight in re.findall('\\*([0-9.e+-]+)\\);', shadow_text):
        number = float(weight)
        if number not in weights:
            weights.append(number)
    assert len(weights) == 2
    radii = list(zip([1, 2], weights))
    font = read_font(DUAL / 'alpha8/full_native8_A_verified/sealed_readback/main/Media/resources.assets', 4384)
    texts = ['春夏秋冬花月山水天地', '这当然了，难得的休息日，', '，。！？「」（）……——']
    approved = json.loads((ROOT / 'approved-preview.json').read_text('utf8'))['preview']
    assert sha(Path(approved['preview'])) == approved['preview_sha256']
    masks = [sentence_mask(font, t) for t in texts]
    assert [sha(m.tobytes()) for m in masks] == approved['sample_mask_sha256']
    canvas = Image.new('RGB', (1200, 830), 'white')
    fontpath = _ptp_config.value('input_dc64032e2b')
    titlefont = ImageFont.truetype(fontpath, 23)
    labelfont = ImageFont.truetype(fontpath, 20)
    smallfont = ImageFont.truetype(fontpath, 16)
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 16), '已确认预览与实际编译公式对照', font=titlefont, fill='#161c24')
    draw.text((24, 53), '同一中文字形、颜色和1px投影位置；下排按已编译的原生采样公式合成。', font=smallfont, fill='#444444')
    draw.text((24, 89), '白色背景', font=smallfont, fill='#444444')
    draw.text((624, 89), '深色背景', font=smallfont, fill='#444444')
    metrics = []
    for row in [0, 1]:
        y = 124 + row * 300
        draw.text((24, y), '上：已确认的CPU预览' if not row else '下：实际编译公式的CPU回读', font=labelfont, fill='#161c24')
        for col, bg in enumerate([(255, 255, 255), (38, 43, 50)]):
            panel = Image.new('RGB', (552, 249), bg)
            pictures = []
            for i, mask in enumerate(masks):
                contour = ImageChops.lighter(round_expansion(mask, 1), mask)
                contour = ImageChops.lighter(contour, shifted(mask, -1, -1))
                target = compose_shadow(mask, contour, make_shadow(contour), bg)
                actual = compose_formula(effects(mask, radii), bg)
                if row:
                    diff = ImageChops.difference(actual, target)
                    stat = ImageStat.Stat(diff)
                    active = ImageChops.lighter(ImageChops.difference(actual, Image.new('RGB', actual.size, bg)), ImageChops.difference(target, Image.new('RGB', target.size, bg))).convert('L')
                    active_diff = ImageChops.multiply(diff.convert('L'), active.point(lambda value: 255 if value else 0))
                    active_count = sum((1 for v in active.getdata() if v))
                    active_mean = sum(active_diff.getdata()) / max(1, active_count)
                    metrics.append(dict(sample=texts[i], background=bg, mean_abs_8bit=float(sum(stat.mean) / 3), active_mean_abs_8bit=float(active_mean), max_abs_8bit=max((v[1] for v in diff.getextrema())), rmse=float((sum((v * v for v in diff.convert('L').getdata())) / diff.width / diff.height) ** 0.5)))
                pictures.append(actual if row else target)
            panel.paste(pictures[0], (12, 3))
            panel.paste(pictures[0].resize((pictures[0].width * 2, pictures[0].height * 2), Image.Resampling.NEAREST), (12, 50))
            panel.paste(pictures[1], (12, 145))
            panel.paste(pictures[2], (12, 191))
            canvas.paste(panel, (24 + col * 600, y + 34))
    draw.text((24, 746), '下排使用有界双线性采样与低成本柔投影近似，和上排图像滤镜并非逐像素相同。', font=smallfont, fill='#444444')
    draw.text((24, 777), '均为CPU静态合成；未运行游戏，实际GPU显示仍待复测。', font=smallfont, fill='#444444')
    target = DOC / '原生采样公式与已批准预览_对照_v1.png'
    canvas.save(target)
    plan = json.loads((ROOT / 'bounded_shader_v1/font-plan.json').read_text('utf8'))
    stream = (ROOT / 'bounded_shader_v1/prototype.resources.assets.resS').read_bytes()
    oldstream = (DUAL / 'alpha8/full_native8_A_verified/sealed_readback/main/Media/resources.assets.resS').read_bytes()
    source_array = Image.frombytes('L', (2048, 4096), stream)
    old_array = Image.frombytes('L', (2048, 4096), oldstream)
    blank = 0
    for g in plan['glyphs']:
        x, y, w, h = struct.unpack_from('<HHBB', stream, g['index'] * 8)
        assert [x, y, w, h] == g['original_rect']
        array = source_array.crop((x, y - h, x + w, y))
        old_crop = old_array.crop((x, y - h, x + w, y))
        assert array.tobytes() == old_crop.tobytes()
        assert array.crop((0, 0, array.width, 1)).getbbox() is None
        assert array.crop((0, array.height - 1, array.width, array.height)).getbbox() is None
        assert array.crop((0, 0, 1, array.height)).getbbox() is None
        assert array.crop((array.width - 1, 0, array.width, array.height)).getbbox() is None
        blank += array.getbbox() is None
        assert g['new']['advance'] == g['old']['advance']
        assert g['new']['vert']['width'] == w + 6 and -g['new']['vert']['height'] == h + 6
    assert blank == 21
    proof = dict(status='PASS_ALL_GLYPH_STORAGE_AND_CPU_FORMULA_COMPARISON', preview=str(target), preview_sha256=sha(target), compiled_fragment_sha256=report['sha256'], actual_shadow_weights=radii, metrics=metrics, glyphs=14613, blank_glyphs=blank, all_fill_pixels_and_advances_unchanged=True, all_sampling_bounds_have_transparent_guards=True, atlas_bytes=8388608, quad_padding=3, compact_stencil_radius=2, shadow_offset=[1, 1], cpu_approximation_not_pixel_identical_to_target=True, runtime_tested=False, gpu_tested=False)
    save(OUT / 'comparison.json', proof)
    log('全14613字符像素/步长与采样护边核验通过；已生成实际编译公式与批准图的对照，明确低成本柔投影为近似。尚未发布/安装。')
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
