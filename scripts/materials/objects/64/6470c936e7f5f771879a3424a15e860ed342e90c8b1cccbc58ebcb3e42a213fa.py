"""Compare bounded native-format samples before selecting the font proposal."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw
from font_format import read_font, decode, utf8key
from make_font_preview import WORK, FONT_ROOT, SAMPLE, LABEL, SMALL, subset, compose, independent_decode, bake_glyph_round
OUT = WORK / 'font_previews' / 'calibration_v1'

def stats(images):
    data = np.concatenate([np.asarray(img).reshape(-1, 4) for img in images])
    return {'opaque_pixels': int((data[:, 3] > 24).sum()), 'white_pixels': int(((data[:, 0] > 192) & (data[:, 3] > 192)).sum()), 'premultiplied_fill_area': float((data[:, 0].astype(float) * data[:, 3] / 65025).sum())}

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    all_metrics = []
    for name, plans in (('advfont.ffu', [('Sans Medium 68 / edge3', 'source-han-sans/SourceHanSansSC-Medium.otf', 68, 64, 3), ('Sans Bold 68 / edge3', 'source-han-sans/SourceHanSansSC-Bold.otf', 68, 64, 3), ('Sans Bold 70 / edge3', 'source-han-sans/SourceHanSansSC-Bold.otf', 70, 65, 3), ('Serif Bold 68 / edge3', 'source-han-serif/SourceHanSerifSC-Bold.otf', 68, 61.5, 3)]), ('font_Normal.ffu', [('Serif SemiBold 58 / edge1.4', 'source-han-serif/SourceHanSerifSC-SemiBold.otf', 58, 60, 1.4), ('Serif Bold 58 / edge1.8', 'source-han-serif/SourceHanSerifSC-Bold.otf', 58, 60, 1.8), ('Serif Bold 60 / edge1.8', 'source-han-serif/SourceHanSerifSC-Bold.otf', 60, 60, 1.8)])):
        raw = (WORK / 'original_fonts' / name).read_bytes()
        source = read_font(raw)
        original_images = [decode(source, c)[0] for c in SAMPLE]
        rows = [('原版', original_images)]
        metrics = [{'native': name, 'plan': 'original', **stats(original_images)}]
        for index, (label, file, size, baseline, edge) in enumerate(plans):
            replacements = {}
            for char in SAMPLE:
                g = source['glyphs'][source['mapping'][utf8key(char)]]
                bitmap = bake_glyph_round(char, FONT_ROOT / file, g['width'], g['height'], source['palette'], raster_size=size, baseline=baseline, outline=edge, supersample=4)
                replacements[char] = (g['width'], g['height'], bitmap)
            path = OUT / (name + f'.candidate{index}.ffu')
            path.write_bytes(subset(raw, SAMPLE, replacements))
            images = [independent_decode(path, c)[0] for c in SAMPLE]
            rows.append((label, images))
            metrics.append({'native': name, 'plan': label, **stats(images)})
        width = max(1150, sum((i.width for i in original_images)) + 320)
        height = sum((max((i.height for i in row[1])) + 45 for row in rows)) + 45
        canvas = Image.new('RGB', (width, height), '#eef0f3')
        draw = ImageDraw.Draw(canvas)
        draw.text((12, 6), name + ' / native FFU sample calibration', font=LABEL, fill='#142035')
        y = 45
        for label, images in rows:
            draw.text((10, y + 25), label, font=SMALL, fill='#142035')
            canvas.paste(compose(images), (310, y))
            y += max((i.height for i in images)) + 45
        canvas.save(OUT / (name + '_候选校准.png'))
        all_metrics.extend(metrics)
    (OUT / 'metrics.json').write_text(json.dumps(all_metrics, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(all_metrics, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
