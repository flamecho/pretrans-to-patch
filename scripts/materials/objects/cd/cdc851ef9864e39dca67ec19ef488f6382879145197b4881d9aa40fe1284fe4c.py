"""Correct the old CPU preview against the actual original color conversion IL."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from empty_common import *
from PIL import Image, ImageDraw, ImageFont
import shutil
import UnityPy

def execute_color(instructions, arguments):
    stack, locals_ = ([], {})
    for ins in instructions:
        op, operand = (ins['op'], ins.get('operand'))
        if op.startswith('ldarg.'):
            stack.append(arguments[int(op.split('.')[1])])
        elif op.startswith('stloc.'):
            key = int(str(operand).split('_')[1]) if op == 'stloc.s' else int(op.split('.')[1])
            locals_[key] = stack.pop()
        elif op.startswith('ldloc.'):
            key = int(str(operand).split('_')[1]) if op == 'ldloc.s' else int(op.split('.')[1])
            stack.append(locals_[key])
        elif op in ['ldc.i4', 'ldc.i4.s']:
            stack.append(int(operand) & 4294967295)
        elif op.startswith('ldc.i4.'):
            stack.append(int(op.rsplit('.', 1)[1]))
        elif op in ['shr.un', 'shl', 'and', 'mul', 'div.un', 'add']:
            right, left = (stack.pop(), stack.pop())
            value = {'shr.un': lambda: left >> right, 'shl': lambda: left << right, 'and': lambda: left & right, 'mul': lambda: left * right, 'div.un': lambda: left // right, 'add': lambda: left + right}[op]()
            stack.append(value & 4294967295)
        elif op == 'ret':
            assert len(stack) == 1
            return stack[0]
        else:
            raise ValueError(op)
    raise ValueError('Missing return')

def read_font(path, font_id):
    env = UnityPy.load(str(path))
    objects = {o.path_id: o for o in env.objects}
    tree, tex = (objects[font_id].read_typetree(), objects[10].read_typetree())
    assert tex['m_TextureFormat'] == 1
    stream = tex['m_StreamData']
    data = path.with_name(stream['path']).read_bytes()[stream['offset']:stream['offset'] + stream['size']]
    atlas = Image.frombytes('L', (tex['m_Width'], tex['m_Height']), data).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    records = {g['index']: g for g in tree['m_CharacterRects']}
    return (atlas, records)

def render(font, text, background, wrong_alpha=False):
    atlas, records = font
    image = Image.new('RGBA', (round(sum((records[ord(c)]['advance'] for c in text))) + 24, 42), (*background, 255))
    layers = [(-1, -1, (128, 128, 128, 192 if wrong_alpha else 255)), (1, 1, (200, 200, 200, 64 if wrong_alpha else 255)), (0, 0, (255, 255, 255, 255))]
    for dx, dy, color in layers:
        pen = 12.0
        for char in text:
            record = records[ord(char)]
            uv = record['uv']
            box = (round(uv['x'] * atlas.width), round((1 - uv['y']) * atlas.height), round((uv['x'] + uv['width']) * atlas.width), round((1 - uv['y'] - uv['height']) * atlas.height))
            mask = atlas.crop(box).transpose(Image.Transpose.ROTATE_90 if record['flipped'] else Image.Transpose.FLIP_TOP_BOTTOM)
            layer = Image.new('RGBA', mask.size, color[:3] + (255,))
            layer.putalpha(mask.point([round(v * color[3] / 255) for v in range(256)]))
            image.alpha_composite(layer, (round(pen + record['vert']['x']) + dx, 28 - round(record['vert']['y']) + dy))
            pen += record['advance']
    return image.convert('RGB')

def main():
    target = DOC / '原版截图与更正A效果_实际字库对照.png'
    assert not target.exists()
    original_types = json.loads(Path(_ptp_config.value('input_31e639422e')).read_text('utf-8-sig'))
    dx = next((t for t in original_types if t['type'] == 'mv_DirectX.DXDef'))
    method = next((m for m in dx['methods'] if m['name'] == 'D3DCOLOR_ARGB_To_RichTextColor_Alpha_BaseColor'))
    instructions = method['instructions']
    values = []
    for packed, expected in [(3229646976, 2155905279), (1086900424, 3368601855), (4294967295, 4294967295)]:
        got = execute_color(instructions, [packed, 255, 4294967295])
        assert got == expected
        for alpha in [0, 1, 64, 192, 255]:
            result = execute_color(instructions, [packed, alpha, 4294967295])
            assert result & 255 == alpha
        values.append(dict(packed_argb=f'{packed:08x}', actual_rich_text_rgba=f'{got:08x}', text_alpha=255))
    screenshot = Path(_ptp_config.value('input_f523236353'))
    archived = DOC / '用户提供的原版文字效果.png'
    assert not archived.exists()
    shutil.copyfile(screenshot, archived)
    original = read_font(DUAL / 'alpha8/main_original/Media/resources.assets', 4384)
    current = read_font(DUAL / 'alpha8/full_native8_A_verified/sealed_readback/main/Media/resources.assets', 4384)
    sample = '春夏秋冬花月山水天地'
    label_font = ImageFont.truetype(_ptp_config.value('input_d41e71dbb5'), 20)
    small_font = ImageFont.truetype(_ptp_config.value('input_d41e71dbb5'), 16)
    canvas = Image.new('RGB', (1600, 1080), 'white')
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 16), '原版截图参照与更正后的 A 效果：不改游戏颜色参数', font=label_font, fill='#171c24')
    draw.text((24, 51), '用户提供的原版画面（原尺寸保留）：', font=small_font, fill='#444444')
    reference = Image.open(screenshot).convert('RGB')
    canvas.paste(reference, (24, 79))
    draw.text((24, 302), '原生颜色转换会用当前文字 Alpha 覆盖常量高字节；下方以文字完全显示时 Alpha=255 计算。', font=small_font, fill='#444444')
    draw.text((24, 330), '原版与中文均从实际 Alpha8 字库回读；每栏上为原像素，下为 2× 最近邻放大。', font=small_font, fill='#444444')
    backgrounds = [(255, 255, 255), (240, 234, 217), (38, 43, 50)]
    rows = [('原日文字库 + 更正后的原生颜色', original, False), ('中文 A 字库 + 更正后的原生颜色', current, False), ('此前错误预览（已作废）：误乘常量高字节，灰边过淡', current, True)]
    for row, (name, font, wrong) in enumerate(rows):
        y = 373 + row * 190
        draw.text((24, y), name, font=label_font, fill='#171c24')
        for col, bg in enumerate(backgrounds):
            image = render(font, sample, bg, wrong)
            x = 24 + col * 520
            canvas.paste(image, (x, y + 34))
            canvas.paste(image.resize((image.width * 2, image.height * 2), Image.Resampling.NEAREST), (x, y + 80))
    draw.text((24, 958), 'CPU 静态合成，未复现 GPU 采样、画面缩放或特定场景效果；不能当作实机截图。', font=small_font, fill='#444444')
    draw.text((24, 986), '旧 A/B/C 图不能用来判断实机灰边深浅；本轮尚未对字库或阴影常量做视觉改写。', font=small_font, fill='#444444')
    canvas.save(target)
    proof = dict(status='CORRECTED_CPU_PREVIEW_NOT_RUNTIME_VALIDATION', original_screenshot=str(archived), screenshot_sha256=sha(archived), preview=str(target), sample=sample, sample_characters=10, conversion_method_token=method['token'], conversion_il_executed=True, conversions=values, foreground_and_two_offset_layers=True, native_constants_modified=False, glyphs_modified=False, previous_previews_invalidated=[str(DUAL / 'prepare_alpha8_plan.py'), str(DUAL / 'preview_deeper_alpha8_shadow.py')], visual_defect_fixed_in_game=False, runtime_tested=False)
    save(DOC / '旧预览作废与颜色转换更正.json', proof)
    log(_ptp_config.value('text_data_f96a995ee6'))
    print(target)
if __name__ == '__main__':
    main()
