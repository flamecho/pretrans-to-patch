"""Decode actual UF glyphs at positions returned by this title's native setter."""
from PIL import Image, ImageDraw, ImageFont
from project import *
from verify_beasts_wrap import BeastsRenderer, nameplate_frames

def main():
    names = ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')
    image = (WORK / 'native_v101/main.patched.flat').read_bytes()
    blobs = {label: {n: (WORK / folder / n).read_bytes() for n in names} for label, folder in (('旧版', 'fonts_baseline'), ('修正版', 'fonts_full'))}
    renderers = {label: BeastsRenderer(image, [b[n] for n in names]) for label, b in blobs.items()}
    uf = font_helper('uf_font')
    decode = font_helper('indexed_uf').decode_glyph
    fonts = {label: {n: uf.read_font(b) for n, b in fontblobs.items()} for label, fontblobs in blobs.items()}
    font_path = load(WORK / 'font_preview_v2/preview_proof.json')['profiles'][2]['font']
    titlefont = ImageFont.truetype(font_path, 25)
    labelfont = ImageFont.truetype(font_path, 20)
    canvas = Image.new('RGB', (1280, 960), (240, 242, 245))
    draw = ImageDraw.Draw(canvas)
    draw.text((25, 15), '数字字库修正对比 · 游戏UF位图＋原生字形位置', font=titlefont, fill=(30, 35, 45))
    draw.text((25, 52), '静态CPU预览；图中放大3倍。汉字、字体家族、描边与基线保持原设置。', font=labelfont, fill=(65, 70, 80))
    fixtures = []
    for row, (name, index, title) in enumerate((('advfont.ffu', 1, '宋体'), ('advfont2.ffu', 2, '圆体'), ('sysfont.ffu', 0, '系统黑体'))):
        y = 95 + row * 280
        draw.text((25, y), title, font=titlefont, fill=(30, 35, 45))
        for column, (label, renderer) in enumerate(renderers.items()):
            x = 25 + column * 620
            draw.text((x, y + 40), label, font=labelfont, fill=(40, 45, 60))
            tile = Image.new('RGBA', (585, 192), (70, 78, 90, 255))
            result = renderer.render('0123456789', font_index=index, font_size=28, call_site=274924, spacing=-4)
            result2 = renderer.render('塔哨兵2', font_index=index, font_size=28, call_site=274924, spacing=-4)
            for placed, topbase in ((result, 0), (result2, 30)):
                for g in placed['placements']:
                    glyph = decode(blobs[label][name], g['char'])
                    w, h, _ = fonts[label][name].glyphs[fonts[label][name].mapping[uf.utf8key(g['char'])]]
                    scale = (g['right'] - g['left']) / w
                    top = g['y'] - h * scale / 2
                    glyph = glyph.resize((max(1, round(w * scale * 3)), max(1, round(h * scale * 3))), Image.Resampling.LANCZOS)
                    tile.alpha_composite(glyph, (round(g['left'] * 3) + 6, round((topbase + top) * 3) + 5))
            canvas.paste(tile.convert('RGB'), (x, y + 73))
            fixtures.append({'font': name, 'version': label, 'digits': result, 'nameplate': result2})
    out = WORK / 'previews/digits_before_after.png'
    out.parent.mkdir(exist_ok=True)
    canvas.save(out)
    save(out.with_suffix('.json'), {'actual_native_bitmaps': True, 'native_placement': True, 'magnification': 3, 'runtime_tested': False, 'fixtures': fixtures})
    print(out)
if __name__ == '__main__':
    main()
