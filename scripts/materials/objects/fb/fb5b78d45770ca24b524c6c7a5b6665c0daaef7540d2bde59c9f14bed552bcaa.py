raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
from PIL import Image, ImageDraw, ImageFont
import numpy as np

def stamp(text, tr, atlas):
    glyphs = {g['m_Index']: g for g in tr['m_GlyphTable']}
    chars = {c['m_Unicode']: c['m_GlyphIndex'] for c in tr['m_CharacterTable']}
    out = Image.new('RGBA', (1200, 125), (0, 0, 0, 0))
    x = 18
    for c in text:
        g = glyphs[chars[ord(c)]]
        r = g['m_GlyphRect']
        m = g['m_Metrics']
        a = atlas.crop((r['m_X'], 4096 - r['m_Y'] - r['m_Height'], r['m_X'] + r['m_Width'], 4096 - r['m_Y']))
        alpha = np.clip((np.asarray(a, dtype=float) - 116) * 255 / 24, 0, 255).astype(np.uint8)
        ink = Image.new('RGBA', a.size, (238, 225, 188, 255))
        ink.putalpha(Image.fromarray(alpha))
        size = (max(1, round(ink.width * 2)), max(1, round(ink.height * 2)))
        ink = ink.resize(size, Image.Resampling.LANCZOS)
        out.alpha_composite(ink, (round(x + m['m_HorizontalBearingX'] * 2), round(95 - m['m_HorizontalBearingY'] * 2)))
        x += m['m_HorizontalAdvance'] * 2 + 20
    return out

def main():
    member = 'Data/StreamingAssets/aa/Switch/prefab_assets_all_62cef09ff6766fb58fdb546acc742f85.bundle'
    original = UnityPy.load(str(SOURCE / member))
    final = UnityPy.load(str(BUILD11 / 'font_delta' / member))
    a = {o.path_id: o for o in original.objects}
    b = {o.path_id: o for o in final.objects}
    image = Image.new('RGB', (1300, 710), (39, 40, 48))
    d = ImageDraw.Draw(image)
    label = ImageFont.truetype(_ptp_config.value('input_352b4db937'), 24)
    d.text((28, 15), '游戏原字库 → 思源宋体 Heavy（写入资源后回读）', font=label, fill='white')
    y = 62
    for obj in original.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        tr = obj.read_typetree()
        if 'm_CharacterTable' not in tr:
            continue
        point = int(tr['m_FaceInfo']['m_PointSize'])
        new = b[obj.path_id].read_typetree()
        for text, t, objs, title in (('桜愛読夢気関変伝髪姫', tr, a, tr['m_Name']), ('樱爱读梦气关变传发姬', new, b, f'对应中文：Source Han Serif SC Heavy / {point} pt')):
            tex = objs[t['m_AtlasTextures'][0]['m_PathID']].read().image.getchannel('A')
            d.text((28, y), title, font=label, fill=(207, 192, 149))
            image.paste(stamp(text, t, tex), (28, y + 28), stamp(text, t, tex))
            y += 151
    out = BUILD11 / 'native_font_readback_comparison.png'
    image.save(out)
    print(out)
if __name__ == '__main__':
    main()
