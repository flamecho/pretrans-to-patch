"""Original/current native atlas and consumer inventory, without modification."""
from collections import Counter
import sys
import UnityPy
from PIL import Image, ImageDraw, ImageFont
from project import *

def main():
    results = {}
    canvas = Image.new('RGB', (1080, 440), '#f4f1e8')
    draw = ImageDraw.Draw(canvas)
    label_font = ImageFont.truetype(str(ROOT / 'resources/fonts/source-han-sans/SourceHanSansSC-Regular.otf'), 22)
    for row, (tag, root) in enumerate([('原版', WORK / 'original'), ('现有补丁', WORK / 'baseline/atmosphere/contents' / TITLE / 'romfs')]):
        env = UnityPy.load(str(root / 'Data/data.unity3d'))
        fonts = [o for o in env.objects if o.type.name == 'Font']
        print(tag, 'fonts', len(fonts), flush=True)
        results[tag] = []
        for obj in fonts:
            tree = obj.read_typetree()
            tx = obj.assets_file.objects[tree['m_Texture']['m_PathID']].read()
            image = tx.image
            record = {k: v for k, v in tree.items() if k not in ('m_CharacterRects', 'm_KerningValues', 'm_FontData')}
            record.update(asset=obj.assets_file.name, path_id=obj.path_id, glyphs=len(tree['m_CharacterRects']), fontdata_bytes=len(tree.get('m_FontData', b'')), atlas=[image.width, image.height], samples=[g for g in tree['m_CharacterRects'] if g['index'] in map(ord, '天地世界王子公主人心A2，。あ')])
            results[tag].append(record)
            save(WORK / 'font_inventory' / f'{row}_{obj.path_id}_font.json', tree)
            image.save(WORK / 'font_inventory' / f'{row}_{obj.path_id}_atlas.png')
            draw.text((25, row * 215 + 10), f"{tag}：{tree['m_Name']} / 导入字号 {tree['m_FontSize']}", font=label_font, fill='#252525')
            glyphs = {g['index']: g for g in tree['m_CharacterRects']}
            for col, ch in enumerate('天地世界王子公主人心'):
                g = glyphs[ord(ch)]
                u = g['uv']
                w, h = image.size
                box = (round(u['x'] * w), round((1 - u['y']) * h), round((u['x'] + u['width']) * w), round((1 - u['y'] - u['height']) * h))
                cut = image.crop(box)
                if g['flipped']:
                    cut = cut.transpose(Image.Transpose.ROTATE_90)
                cut = cut.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                alpha = cut.getchannel('A')
                ink = Image.new('RGB', cut.size, '#202020')
                bg = Image.new('RGB', cut.size, '#f4f1e8')
                bg.paste(ink, (0, 0), alpha)
                canvas.paste(bg.resize((cut.width * 3, cut.height * 3), Image.Resampling.NEAREST), (25 + col * 102, row * 215 + 65))
    save(WORK / 'font_inventory.json', results)
    canvas.save(WORK / 'font_inventory/original_vs_current.png')
if __name__ == '__main__':
    (WORK / 'font_inventory').mkdir(exist_ok=True)
    main()
