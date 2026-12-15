"""Reproduce and repair pale CI4 halo pixels in slots 0/1/3/4 variant 1."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import argparse
import json
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
import build_production_fonts_20261204 as production
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
ROOT = WORK / 'scratch_shadow_edge_preview_20261204_r1'
PREVIEW = WORK / 'preview/shadow_edge_repair_20261204_r1'
SLOTS = (0, 1, 3, 4)
CHARS = '彩雪晴明和泉道式神字'

@lru_cache(maxsize=12)
def premultiplied_lookup(palette):
    lookup = bytearray(256 * 256)
    values = [(p[0] * p[3], p[3] * 255) for p in palette]
    for shade in range(256):
        for alpha in range(256):
            light, opacity = (shade * alpha, alpha * 255)
            lookup[shade * 256 + alpha] = min(range(len(palette)), key=lambda i: 3 * (light - values[i][0]) ** 2 + (opacity - values[i][1]) ** 2)
    return bytes(lookup)

def quantize(rgba, palette):
    from PIL import Image
    table = premultiplied_lookup(tuple(palette))
    transparent = next((i for i, p in enumerate(palette) if p[3] == 0))
    indices = [transparent if a == 0 else table[(r + g + b) // 3 * 256 + a] for r, g, b, a in rgba.get_flattened_data()]
    image = Image.new('P', rgba.size, transparent)
    image.putpalette([x for p in palette for x in p[:3]] + [0] * (768 - 48))
    image.putdata(indices)
    image.info['transparency'] = bytes((p[3] for p in palette))
    return image

def configure(name, *, full=False):
    builder = production.configure_builder(name)
    original_profile = builder.selected_profile

    def profile(slot):
        result = original_profile(slot)
        result['downsample_filter'] = 'BOX'
        return result
    builder.selected_profile = profile
    builder.build_indexed_glyph = quantize
    builder.FULL_COVERAGE = AUDIT / 'production_font_corpus_20261204_r2.json'
    builder.SAMPLE_ROOT = ROOT
    if not full:
        sys.argv = [str(AUDIT / 'build_user_selected_font_resource.py'), name, '--sample']
    return builder

def worker(name):
    configure(name).main()

def sheet():
    sys.path.insert(0, _ptp_config.value('input_ded15ff599'))
    from PIL import Image, ImageDraw, ImageFont
    import build_user_selected_font_preview as selected
    matrix = selected.matrix
    PREVIEW.mkdir(parents=True, exist_ok=True)
    font_file = str(WORK.parent / 'resources/fonts/LXGWWenKai-Regular.ttf')
    label = ImageFont.truetype(font_file, 18)
    title = ImageFont.truetype(font_file, 26)
    image = Image.new('RGB', (1400, 1250), '#1b2430')
    draw = ImageDraw.Draw(image)
    draw.text((20, 10), '雅恋 PSP：0／1／3／4号带描边变体的亮色杂边修复', font=title, fill='white')
    draw.text((20, 52), '相同十字：原生CI4字库编译后独立读回。保留字重、加粗、黑色描边和偏移，只修采样与透明边缘量化。', font=label, fill='#d5dce6')
    draw.text((20, 82), '上排2倍，下面“晴明”6倍最近邻放大；背景按实际透明度合成。静态预览，尚未写入ISO。', font=label, fill='#d5dce6')
    manifest = []

    def strip(folder, name, chars):
        tree, pages = matrix.read_font(folder, name)
        layer = Image.new('RGBA', (len(chars) * 19 + 12, 30))
        x = 6
        for char in chars:
            g, bitmap = matrix.extract_glyph(tree, pages, char)
            top = round(5 - float(g['a']))
            if top < 0 or top + bitmap.height > layer.height:
                raise ValueError(f'Preview clips actual glyph: {name}/{char}')
            layer.alpha_composite(bitmap, (round(x), top))
            x += float(g['width']) + 3
        return layer
    for row, slot in enumerate(SLOTS):
        y = 124 + row * 277
        draw.text((20, y), f'字库 {slot}\u3000带描边变体1', font=label, fill='#f3cd87')
        name = f'textfont{slot}_16_1'
        folders = [WORK / 'plain/font_psb', WORK / 'production_fonts_20261204_r4' / name / 'readback', ROOT / name / 'readback']
        for col, (text, folder) in enumerate(zip(('原版', '汉化旧版', '修复后'), folders)):
            x = 25 + col * 455
            draw.text((x, y + 33), text, font=label, fill='white')
            layer = strip(folder, name, CHARS)
            enlarged = layer.resize((layer.width * 2, layer.height * 2), Image.Resampling.NEAREST)
            image.paste(enlarged, (x, y + 61), enlarged)
            zoom = strip(folder, name, '晴明')
            zoom = zoom.resize((zoom.width * 6, zoom.height * 6), Image.Resampling.NEAREST)
            image.paste(zoom, (x, y + 110), zoom)
        report = production.read_json(ROOT / name / 'resource_build_report.json')
        manifest.append({'resource': name, 'psb_sha256': report['compiled_psb_sha256'], 'parameters': report['baking_parameters'], 'native_palette_reused': True})
    path = PREVIEW / '0134号_带描边字库_亮色杂边修复_实读回对照.png'
    image.save(path)
    probes = []
    for slot in SLOTS:
        name = f'textfont{slot}_16_1'
        source = production.read_json(WORK / 'plain/font_psb' / f'{name}.json')
        sidecar = production.read_json(WORK / 'plain/font_psb' / f'{name}.resx.json')
        pixel = sidecar['Resources'][source['source'][0]['pixel'].rsplit('#', 1)[1]]
        import build_user_selected_font_resource as builder
        palette = builder.native_palette(WORK / 'plain/font_psb' / pixel)
        old = builder.palette_lookup(tuple(palette))[255 * 256 + 1]
        fixed = premultiplied_lookup(tuple(palette))[255 * 256 + 1]
        if palette[fixed][3] > 2:
            raise ValueError('Near-transparent white still becomes a bright halo')
        probes.append({'resource': name, 'input_rgba': [255, 255, 255, 1], 'old_output_rgba': list(palette[old]), 'fixed_output_rgba': list(palette[fixed])})
    output = {'status': 'PREVIEW_READBACK_PASS', 'preview': str(path), 'preview_sha256': production.sha(path), 'resources': manifest, 'near_transparent_white_probes': probes, 'quantization': 'premultiplied luminance and alpha', 'downsample': '16x supersampling with BOX area average', 'other_slots_or_variant0_modified': False, 'runtime_tested': False}
    production.write_json(PREVIEW / 'preview_manifest.json', output)
    print(json.dumps({k: v for k, v in output.items() if k != 'resources'}, ensure_ascii=True, indent=2))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resource')
    parser.add_argument('--sheet-only', action='store_true')
    args = parser.parse_args()
    if args.resource:
        worker(args.resource)
        return
    if not args.sheet_only:
        ROOT.mkdir(exist_ok=True)
        for slot in SLOTS:
            name = f'textfont{slot}_16_1'
            if (ROOT / name / 'resource_build_report.json').exists():
                continue
            with (ROOT / f'{name}.log').open('w', encoding='utf-8') as stream:
                p = subprocess.run([sys.executable, __file__, '--resource', name], stdout=stream, stderr=subprocess.STDOUT)
            if p.returncode:
                raise RuntimeError(f'Preview build failed: {name}')
            print(f'PASS {name}', flush=True)
    sheet()
if __name__ == '__main__':
    main()
