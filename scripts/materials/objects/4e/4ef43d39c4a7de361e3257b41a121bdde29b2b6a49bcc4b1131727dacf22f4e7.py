"""Create font-only PSP PSB samples and compare independently reopened glyphs."""
import _ptp_source_config_e929e94767 as _ptp_config
from pathlib import Path
from datetime import datetime
from collections import Counter
from functools import lru_cache
import copy
import hashlib
import json
import math
import statistics
import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
WORK = Path(__file__).resolve().parent
SOURCE = WORK / 'plain/font_psb'
OUT = WORK / 'preview/open_font_candidates_20261203'
SAMPLES = OUT / 'font_samples'
FONTDIR = WORK / 'audit/font_candidates'
SHARED_FONTDIR = Path(_ptp_config.value('input_bce785a33d'))
FACE_FILES = {'NotoSansSC': FONTDIR / 'NotoSansSC-Variable.ttf', 'WenKaiLight': SHARED_FONTDIR / 'LXGWWenKai-Light.ttf', 'WenKaiMedium': SHARED_FONTDIR / 'LXGWWenKai-Medium.ttf', 'SourceHanSerifSC': FONTDIR / 'SourceHanSerifSC-Regular.otf', 'SourceHanSerifSCSemiBold': FONTDIR / 'SourceHanSerifSC-SemiBold.otf', 'NeoZhiSong': FONTDIR / 'LXGWNeoZhiSongPlus.ttf'}
LICENSES = {'NotoSansSC': 'NotoSansSC-OFL.txt (SIL OFL 1.1)', 'WenKaiLight': 'LXGWWenKai-OFL.txt (SIL OFL 1.1)', 'WenKaiMedium': 'LXGWWenKai-OFL.txt (SIL OFL 1.1)', 'SourceHanSerifSC': 'SourceHanSerif-LICENSE.txt (SIL OFL 1.1)', 'SourceHanSerifSCSemiBold': 'SourceHanSerif-LICENSE.txt (SIL OFL 1.1)', 'NeoZhiSong': 'LXGWNeoZhiSong-LICENSE-IPA-1.0.md (IPA Font License 1.0)'}
BUILD = Path(_ptp_config.value('input_540e610dbb'))
DECOMPILE = Path(_ptp_config.value('input_4116342f82'))
CHARS = '彩雪晴明和泉道満式神'
RUBY = 'あいうえおかきくけこ'
SCALE = 8
PROFILES = [{'family': 'キアロ', 'candidate': 'Noto Sans SC 500', 'face': 'NotoSansSC', 'weight': 500, 'bold': 0.125}, {'family': 'クレー', 'candidate': 'LXGW WenKai Light', 'face': 'WenKaiLight', 'weight': None, 'bold': 0.125}, {'family': 'スーラ', 'candidate': 'Noto Sans SC 400', 'face': 'NotoSansSC', 'weight': 400, 'bold': 0.125}, {'family': '筑紫', 'candidate': 'Source Han Serif SC SemiBold', 'face': 'SourceHanSerifSCSemiBold', 'weight': None, 'bold': 0.25}, {'family': 'わかばやまと', 'candidate': 'LXGW WenKai Medium', 'face': 'WenKaiMedium', 'weight': None, 'bold': 0.375}, {'family': 'ライラ', 'candidate': 'LXGW Neo ZhiSong Plus', 'face': 'NeoZhiSong', 'weight': None, 'bold': 0.25}]

def run(args):
    result = subprocess.run([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
    with (OUT / 'font_sample_build.log').open('a', encoding='utf-8') as f:
        f.write(result.stdout + '\n')
    if result.returncode:
        raise RuntimeError(result.stdout[-1500:])
    return result.stdout

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def read_font(folder, name):
    tree = json.loads((folder / f'{name}.json').read_text(encoding='utf-8'))
    resources = json.loads((folder / f'{name}.resx.json').read_text(encoding='utf-8'))['Resources']
    images = {}
    for i, page in enumerate(tree['source']):
        resource = page['pixel'].rsplit('#', 1)[1]
        images[i] = Image.open(folder / resources[resource]).convert('RGBA')
    return (tree, images)

def extract_glyph(tree, images, char):
    g = tree['code'][char]
    box = tuple((int(g[k]) for k in ('x', 'y', 'w', 'h')))
    x, y, w, h = box
    if not w or not h:
        raise ValueError(f'Empty sample glyph: {char}')
    return (g, images[int(g['id'])].crop((x, y, x + w, y + h)))

def dilate(image, pixels):
    radius = max(1, round(pixels * SCALE))
    return image.filter(ImageFilter.MaxFilter(radius * 2 + 1))

@lru_cache(maxsize=32)
def scaled_face(face_key, weight, size):
    font = ImageFont.truetype(str(FACE_FILES[face_key]), size)
    if face_key == 'NotoSansSC':
        font.set_variation_by_axes([float(weight)])
    return font

def bake(char, nominal_size, advance, profile, variant):
    """Rasterize in a fixed native horizontal advance; never stretch the bitmap."""
    width = int(advance)
    baseline = nominal_size * 0.875
    pad = 6
    canvas_size = (width + pad * 2, nominal_size + pad * 2)
    em = nominal_size * profile.get('em_by_size', {}).get(str(nominal_size), 0.98)
    font = scaled_face(profile['face'], profile['weight'], round(em * SCALE))
    high = Image.new('L', (canvas_size[0] * SCALE, canvas_size[1] * SCALE))
    draw = ImageDraw.Draw(high)
    natural = float(font.getlength(char)) / SCALE
    x = pad + (width - natural) / 2
    draw.text((round(x * SCALE), round((pad + baseline) * SCALE)), char, font=font, fill=255, anchor='ls')
    bold = max(0.125, profile['bold'] * nominal_size / 16)
    fill_high = dilate(high, bold)
    outline = (0.375 if variant == 0 else 0.625) * nominal_size / 16
    outline = max(0.25, outline)
    outer_high = dilate(fill_high, outline)
    if variant:
        delta = max(1, round(nominal_size / 16 * SCALE * 0.625))
        shifted = Image.new('L', high.size)
        shifted.paste(outer_high, (delta, delta))
        shadow_alpha = shifted.point(lambda p: round(p * 0.6))
        outer_high = ImageChops.lighter(outer_high, shadow_alpha)
    fill = fill_high.resize(canvas_size, Image.Resampling.LANCZOS)
    outer = outer_high.resize(canvas_size, Image.Resampling.LANCZOS)
    cell_box = (pad, 0, pad + width, canvas_size[1])
    fill = fill.crop(cell_box)
    outer = outer.crop(cell_box)
    rgba = Image.new('RGBA', fill.size, (0, 0, 0, 0))
    rgba.paste((0, 0, 0, 255), (0, 0, *fill.size), outer)
    white = Image.new('RGBA', fill.size, (255, 255, 255, 0))
    white.putalpha(fill)
    rgba = Image.alpha_composite(rgba, white)
    bbox = rgba.getchannel('A').getbbox()
    if not bbox:
        raise ValueError(f'Target sample rendered blank: {char}')
    top, bottom = (bbox[1], bbox[3])
    crop = rgba.crop((0, top, width, bottom))
    a = pad - top
    b = baseline + a
    metrics = {'a': a, 'b': b, 'd': b + nominal_size / 8, 'h': crop.height, 'height': nominal_size, 'width': advance, 'w': advance}
    return (crop, metrics)

def core_dimensions(bitmap):
    mask = Image.new('L', bitmap.size)
    mask.putdata([255 if a >= 128 and min(r, g, b) >= 180 else 0 for r, g, b, a in bitmap.get_flattened_data()])
    bounds = mask.getbbox()
    return (bounds[2] - bounds[0], bounds[3] - bounds[1]) if bounds else (0, 0)

def calibrate_native_sizes():
    """Choose one uniform em scale per face/size from native glyph ink bounds."""
    for family, profile in enumerate(PROFILES):
        profile['em_by_size'] = {}
        profile['calibration'] = {}
        for size in (16,):
            chars = CHARS
            tree, images = read_font(SOURCE, f'textfont{family}_{size}_0')
            native_dims = [core_dimensions(extract_glyph(tree, images, c)[1]) for c in chars]
            native_w = statistics.median((p[0] for p in native_dims))
            native_h = statistics.median((p[1] for p in native_dims))
            candidates = []
            for step in range(87, 106):
                ratio = step / 100
                profile['em_by_size'][str(size)] = ratio
                target_dims = [core_dimensions(bake(c, size, tree['code'][c]['width'], profile, 0)[0]) for c in chars]
                target_w = statistics.median((p[0] for p in target_dims))
                target_h = statistics.median((p[1] for p in target_dims))
                score = (2 * abs(target_h - native_h) + abs(target_w - native_w), abs(ratio - 1.0))
                candidates.append((score, ratio, target_w, target_h))
            _, ratio, target_w, target_h = min(candidates)
            profile['em_by_size'][str(size)] = ratio
            profile['calibration'][str(size)] = {'native_core_median_width': native_w, 'native_core_median_height': native_h, 'target_core_median_width': target_w, 'target_core_median_height': target_h, 'uniform_em_ratio': ratio, 'aspect_ratio_distorted': False}
        print(f'Calibrated native sizes for font family {family + 1}/6', flush=True)

def build_samples():
    manifest = []
    for family, profile in enumerate(PROFILES):
        for size in (16,):
            chars = CHARS
            for variant in (0, 1):
                name = f'textfont{family}_{size}_{variant}'
                native, native_images = read_font(SOURCE, name)
                doc = copy.deepcopy(native)
                doc['code'] = {}
                doc['label'] = f'开源候选预览{family}/{size}/{variant}'
                page_w, page_h = (512, 128) if size > 8 else (256, 64)
                atlas = Image.new('RGBA', (page_w, page_h))
                for j, char in enumerate(chars):
                    old = native['code'][char]
                    glyph, metrics = bake(char, size, old['width'], profile, variant)
                    x = 2 + j * (size + 6)
                    y = 2
                    atlas.alpha_composite(glyph, (x, y))
                    doc['code'][char] = {**metrics, 'id': 0, 'x': x, 'y': y}
                doc['source'] = [{'height': page_h, 'width': page_w, 'pal': '#resource#0', 'palType': 'RGBA8', 'pixel': '#resource#1', 'type': 'CI4'}]
                folder = SAMPLES / name
                folder.mkdir(parents=True, exist_ok=True)
                indexed = atlas.quantize(colors=16, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
                indexed.save(folder / 'atlas.png', bits=4)
                resource = {'PsbVersion': 2, 'PsbType': 'BmpFont', 'Platform': 'psp', 'CryptKey': None, 'ExternalTextures': False, 'Context': {}, 'Resources': {'1': f'{name}/atlas.png'}}
                json_path = SAMPLES / f'{name}.json'
                write_json(json_path, doc)
                write_json(SAMPLES / f'{name}.resx.json', resource)
                result = SAMPLES / f'{name}.psb'
                run((BUILD, '-v', '2', '-p', 'psp', '-ns', '-o', result, json_path))
                if not result.is_file() or result.read_bytes()[:4] != b'PSB\x00':
                    raise RuntimeError(f'Compiled font sample missing: {name}')
                manifest.append({'name': name, 'nominal_size': size, 'variant': variant, 'original_label': native['label'], 'characters': chars, 'candidate_face': profile['candidate'], 'weight_axis': profile['weight'], 'license': LICENSES[profile['face']], 'synthetic_bold_at_16': profile['bold'], 'sample_psb_sha256': hashlib.sha256(result.read_bytes()).hexdigest(), 'source_file': str(SOURCE / f'{name}.psb')})
        print(f'Font sample family {family + 1}/6 built', flush=True)
    readback = OUT / 'font_readback'
    readback.mkdir(exist_ok=True)
    samples = [SAMPLES / f"{item['name']}.psb" for item in manifest]
    for start in range(0, len(samples), 12):
        run((DECOMPILE, '-o', readback, *samples[start:start + 12]))
    for item in manifest:
        target, images = read_font(readback, item['name'])
        if target['spec'] != 'psp' or len(target['code']) != 10:
            raise ValueError('Reopened target font contract differs')
        original, _ = read_font(SOURCE, item['name'])
        intended = Image.open(SAMPLES / item['name'] / 'atlas.png').convert('RGBA')
        if images[0].size != intended.size or images[0].tobytes() != intended.tobytes():
            raise ValueError(f"Reopened PSP atlas differs from the intended indexed pixels: {item['name']}")
        for c in item['characters']:
            g, pixels = extract_glyph(target, images, c)
            if not pixels.getchannel('A').getbbox():
                raise ValueError(f"Reopened target is blank: {item['name']} {c}")
            if g['width'] != original['code'][c]['width'] or g['height'] != original['code'][c]['height']:
                raise ValueError(f"Changed native glyph advance/size: {item['name']} {c}")
        item['reopened_glyphs_checked'] = 10
        item['atlas_type'] = target['source'][0]['type']
        item['decoded_atlas_rgba_sha256'] = hashlib.sha256(images[0].tobytes()).hexdigest()
        item['decoded_atlas_matches_indexed_input'] = True
    write_json(OUT / 'font_preview_manifest.json', {'purpose': 'font-only candidate preview; not a game patch or runtime screenshot', 'actual_psb_readback': True, 'native_sizes': [16], 'candidate_license_sources': LICENSES, 'cjk_sample': CHARS, 'ruby_sample': RUBY, 'profiles': PROFILES, 'fonts': manifest})
    return readback

def glyph_line(folder, name, chars, nominal):
    doc, pages = read_font(folder, name)
    line = Image.new('RGBA', (10 * (nominal + 3) + 12, nominal + 12))
    pen_x = 6
    for char in chars:
        g, bitmap = extract_glyph(doc, pages, char)
        top = round(4 - float(g['a']))
        if top < 0 or top + bitmap.height > line.height:
            raise ValueError(f'Sample renderer would clip glyph {name}/{char}')
        line.alpha_composite(bitmap, (round(pen_x), top))
        pen_x += float(g['width']) + 3
    return line

def contact_sheet(readback, nominal):
    chars = RUBY if nominal == 8 else CHARS
    width = 1440
    variant_step = {8: 90, 16: 104, 24: 116}[nominal]
    row_h = variant_step * 2 + 54
    sheet = Image.new('RGB', (width, 142 + 6 * row_h + 52), '#151c26')
    draw = ImageDraw.Draw(sheet)
    face = str(SHARED_FONTDIR / 'LXGWWenKai-Regular.ttf')
    title_font = ImageFont.truetype(face, 30)
    text_font = ImageFont.truetype(face, 20)
    small_font = ImageFont.truetype(face, 17)
    draw.text((30, 19), f'雅恋 PSP · 实际字库十字对比 · 原生 {nominal} 像素', font=title_font, fill='#f4f5f7')
    draw.text((30, 61), f'取样：{chars}    左：原版字库    右：开源中文候选字库', font=text_font, fill='#c4d2e5')
    draw.text((30, 94), '每行大图为像素放大；其下为原生大小。候选均重新编译为 PSP CI4 字库并独立读回。', font=small_font, fill='#9faec2')
    zoom = 2 if nominal == 24 else 4 if nominal == 8 else 3
    for family, profile in enumerate(PROFILES):
        y = 142 + family * row_h
        draw.rounded_rectangle((18, y, width - 18, y + row_h - 8), radius=10, fill='#202b3b')
        label = f"{family + 1}  {profile['family']} → {profile['candidate']}  · 细调加粗 {profile['bold']:g}px（16px 时）"
        draw.text((34, y + 10), label, font=text_font, fill='#f0f2f4')
        for variant in (0, 1):
            name = f'textfont{family}_{nominal}_{variant}'
            yy = y + 42 + variant * variant_step
            draw.text((34, yy + 9), f'变体 {variant}', font=small_font, fill='#aebed3')
            old = glyph_line(SOURCE, name, chars, nominal)
            new = glyph_line(readback, name, chars, nominal)
            for x, strip in ((120, old), (810, new)):
                enlarged = strip.resize((strip.width * zoom, strip.height * zoom), Image.Resampling.NEAREST)
                trimmed = enlarged.crop((4 * zoom, 3 * zoom, enlarged.width - 4 * zoom, enlarged.height - 2 * zoom))
                sheet.paste(trimmed, (x, yy), trimmed)
                native_y = yy + (nominal + 8) * zoom
                if native_y + old.height <= y + row_h - 10:
                    sheet.paste(strip, (x + 4, native_y), strip)
    draw.text((30, sheet.height - 36), '此图核对字库字形、字号和描边；游戏内字距、基线与窗口显示仍需后续验收。', font=small_font, fill='#a9b7cb')
    filename = OUT / f'font_compare_{nominal}px.png'
    sheet.save(filename)
    return filename

def main():
    OUT.mkdir(exist_ok=True)
    SAMPLES.mkdir(exist_ok=True)
    calibrate_native_sizes()
    readback = build_samples()
    for nominal in (16,):
        print(contact_sheet(readback, nominal), flush=True)
    print('12 native PSP font samples independently reopened; 120 sample glyphs checked.', flush=True)
if __name__ == '__main__':
    main()
