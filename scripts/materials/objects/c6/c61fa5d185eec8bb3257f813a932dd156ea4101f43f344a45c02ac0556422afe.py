"""Render accepted r6 native glyphs, never vector-font substitutes."""
from __future__ import annotations
import _ptp_source_config_764740c6c9 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
ROOT = WORK / 'production_fonts_20261204_r6'
OUT = WORK / 'preview/final_visible_extension_20261204_r1'
CHARS = '劫泞腴诵醺黝彩雪'
sys.path.insert(0, _ptp_config.value('input_fbb8845a23'))
from PIL import Image, ImageDraw, ImageFont
import build_font_similarity_matrix as matrix

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def main():
    OUT.mkdir(parents=True, exist_ok=False)
    font = str(WORK.parent / 'resources/fonts/LXGWWenKai-Regular.ttf')
    labels = ImageFont.truetype(font, 13)
    title = ImageFont.truetype(font, 19)
    families = {0: '霞鹜975黑 400W', 1: '霞鹜文楷 Light', 2: '文渊圆体 Regular 400', 3: '霞鹜975黑 400W', 4: '霞鹜975黑 400W', 5: '文渊圆体 Regular 400'}
    image = Image.new('RGB', (800, 400), '#dce2e8')
    draw = ImageDraw.Draw(image)
    draw.text((14, 9), '雅恋 PSP：最终字库新增字实读回', font=title, fill='#172635')
    draw.text((14, 37), '劫泞腴诵醺黝彩雪\u3000｜\u300016px原尺寸，直接使用编译读回的调色板与字形度量', font=labels, fill='#243747')
    columns = [(130, 0, '#172331', '深底／变体0'), (294, 1, '#172331', '深底／变体1'), (458, 0, '#f5f3ec', '浅底／变体0'), (622, 1, '#f5f3ec', '浅底／变体1')]
    for x, _, _, label in columns:
        draw.text((x, 65), label, font=labels, fill='#243747')
    resources = []
    for slot in range(6):
        y = 92 + slot * 48
        draw.text((14, y + 2), f'字库 {slot}', font=labels, fill='#172635')
        draw.text((14, y + 20), '文渊圆体' if slot in (2, 5) else 'Light' if slot == 1 else '975黑400W', font=labels, fill='#3d5062')
        for variant in (0, 1):
            name = f'textfont{slot}_16_{variant}'
            folder = ROOT / name / 'readback'
            tree, pages = matrix.read_font(folder, name)
            strip = Image.new('RGBA', (148, 30))
            x = 5.0
            glyphs = []
            for char in CHARS:
                g, bitmap = matrix.extract_glyph(tree, pages, char)
                top = round(6 - float(g['a']))
                assert top >= 0 and top + bitmap.height <= strip.height
                assert round(x) + bitmap.width <= strip.width
                strip.alpha_composite(bitmap, (round(x), top))
                glyphs.append({'character': char, 'metrics': g, 'bitmap_rgba_sha256': hashlib.sha256(bitmap.tobytes()).hexdigest()})
                x += float(g['width']) + 1
            for col_x, v, bg, _ in columns:
                if v != variant:
                    continue
                panel = Image.new('RGB', strip.size, bg)
                panel.paste(strip, (0, 0), strip)
                image.paste(panel, (col_x, y + 3))
            resources.append({'resource': name, 'selected_family': families[slot], 'readback_json': str(folder / f'{name}.json'), 'readback_json_sha256': sha(folder / f'{name}.json'), 'compiled_psb_sha256': sha(ROOT / name / 'built' / f'{name}.psb'), 'glyphs': glyphs})
    native = OUT / '六套字库_新增六字_深浅底_原尺寸.png'
    zoom = OUT / '六套字库_新增六字_深浅底_4倍最近邻.png'
    image.save(native)
    image.resize((image.width * 4, image.height * 4), Image.Resampling.NEAREST).save(zoom)
    manifest = {'status': 'NATIVE_READBACK_PREVIEW_PASS', 'characters': CHARS, 'font_size': 16, 'font_root': str(ROOT), 'source_of_pixels': 'Compiled PSP r6 PSB independent readback atlas with original CI4 palette', 'draw_rule': 'Actual glyph width step +1px preview gutter; y=6-glyph.a; no per-glyph recentering or vector substitution', 'previews': [{'path': str(p), 'sha256': sha(p), 'size': list(Image.open(p).size)} for p in (native, zoom)], 'resources': resources, 'runtime_tested': False}
    path = OUT / 'preview_manifest.json'
    with path.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write('\n')
    assert read(path) == manifest
    print(json.dumps({'previews': manifest['previews'], 'manifest': str(path), 'manifest_sha256': sha(path)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
