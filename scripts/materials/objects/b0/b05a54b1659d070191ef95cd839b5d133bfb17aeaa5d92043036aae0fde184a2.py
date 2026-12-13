from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import copy
import hashlib
import json
import statistics
import subprocess
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
WORK = Path(__file__).resolve().parents[1]
SOURCE = WORK / 'plain' / 'font_psb'
OUT = WORK / 'preview' / 'open_source_font_similarity_20261203'
SAMPLES = OUT / 'samples'
READBACK = OUT / 'readback'
AUDIT_FONTS = WORK / 'audit' / 'font_candidates'
SHARED_FONTS = Path(_ptp_config.value('input_dcc952c9b7'))
PSBUILD = Path(_ptp_config.value('input_d6dcf27a66'))
PSBDECOMPILE = Path(_ptp_config.value('input_e63264bb16'))
CHARS = '彩雪晴明和泉道式神字'
SCALE = 16
BASELINE = 0.875
SAMPLE_SIZE = 16
FACES = {'noto_sc': AUDIT_FONTS / 'NotoSansSC-Variable.ttf', 'marker': AUDIT_FONTS / 'LXGW-MarkerGothic-v1.012' / 'LXGWMarkerGothic-TTF-Regular.ttf', 'wenkai_light': SHARED_FONTS / 'LXGWWenKai-Light.ttf', 'yozai_light': AUDIT_FONTS / 'Yozai-Light-v0.868.ttf', 'yozai_medium': AUDIT_FONTS / 'Yozai-Medium-v0.868.ttf', 'xiaolai': AUDIT_FONTS / 'Xiaolai-v3.126.ttf', 'chill_m': AUDIT_FONTS / 'ChillRoundM_v1.805' / 'ChillRoundM.ttf', 'chill_f_regular': AUDIT_FONTS / 'ChillRoundF_v3.200' / 'ChillRoundFRegular.ttf', 'chill_f_bold': AUDIT_FONTS / 'ChillRoundF_v3.200' / 'ChillRoundFBold.ttf', 'gensen_tc_regular': AUDIT_FONTS / 'GenSenRounded2TC-v2.100' / 'GenSenRounded2TC-R.otf', 'source_serif_regular': AUDIT_FONTS / 'SourceHanSerifSC-Regular.otf', 'source_serif_semibold': AUDIT_FONTS / 'SourceHanSerifSC-SemiBold.otf', 'neo_zhisong': AUDIT_FONTS / 'LXGWNeoZhiSongPlus.ttf', 'zcool_xiaowei': AUDIT_FONTS / 'ZCOOLXiaoWei' / 'ZCOOLXiaoWei-Regular.ttf', 'zcool_qingke': AUDIT_FONTS / 'ZCOOLQingKeHuangYou' / 'ZCOOLQingKeHuangYou-Regular.ttf', 'ma_shan': AUDIT_FONTS / 'MaShanZheng' / 'MaShanZheng-Regular.ttf'}
LICENSES = {'noto_sc': 'Noto Sans SC / SIL OFL 1.1', 'marker': 'LXGW Marker Gothic / SIL OFL 1.1', 'wenkai_light': 'LXGW WenKai / SIL OFL 1.1 (Klee-derived)', 'yozai_light': 'Yozai / SIL OFL 1.1', 'yozai_medium': 'Yozai / SIL OFL 1.1', 'xiaolai': 'Xiaolai / SIL OFL 1.1', 'chill_m': 'Chill Round M / SIL OFL 1.1', 'chill_f_regular': 'Chill Round F / SIL OFL 1.1', 'chill_f_bold': 'Chill Round F / SIL OFL 1.1', 'gensen_tc_regular': 'GenSenRounded TC / SIL OFL 1.1; traditional Chinese regional forms', 'source_serif_regular': 'Source Han Serif SC / SIL OFL 1.1', 'source_serif_semibold': 'Source Han Serif SC / SIL OFL 1.1', 'neo_zhisong': 'LXGW Neo ZhiSong / IPA Font License 1.0', 'zcool_xiaowei': 'ZCOOL XiaoWei / SIL OFL 1.1', 'zcool_qingke': 'ZCOOL QingKe HuangYou / SIL OFL 1.1', 'ma_shan': 'Ma Shan Zheng / SIL OFL 1.1'}
PROFILES = [{'source': 0, 'label': 'キアロ', 'face': 'noto_sc', 'candidate': 'Noto Sans SC 500', 'weight': 500, 'bold': 0.125}, {'source': 0, 'label': 'キアロ', 'face': 'marker', 'candidate': 'LXGW Marker Gothic', 'weight': None, 'bold': 0.125}, {'source': 0, 'label': 'キアロ', 'face': 'zcool_qingke', 'candidate': 'ZCOOL QingKe HuangYou', 'weight': None, 'bold': 0.125}, {'source': 1, 'label': 'クレー', 'face': 'wenkai_light', 'candidate': 'LXGW WenKai Light (Klee-derived)', 'weight': None, 'bold': 0.125}, {'source': 1, 'label': 'クレー', 'face': 'yozai_light', 'candidate': 'Yozai Light', 'weight': None, 'bold': 0.125}, {'source': 1, 'label': 'クレー', 'face': 'xiaolai', 'candidate': 'Xiaolai', 'weight': None, 'bold': 0.125}, {'source': 2, 'label': 'スーラ', 'face': 'chill_m', 'candidate': 'Chill Round M', 'weight': None, 'bold': 0.125}, {'source': 2, 'label': 'スーラ', 'face': 'chill_f_regular', 'candidate': 'Chill Round F Regular', 'weight': None, 'bold': 0.125}, {'source': 2, 'label': 'スーラ', 'face': 'gensen_tc_regular', 'candidate': 'GenSenRounded TC Regular (regional-form check)', 'weight': None, 'bold': 0.125}, {'source': 3, 'label': '筑紫', 'face': 'source_serif_regular', 'candidate': 'Source Han Serif SC Regular', 'weight': None, 'bold': 0.125}, {'source': 3, 'label': '筑紫', 'face': 'source_serif_semibold', 'candidate': 'Source Han Serif SC SemiBold', 'weight': None, 'bold': 0.125}, {'source': 3, 'label': '筑紫', 'face': 'neo_zhisong', 'candidate': 'LXGW Neo ZhiSong Plus (IPA license)', 'weight': None, 'bold': 0.125}, {'source': 4, 'label': 'わかばやまと', 'face': 'yozai_medium', 'candidate': 'Yozai Medium', 'weight': None, 'bold': 0.125}, {'source': 4, 'label': 'わかばやまと', 'face': 'xiaolai', 'candidate': 'Xiaolai', 'weight': None, 'bold': 0.125}, {'source': 4, 'label': 'わかばやまと', 'face': 'ma_shan', 'candidate': 'Ma Shan Zheng', 'weight': None, 'bold': 0.125}, {'source': 5, 'label': 'ライラ', 'face': 'marker', 'candidate': 'LXGW Marker Gothic', 'weight': None, 'bold': 0.125}, {'source': 5, 'label': 'ライラ', 'face': 'zcool_xiaowei', 'candidate': 'ZCOOL XiaoWei', 'weight': None, 'bold': 0.125}, {'source': 5, 'label': 'ライラ', 'face': 'ma_shan', 'candidate': 'Ma Shan Zheng', 'weight': None, 'bold': 0.125}]
SOURCE_LABELS = ['キアロ', 'クレー', 'スーラ', '筑紫', 'わかばやまと', 'ライラ']

def run(args: list[object], cwd: Path) -> str:
    result = subprocess.run([str(arg) for arg in args], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    output = result.stdout + result.stderr
    if result.returncode:
        raise RuntimeError(f'Command failed: {args}\n{output[-4000:]}')
    return output

def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while (chunk := stream.read(1024 * 1024)):
            digest.update(chunk)
    return digest.hexdigest()

def read_font(folder: Path, name: str) -> tuple[dict, dict[int, Image.Image]]:
    tree = read_json(folder / f'{name}.json')
    resources = read_json(folder / f'{name}.resx.json')['Resources']
    images: dict[int, Image.Image] = {}
    for index, page in enumerate(tree['source']):
        resource_id = page['pixel'].rsplit('#', 1)[1]
        images[index] = Image.open(folder / resources[resource_id]).convert('RGBA')
    return (tree, images)

def extract_glyph(tree: dict, images: dict[int, Image.Image], char: str):
    glyph = tree['code'][char]
    x, y, width, height = (int(glyph[key]) for key in ('x', 'y', 'w', 'h'))
    return (glyph, images[int(glyph['id'])].crop((x, y, x + width, y + height)))

@lru_cache(maxsize=40)
def scaled_face(face_key: str, weight: int | None, size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(FACES[face_key]), size)
    if face_key == 'noto_sc':
        font.set_variation_by_axes([float(weight or 400)])
    return font

def dilate(image: Image.Image, radius_pixels: float) -> Image.Image:
    radius = max(1, round(radius_pixels * SCALE))
    return image.filter(ImageFilter.MaxFilter(radius * 2 + 1))

def adjust_coverage(coverage: int, gamma: float) -> int:
    if gamma <= 0:
        raise ValueError(f'Coverage gamma must be positive: {gamma}')
    if coverage <= 0:
        return 0
    return min(255, round(255 * (coverage / 255) ** gamma))

def bake(char: str, size: int, advance: float, profile: dict, variant: int):
    width = max(1, int(advance))
    baseline = size * BASELINE
    pad = 6
    canvas_size = (width + pad * 2, size + pad * 2)
    ratio = profile.get('em_by_size', 0.98)
    face = scaled_face(profile['face'], profile['weight'], round(size * ratio * SCALE))
    high = Image.new('L', (canvas_size[0] * SCALE, canvas_size[1] * SCALE))
    painter = ImageDraw.Draw(high)
    natural = float(face.getlength(char)) / SCALE
    x = pad + (width - natural) / 2
    painter.text((round(x * SCALE), round((pad + baseline) * SCALE)), char, font=face, fill=255, anchor='ls')
    thin_radius = profile.get('thin', 0.0) * size / 16
    if thin_radius > 0:
        thin_pixels = max(1, round(thin_radius * SCALE))
        core = high.filter(ImageFilter.MinFilter(thin_pixels * 2 + 1))
    else:
        core = high
    bold_radius = profile.get('bold', 0.125) * size / 16
    filled = dilate(core, bold_radius) if bold_radius > 0 else core
    outline_key = 'outline_variant_1' if variant else 'outline_variant_0'
    if outline_key in profile:
        outline_radius = max(0.0, profile[outline_key] * size / 16)
    else:
        outline_radius = max(0.25, (0.375 if variant == 0 else 0.625) * size / 16)
    outer = dilate(filled, outline_radius) if outline_radius > 0 else filled
    if variant:
        shift_x_ratio = profile.get('variant_shift_x_ratio', profile.get('variant_shift_ratio', 0.625))
        shift_y_ratio = profile.get('variant_shift_y_ratio', profile.get('variant_shift_ratio', 0.625))
        delta_x = max(0, round(size / 16 * SCALE * shift_x_ratio))
        delta_y = max(0, round(size / 16 * SCALE * shift_y_ratio))
        if delta_x or delta_y:
            shifted = Image.new('L', high.size)
            shifted.paste(outer, (delta_x, delta_y))
            shift_alpha = profile.get('variant_shift_alpha', 0.6)
            shifted = shifted.point(lambda p: round(p * shift_alpha))
            if profile.get('native_variant_masks'):
                outer = shifted
            else:
                outer = ImageChops.lighter(outer, shifted)
    resample_filter = Image.Resampling.BOX if profile.get('downsample_filter') == 'BOX' else Image.Resampling.LANCZOS
    fill_small = filled.resize(canvas_size, resample_filter).crop((pad, 0, pad + width, canvas_size[1]))
    outer_small = outer.resize(canvas_size, resample_filter).crop((pad, 0, pad + width, canvas_size[1]))
    if profile.get('native_variant_masks'):
        fill_alpha = list(fill_small.get_flattened_data())
        shadow_alpha = list(outer_small.get_flattened_data())
        pixels = []
        for fill_coverage, shadow_coverage in zip(fill_alpha, shadow_alpha):
            if not variant:
                fill = adjust_coverage(fill_coverage, profile.get('fill_gamma', 1.0))
                pixels.append((255, 255, 255, fill))
            else:
                fill = adjust_coverage(fill_coverage, profile.get('fill_gamma', 1.0)) / 255
                shadow = adjust_coverage(shadow_coverage, profile.get('shadow_gamma', 1.0)) / 255
                combined = fill + shadow * (1 - fill)
                shade = round(255 * fill / combined) if combined else 255
                pixels.append((shade, shade, shade, round(255 * combined)))
        rgba = Image.new('RGBA', fill_small.size)
        rgba.putdata(pixels)
    else:
        rgba = Image.new('RGBA', fill_small.size, (0, 0, 0, 0))
        rgba.paste((0, 0, 0, 255), (0, 0, *fill_small.size), outer_small)
        white = Image.new('RGBA', fill_small.size, (255, 255, 255, 0))
        white.putalpha(fill_small)
        rgba = Image.alpha_composite(rgba, white)
    bounds = rgba.getchannel('A').getbbox()
    if not bounds:
        raise ValueError(f"Candidate raster is blank: {profile['candidate']} / {char}")
    top, bottom = (bounds[1], bounds[3])
    cropped = rgba.crop((0, top, width, bottom))
    a = pad - top
    b = baseline + a
    metrics = {'a': a, 'b': b, 'd': b + size / 8, 'h': cropped.height, 'height': size, 'width': advance, 'w': advance}
    return (cropped, metrics)

def core_dimensions(bitmap: Image.Image) -> tuple[int, int]:
    mask = Image.new('L', bitmap.size)
    mask.putdata([255 if alpha >= 128 and min(red, green, blue) >= 180 else 0 for red, green, blue, alpha in bitmap.get_flattened_data()])
    bounds = mask.getbbox()
    return (bounds[2] - bounds[0], bounds[3] - bounds[1]) if bounds else (0, 0)

def calibrate_profiles() -> None:
    for profile in PROFILES:
        source, images = read_font(SOURCE, f"textfont{profile['source']}_{SAMPLE_SIZE}_0")
        dims = [core_dimensions(extract_glyph(source, images, char)[1]) for char in CHARS]
        target_width = statistics.median((value[0] for value in dims))
        target_height = statistics.median((value[1] for value in dims))
        candidates = []
        for step in range(87, 106):
            ratio = step / 100
            profile['em_by_size'] = ratio
            candidate_dims = [core_dimensions(bake(char, SAMPLE_SIZE, source['code'][char]['width'], profile, 0)[0]) for char in CHARS]
            width = statistics.median((value[0] for value in candidate_dims))
            height = statistics.median((value[1] for value in candidate_dims))
            score = (2 * abs(height - target_height) + abs(width - target_width), abs(ratio - 1.0))
            candidates.append((score, ratio, width, height))
        _, ratio, width, height = min(candidates)
        profile['em_by_size'] = ratio
        profile['calibration'] = {'native_core_median_width': target_width, 'native_core_median_height': target_height, 'candidate_core_median_width': width, 'candidate_core_median_height': height, 'uniform_em_ratio': ratio, 'aspect_ratio_distorted': False}
        print(f"Calibrated {profile['label']} → {profile['candidate']}", flush=True)

def build_samples() -> list[dict]:
    manifest = []
    index = 0
    for profile in PROFILES:
        original_names = []
        original_images = []
        for variant in (0, 1):
            source_name = f"textfont{profile['source']}_{SAMPLE_SIZE}_{variant}"
            original, _ = read_font(SOURCE, source_name)
            doc = copy.deepcopy(original)
            doc['code'] = {}
            sample_name = f'candidate_{index:02d}_v{variant}'
            doc['label'] = f'候选{index:02d}变体{variant}'
            page_w, page_h = (512, 128)
            atlas = Image.new('RGBA', (page_w, page_h))
            for char_index, char in enumerate(CHARS):
                glyph, metrics = bake(char, SAMPLE_SIZE, original['code'][char]['width'], profile, variant)
                x = 2 + char_index * (SAMPLE_SIZE + 6)
                atlas.alpha_composite(glyph, (x, 2))
                doc['code'][char] = {**metrics, 'id': 0, 'x': x, 'y': 2}
            doc['source'] = [{'height': page_h, 'width': page_w, 'pal': '#resource#0', 'palType': 'RGBA8', 'pixel': '#resource#1', 'type': 'CI4'}]
            sample_dir = SAMPLES / sample_name
            sample_dir.mkdir(parents=True, exist_ok=True)
            atlas.quantize(colors=16, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(sample_dir / 'atlas.png', bits=4)
            resource = {'PsbVersion': 2, 'PsbType': 'BmpFont', 'Platform': 'psp', 'CryptKey': None, 'ExternalTextures': False, 'Context': {}, 'Resources': {'1': f'{sample_name}/atlas.png'}}
            json_path = SAMPLES / f'{sample_name}.json'
            write_json(json_path, doc)
            write_json(SAMPLES / f'{sample_name}.resx.json', resource)
            output = SAMPLES / f'{sample_name}.psb'
            run([PSBUILD, '-v', '2', '-p', 'psp', '-ns', '-o', output, json_path], SAMPLES)
            original_names.append(source_name)
            original_images.append({'name': sample_name, 'variant': variant, 'psb_sha256': sha256(output), 'intended_atlas_sha256': sha256(sample_dir / 'atlas.png')})
        manifest.append({'index': index, 'source_index': profile['source'], 'source_label': profile['label'], 'candidate': profile['candidate'], 'candidate_face': profile['face'], 'candidate_file': str(FACES[profile['face']]), 'candidate_file_sha256': sha256(FACES[profile['face']]), 'license': LICENSES[profile['face']], 'weight': profile['weight'], 'synthetic_bold_at_16': profile['bold'], 'em_by_size': profile['em_by_size'], 'calibration': profile['calibration'], 'original_samples': original_names, 'candidate_samples': original_images})
        index += 1
    outputs = [SAMPLES / f'candidate_{i:02d}_v{variant}.psb' for i in range(index) for variant in (0, 1)]
    for start in range(0, len(outputs), 12):
        run([PSBDECOMPILE, '-o', READBACK, *outputs[start:start + 12]], READBACK)
    return manifest

def glyph_line(folder: Path, name: str) -> Image.Image:
    tree, pages = read_font(folder, name)
    nominal = SAMPLE_SIZE
    line = Image.new('RGBA', (len(CHARS) * (nominal + 3) + 12, nominal + 12))
    pen_x = 6
    for char in CHARS:
        glyph, bitmap = extract_glyph(tree, pages, char)
        top = round(4 - float(glyph['a']))
        if top < 0 or top + bitmap.height > line.height:
            raise ValueError(f'Readback preview would clip {name}/{char}')
        line.alpha_composite(bitmap, (pen_x, top))
        pen_x += float(glyph['width']) + 3
    return line

def verify_samples(manifest: list[dict]) -> None:
    for profile in manifest:
        for sample in profile['candidate_samples']:
            name = sample['name']
            tree, images = read_font(READBACK, name)
            intended = Image.open(SAMPLES / name / 'atlas.png').convert('RGBA')
            if images[0].size != intended.size or images[0].tobytes() != intended.tobytes():
                raise ValueError(f'PSB atlas readback pixel mismatch: {name}')
            if tree['spec'] != 'psp' or len(tree['code']) != len(CHARS):
                raise ValueError(f'PSB sample contract mismatch: {name}')
            for char in CHARS:
                glyph, bitmap = extract_glyph(tree, images, char)
                if not bitmap.getchannel('A').getbbox():
                    raise ValueError(f'PSB readback missing glyph {name}/{char}')
                if float(glyph['width']) != SAMPLE_SIZE:
                    raise ValueError(f'PSB readback advance mismatch {name}/{char}')
            sample['readback_glyphs_checked'] = len(CHARS)
            sample['readback_atlas_verified'] = True

def comparison_sheet(manifest: list[dict]) -> Path:
    width = 1200
    panel_height = 390
    image = Image.new('RGB', (width, 150 + 6 * panel_height), '#151c26')
    draw = ImageDraw.Draw(image)
    title_face = str(SHARED_FONTS / 'LXGWWenKai-Regular.ttf')
    title_font = ImageFont.truetype(title_face, 29)
    normal_font = ImageFont.truetype(title_face, 19)
    small_font = ImageFont.truetype(title_face, 16)
    draw.text((26, 18), '雅恋 PSP 原版字库与开源简体中文候选字形对比', font=title_font, fill='#f4f5f7')
    draw.text((26, 60), f'同一组十字：{CHARS}    原版与候选按 16px 字格烘焙；每项含两种原字库描边/阴影变体', font=normal_font, fill='#c4d2e5')
    draw.text((26, 92), '候选图来自重新编译并独立读回的 PSP CI4 字库。只作字体外形比较，不代表已写入游戏或完成运行验收。', font=small_font, fill='#9faec2')
    for source_index, source_label in enumerate(SOURCE_LABELS):
        y = 142 + source_index * panel_height
        draw.rounded_rectangle((18, y, width - 18, y + panel_height - 8), radius=10, fill='#202b3b')
        draw.text((32, y + 9), f'{source_index + 1}. 原字体：{source_label}', font=normal_font, fill='#f0f2f4')
        source_name = f'textfont{source_index}_{SAMPLE_SIZE}_0'
        for row_index, manifest_item in enumerate([item for item in manifest if item['source_index'] == source_index]):
            line_y = y + 48 + row_index * 80
            row_name = '原版' if row_index == 0 else manifest_item['candidate']
            draw.text((34, line_y + 10), row_name, font=small_font, fill='#aebed3')
            if row_index == 0:
                names = [source_name, f'textfont{source_index}_{SAMPLE_SIZE}_1']
            else:
                names = [entry['name'] for entry in manifest_item['candidate_samples']]
            strips = [glyph_line(SOURCE if row_index == 0 else READBACK, name) for name in names]
            for variant_index, strip in enumerate(strips):
                enlarged = strip.resize((strip.width * 3, strip.height * 3), Image.Resampling.NEAREST)
                trimmed = enlarged.crop((4 * 3, 3 * 3, enlarged.width - 4 * 3, enlarged.height - 2 * 3))
                if trimmed.width > 850:
                    raise ValueError('Comparison row unexpectedly wider than preview panel')
                image.paste(trimmed, (285, line_y + variant_index * 27), trimmed)
        draw.text((1120, y + 18), '0/1', font=small_font, fill='#76869b')
    output = OUT / '原版与候选_十字相似度对比_16px.png'
    image.save(output)
    return output

def main() -> None:
    if OUT.exists():
        raise FileExistsError(f'Keep the previous preview set and choose a new output path: {OUT}')
    missing = [str(path) for path in FACES.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError('Candidate fonts not present:\n' + '\n'.join(missing))
    OUT.mkdir(parents=True)
    SAMPLES.mkdir()
    READBACK.mkdir()
    calibrate_profiles()
    manifest = build_samples()
    verify_samples(manifest)
    comparison = comparison_sheet(manifest)
    report = {'purpose': 'open-source typeface similarity comparison; not a game patch', 'source_fonts': SOURCE_LABELS, 'sample_characters': CHARS, 'font_cell_size': SAMPLE_SIZE, 'source_psbs': [str(SOURCE / f'textfont{index}_{SAMPLE_SIZE}_{variant}.psb') for index in range(6) for variant in (0, 1)], 'candidate_count': len(manifest), 'candidate_samples': len(manifest) * 2, 'readback_glyph_count': len(manifest) * 2 * len(CHARS), 'actual_psb_readback': True, 'runtime_tested': False, 'comparison_image': str(comparison), 'profiles': manifest}
    output = OUT / 'font_similarity_report.json'
    write_json(output, report)
    print(json.dumps({'comparison': str(comparison), 'report': str(output), 'candidates': len(manifest)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
