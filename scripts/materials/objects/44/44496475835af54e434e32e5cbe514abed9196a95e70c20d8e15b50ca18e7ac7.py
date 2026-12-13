"""Render unchanged written Alpha8 samples with selectable native-shadow tints."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_fdbd0264e7 as _ptp_config
from dual_common import *
from PIL import Image, ImageDraw, ImageFont
import UnityPy
source = W / 'alpha8/native8_samples/main/Media/resources.assets'
env = UnityPy.load(str(source))
objects = {o.path_id: o for o in env.objects}
font = objects[4384].read_typetree()
texture = objects[10].read_typetree()
assert (texture['m_TextureFormat'], texture['m_Width'], texture['m_Height']) == (1, 2048, 4096)
data = source.with_name('resources.assets.resS').read_bytes()
assert len(data) == 8388608
atlas = Image.frombytes('L', (2048, 4096), data).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
records = {g['index']: g for g in font['m_CharacterRects']}
styles = [('A 原版阴影', [(128, 128, 128, 192), (200, 200, 200, 64)]), ('B 适度加深', [(64, 64, 64, 224), (96, 96, 96, 160)]), ('C 明显加深', [(32, 32, 32, 255), (64, 64, 64, 224)])]

def render(text, background, tints):
    canvas = Image.new('RGBA', (round(sum((records[ord(c)]['advance'] for c in text))) + 24, 46), (*background, 255))
    for (dx, dy), tint in zip([(-1, -1), (1, 1), (0, 0)], tints + [(255, 255, 255, 255)]):
        cursor = 12.0
        for c in text:
            g = records[ord(c)]
            uv = g['uv']
            box = (round(uv['x'] * 2048), round((1 - uv['y']) * 4096), round((uv['x'] + uv['width']) * 2048), round((1 - uv['y'] - uv['height']) * 4096))
            mask = atlas.crop(box).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            layer = Image.new('RGBA', mask.size, (*tint[:3], 255))
            layer.putalpha(mask.point(lambda v: (v * tint[3] + 127) // 255))
            canvas.alpha_composite(layer, (round(cursor + g['vert']['x']) + dx, 29 - round(g['vert']['y']) + dy))
            cursor += g['advance']
    return canvas.convert('RGB')
canvas = Image.new('RGB', (1600, 1040), 'white')
draw = ImageDraw.Draw(canvas)
label = ImageFont.truetype(_ptp_config.value('input_8bb0c91bac'), 22)
small = ImageFont.truetype(_ptp_config.value('input_8bb0c91bac'), 17)
draw.text((24, 16), 'Alpha8 阴影加深对照：字库仍为原版格式、尺寸和8 MiB', font=label, fill=(25, 30, 36))
draw.text((24, 52), '三行使用同一份已写入字库；白色笔画、字号、位置、字距及阴影偏移完全相同，仅模拟阴影颜色和不透明度。', font=small, fill=(65, 65, 70))
for row, (name, tints) in enumerate(styles):
    y = 105 + row * 275
    draw.text((24, y), name, font=label, fill=(25, 30, 36))
    for col, bg in enumerate([(240, 234, 217), (38, 43, 50), (255, 255, 255)]):
        x = 24 + col * 520
        picture = render('春夏秋冬花月山水天地', bg, tints)
        canvas.paste(picture, (x, y + 43))
        canvas.paste(picture.resize((picture.width * 2, picture.height * 2), Image.Resampling.NEAREST), (x, y + 94))
        canvas.paste(render('「千寻，差不多该走了吧……」', bg, tints), (x, y + 195))
draw.text((24, 956), '实际Alpha8字形＋原生偏移的CPU颜色对照；新增阴影参数尚未写入游戏，不是实机截图。', font=small, fill=(65, 65, 70))
draw.text((24, 989), '加深阴影不需要改字库像素、扩充纹理或更换字体；选定后再同步到两部各自的原生参数。', font=small, fill=(65, 65, 70))
path = DOC / 'Alpha8_阴影加深_A_B_C对照.png'
canvas.save(path)
save(DOC / 'Alpha8_阴影加深候选参数.json', dict(status='PREVIEW_ONLY_NATIVE_PARAMETER_LOCATION_AUDIT_PENDING', preview=str(path), font_stream_sha256=sha(data), font_texture_bytes=8388608, original_offsets=[[-1, -1], [1, 1]], fore_rgba=[255, 255, 255, 255], styles=[dict(name=n, shadow_rgba=t) for n, t in styles], font_source=str(source), game_modified=False, runtime_tested=False))
log(_ptp_config.value('text_data_5379dc0a09'))
print(path)
