"""Internal selection board; candidate native preview is generated separately."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from PIL import Image, ImageDraw, ImageFont
from project import *
SAMPLE = '天地世界王子公主人心'
FACES = [('原版图集', None), ('思源宋体 SC Regular', ROOT / 'resources/fonts/source-han-serif/SourceHanSerifSC-Regular.otf'), ('寒蝉锦书宋 CC Regular', ROOT / 'resources/fonts/寒蝉锦书宋/ChillJinshuSongCCRegular.otf'), ('霞鹜新致宋', ROOT / 'resources/fonts/霞鹜新致宋/LXGWNeoZhiSong-v1.071.ttf')]
tree = load(WORK / 'font_inventory/0_233_font.json')
atlas = Image.open(WORK / 'font_inventory/0_233_atlas.png').getchannel('A')
glyphs = {g['index']: g for g in tree['m_CharacterRects']}
ui = ImageFont.truetype(str(ROOT / 'resources/fonts/source-han-sans/SourceHanSansSC-Regular.otf'), 22)
canvas = Image.new('RGB', (1230, len(FACES) * 210), '#f4f1e8')
draw = ImageDraw.Draw(canvas)
for i, (label, path) in enumerate(FACES):
    draw.text((20, i * 210 + 5), label, font=ui, fill='#333333')
    metrics = []
    for j, char in enumerate(SAMPLE):
        tile = Image.new('L', (36, 38))
        if path is None:
            g = glyphs[ord(char)]
            u = g['uv']
            v = g['vert']
            w, h = atlas.size
            cut = atlas.crop((round(u['x'] * w), round((1 - u['y']) * h), round((u['x'] + u['width']) * w), round((1 - u['y'] - u['height']) * h)))
            if g['flipped']:
                cut = cut.transpose(Image.Transpose.ROTATE_90)
            tile.paste(cut, (round(4 + v['x']), round(28 - v['y'])))
            metrics.append({'char': char, 'vert': v, 'bbox': tile.getbbox()})
        else:
            hi = Image.new('L', (36 * 8, 38 * 8))
            ImageDraw.Draw(hi).text((4 * 8, 28 * 8), char, font=ImageFont.truetype(str(path), 28 * 8), fill=255, anchor='ls')
            tile = hi.resize((36, 38), Image.Resampling.LANCZOS)
        ink = Image.new('RGB', tile.size, '#202020')
        bg = Image.new('RGB', tile.size, '#f4f1e8')
        bg.paste(ink, (0, 0), tile)
        canvas.paste(bg.resize((108, 114), Image.Resampling.NEAREST), (20 + j * 120, i * 210 + 42))
    if metrics:
        save(WORK / 'original_sample_metrics.json', metrics)
canvas.save(WORK / 'font_inventory/calibration.png')
