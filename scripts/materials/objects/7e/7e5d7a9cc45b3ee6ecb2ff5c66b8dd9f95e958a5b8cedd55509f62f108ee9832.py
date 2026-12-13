"""Bounded original CPU readers/append branch; no OS, GPU or game execution."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from native_core import *
from font_format import read_font, decode, utf8key
from inspect_native import assembly
from PIL import Image, ImageDraw, ImageFont

def return_value(cpu, value):
    cpu.reg_write(UC_ARM64_REG_X0, value)
    cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))

def main():
    fonts = {name: (WORK / 'fonts_final' / (name + '.ffu')).read_bytes() for name in ('sysfont', 'advfont', 'font_Normal')}
    c = NativeCore(fonts)
    required = json.loads((WORK / 'fonts_final/required_characters.json').read_text('utf-8'))
    output = c.arena + 1310720
    coverage = []
    for index, name in enumerate(('sysfont', 'advfont', 'font_Normal')):
        f = read_font(fonts[name])
        checked = []
        for char in required:
            c.cpu.mem_write(output, bytes(8))
            result = c.invoke(1227408, [c.font_states[index], utf8key(char), output, output + 4])
            sizes = list(struct.unpack('<2I', c.cpu.mem_read(output, 8)))
            expected = f['glyphs'][f['mapping'][utf8key(char)]]
            assert result == 1 and sizes == [expected['width'], expected['height']], (name, char, result, sizes)
            checked.append([char, *sizes])
        coverage.append({'native': name, 'checked': len(checked), 'result_sha256': sha(json.dumps(checked, ensure_ascii=False).encode('utf-8')), 'font_sha256': sha(fonts[name]), 'all_native_lookups_and_sizes_passed': True})
    context = c.arena + 1179648

    def getter(cpu, at, size, user):
        return_value(cpu, context)
    hook = c.cpu.hook_add(UC_HOOK_CODE, getter, begin=185088, end=185088)
    c.invoke(254224)
    config = list(struct.unpack('<4I', c.cpu.mem_read(context + 8, 16)))
    assert config == [1, 35, 65526, 262246], config
    c.cpu.hook_del(hook)
    measurements = []
    for sample in ('少女王子物語夢愛希望', '少女#n王子', '少女#n#n', ''):
        measurements.append(c.render(sample, index=1, size=35, spacing=-10, line_spacing=0))
    assert measurements[0]['glyphs'][1]['x'] - measurements[0]['glyphs'][0]['x'] == 30.625
    assert measurements[1]['glyphs'][2]['y'] - measurements[1]['glyphs'][0]['y'] == 35

    def formatter(cpu, at, size, user):
        a, b, fmt, d, e = [cpu.reg_read(reg) for reg in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X4)]
        pattern = c.cstring(fmt)
        if pattern == b'%s#n%s':
            value = c.cstring(d) + b'#n' + c.cstring(e)
        elif pattern == b'%s':
            value = c.cstring(d)
        else:
            raise AssertionError(('unexpected formatting in isolated append probe', pattern))
        assert len(value) < b
        cpu.mem_write(a, value + b'\x00')
        return_value(cpu, len(value))
    format_hook = c.cpu.hook_add(UC_HOOK_CODE, formatter, begin=704512, end=704512)

    def done(cpu, at, size, user):
        cpu.emu_stop()
    stop_hooks = [c.cpu.hook_add(UC_HOOK_CODE, done, begin=at, end=at) for at in (159616, 159624, 159636)]
    append_results = []
    record = c.arena + 1048576
    stack = c.arena + 16711680
    for parts in (['', '少女', '王子'], ['少女', '', '王子'], ['', '', '少女#n王子']):
        c.cpu.mem_write(record, bytes(768))
        for part in parts:
            c.cpu.mem_write(stack, part.encode('utf-8') + b'\x00')
            c.cpu.reg_write(UC_ARM64_REG_X23, record)
            c.cpu.reg_write(UC_ARM64_REG_SP, stack)
            c.cpu.emu_start(159572, c.stop, count=10000)
            assert c.cpu.reg_read(UC_ARM64_REG_PC) in (159616, 159624, 159636)
        text = c.cstring(record + 28).decode('utf-8')
        expect = ''
        for part in parts:
            expect = expect + '#n' + part if expect else part
        assert text == expect
        append_results.append({'parts': parts, 'actual_native_accumulation': text})
    for h in stop_hooks + [format_hook]:
        c.cpu.hook_del(h)
    traces = {hex(at): assembly(at, size) for at, size in [(254224, 88), (253848, 136), (316540, 92), (315396, 76), (159572, 48), (160136, 36)]}
    result = {'source_flat_sha256': sha((WORK / 'main.flat').read_bytes()), 'font_native_coverage': coverage, 'ordinary_manager_configuration': config, 'ordinary_font_index': 1, 'ordinary_size': 35, 'ordinary_tracking_signed': -10, 'ordinary_line_spacing': 0, 'native_origin_step': 30.625, 'native_row_pitch': 35, 'text_reference_origin_calculation': 'x=102-58=44; y=H-176-6+4+28=H-150', 'original_append_branch': append_results, 'measurements': measurements, 'assembly': traces, 'retail_hard_clip_width_proven': False, 'game_gpu_runtime_tested': False, 'runtime_tested': False, 'limits': ['No game/scene/GPU execution. The supplied logical reference canvas and mirrored right margin are a candidate layout policy.', 'Bare UF fixture does not implement the game MessageManager #Color registration path; markup positions are separately frozen and preserved.', 'font_Normal active UI binding is not established; its native mappings, pixels and approved sample are verified.']}
    dump('native_analysis/approved_fonts_native_proof.json', result)
    sample = '少女王子物語夢愛希望'
    places = measurements[0]['glyphs']
    scale = 4
    image = Image.new('RGB', (1400, 400), '#eef0f3')
    draw = ImageDraw.Draw(image)
    label = ImageFont.truetype(_ptp_config.value('input_bd8a5330de'), 22)
    draw.text((20, 12), '普通正文十字：原生字号35 / tracking -10 / 字符起点间距30.625', font=label, fill='#142035')
    draw.text((20, 47), '按原程序 CPU 坐标与最终 UF 字形绘制，4倍放大；非游戏截图，颜色调制未实测', font=label, fill='#39465b')
    for row, (caption, raw) in enumerate([('原版字库', (WORK / 'original_fonts/advfont.ffu').read_bytes()), ('批准的中文字库', fonts['advfont'])]):
        f = read_font(raw)
        strip = Image.new('RGBA', (1250, 142), '#737986')
        for char, g in zip(sample, places):
            glyph, _ = decode(f, char)
            glyph = glyph.resize((140, 140), Image.Resampling.LANCZOS)
            strip.alpha_composite(glyph, (round(g['left'] * scale), 0))
        y = 90 + row * 150
        draw.text((20, y + 45), caption, font=label, fill='#142035')
        image.paste(strip.convert('RGB'), (140, y))
    image.save(WORK / 'font_previews/批准字体_原生正文十字间距.png')
    progress(f'原程序隔离CPU回读通过：三套字库各{len(required)}个所需字形全部查找/尺寸一致；普通正文实际字号35、字距参数-10、全角步长30.625、行距35。已验证前置空文本不生成多余软行。')
    print(json.dumps({k: v for k, v in result.items() if k in ('font_native_coverage', 'ordinary_manager_configuration', 'native_origin_step', 'native_row_pitch', 'original_append_branch', 'limits')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
