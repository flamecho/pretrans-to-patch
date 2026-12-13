raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
import sys
import json
import functools
import struct
sys.path[:0] = [str(Path(__file__).parent), _ptp_config.value('input_c3e251dd3f'), _ptp_config.value('input_15838dee71'), _ptp_config.value('input_f3ca2cec6b')]
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from _lib.indexed_uf import decode_glyph
from native_raster import bake_glyph
from bws_ffu_font import read_uf, write_uf, utf8key
ROOT = Path(__file__).parent
FONTS = Path(_ptp_config.value('input_f9b3d6da48'))
SAMPLE = '天地世界光明永遠約束'
ImageFont.truetype = functools.lru_cache(maxsize=128)(ImageFont.truetype)

def decode_raw(raw, w, h, palette):
    stride = (w + 7) // 8 * 8
    a = np.frombuffer(raw, dtype=np.uint8).reshape(h, stride // 2)
    indices = np.empty((h, stride), dtype=np.uint8)
    indices[:, ::2] = a >> 4
    indices[:, 1::2] = a & 15
    return Image.fromarray(np.asarray(palette, dtype=np.uint8)[indices[:, :w]], 'RGBA')

def channels(image):
    a = np.asarray(image, dtype=np.float32) / 255
    return np.stack((a[:, :, 0] * a[:, :, 3], a[:, :, 3]), axis=2)

def metrics(image):
    a = channels(image)
    yy, xx = np.where(a[:, :, 0] > 0.5)
    return dict(area=float(a[:, :, 0].sum()), bounds=[int(xx.min()), int(yy.min()), int(xx.max() + 1), int(yy.max() + 1)])

def score(images, originals):
    losses = []
    for a, b in zip(images, originals):
        ac, bc = (channels(a), channels(b))
        ma, mb = (metrics(a), metrics(b))
        bounds = np.mean(np.abs(np.array(ma['bounds']) - mb['bounds']))
        area = abs(np.log(ma['area'] / mb['area']))
        mse = np.mean((ac - bc) ** 2)
        losses.append(float(mse + 0.1 * area + 0.025 * bounds))
    return float(np.mean(losses))

def run():
    report = []
    for name, w, h, sizes, baselines, outlines in [('advfont.ffu', 39, 50, [33.5, 34, 34.5], [37.5, 38], [2.5, 2.75]), ('sysfont.ffu', 27, 39, [26, 26.5, 27], [30.5, 31], [0.25, 0.5])]:
        source = (ROOT / 'inputs' / name).read_bytes()
        originals = [decode_glyph(source, c) for c in SAMPLE]
        palette = [tuple(source[40 + i * 4:44 + i * 4]) for i in range(16)]
        perfont = []
        candidates = sorted((FONTS / 'source-han-serif').glob('*.otf'))
        candidates += sorted((FONTS / 'genryu-font').glob('*.otf'))
        candidates += sorted((FONTS / 'genyo-font').glob('*.otf'))
        for font in candidates:
            cache_path = ROOT / 'preview' / (name + '_' + font.stem + '_fit_v2.json')
            if cache_path.exists():
                perfont.append(json.loads(cache_path.read_text(encoding='utf-8')))
                continue
            best = None
            for size in sizes:
                for baseline in baselines:
                    for embolden in [0.25, 0.5]:
                        for outline in outlines:
                            setting = dict(raster_size=size, baseline=baseline, embolden=embolden, outline=outline, outline_gray=0 if name.startswith('adv') else 135, outline_alpha=255 if name.startswith('adv') else 64, edge_softness=0.35 if name.startswith('adv') else 0.15)
                            try:
                                imgs = [decode_raw(bake_glyph(c, font, w, h, palette, **setting), w, h, palette) for c in SAMPLE]
                            except ValueError:
                                continue
                            loss = score(imgs, originals)
                            if best is None or loss < best['score']:
                                best = dict(font=str(font), file=name, score=loss, settings=setting, metrics=[metrics(im) for im in imgs])
            if best:
                perfont.append(best)
                cache_path.write_text(json.dumps(best, ensure_ascii=False, indent=2), encoding='utf-8')
                print(json.dumps(dict(file=name, font=font.name, score=best['score'], settings=best['settings']), ensure_ascii=False), flush=True)
        report.append(dict(file=name, width=w, height=h, candidates=sorted(perfont, key=lambda r: r['score'])))
    (ROOT / 'candidate_fit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    label = ImageFont.truetype(str(FONTS / 'LXGWWenKai-Regular.ttf'), 18)
    total = sum((1 + len(r['candidates']) for r in report))
    canvas = Image.new('RGB', (1180, 90 * total + 65), '#edf0f4')
    draw = ImageDraw.Draw(canvas)
    draw.text((20, 10), 'Period Cube · 候选自然栅格尺寸试排（非最终预览）', font=label, fill='#182230')
    y = 50
    for row in report:
        source = (ROOT / 'inputs' / row['file']).read_bytes()
        palette = [tuple(source[40 + i * 4:44 + i * 4]) for i in range(16)]
        entries = [('原版 ' + row['file'], [decode_glyph(source, c) for c in SAMPLE])]
        for c in row['candidates']:
            text = Path(c['font']).name + ' ' + f"{c['score']:.3f}"
            images = [decode_raw(bake_glyph(ch, c['font'], row['width'], row['height'], palette, **c['settings']), row['width'], row['height'], palette) for ch in SAMPLE]
            entries.append((text, images))
        for text, images in entries:
            draw.text((20, y + 4), text, font=label, fill='#182230')
            draw.rectangle((455, y, 1160, y + 82), fill='#555555')
            x = 465
            for im in images:
                im = im.resize((round(im.width * 1.5), round(im.height * 1.5)), Image.Resampling.NEAREST)
                canvas.paste(im, (x, y + 3), im)
                x += im.width + 5
            y += 90
    canvas.save(ROOT / 'preview/candidate_contact.png')
if __name__ == '__main__':
    run()
