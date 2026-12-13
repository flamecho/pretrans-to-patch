raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import zipfile
import UnityPy
from PIL import Image, ImageDraw
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_d6cff8e8f1')
output = Image.new('RGB', (850, 350), '#ffffff')
draw = ImageDraw.Draw(output)
paths = [('source', UnityPy.load(str(w / 'data.unity3d'))), ('old_patch', UnityPy.load(str(w / 'font_rebuilt.unity3d')))]
for row, (label, env) in enumerate(paths):
    obj, = [o for o in env.objects if o.type.name == 'Font']
    d = obj.read_typetree()
    tx = obj.assets_file.objects[d['m_Texture']['m_PathID']].read()
    im = tx.image.getchannel('A')
    W, H = im.size
    print(label, im.size)
    for col, char in enumerate('Aあ不，。'):
        g = next((x for x in d['m_CharacterRects'] if x['index'] == ord(char)))
        u = g['uv']
        x = round(u['x'] * W)
        right = round((u['x'] + u['width']) * W)
        top = round((1 - u['y']) * H)
        bottom = round((1 - u['y'] - u['height']) * H)
        cut = im.crop((x, top, right, bottom))
        if g['flipped']:
            cut = cut.transpose(Image.Transpose.ROTATE_90)
        tile = Image.new('RGB', cut.size, 'black')
        tile.paste('white', (0, 0, *cut.size), cut)
        tile = tile.resize((100, 120), Image.Resampling.NEAREST)
        output.paste(tile, (col * 160 + 20, row * 160 + 30))
        draw.text((col * 160 + 20, row * 160 + 5), label + ' ' + hex(ord(char)), fill='black')
output.save(w / 'repair_source_orient.png')
