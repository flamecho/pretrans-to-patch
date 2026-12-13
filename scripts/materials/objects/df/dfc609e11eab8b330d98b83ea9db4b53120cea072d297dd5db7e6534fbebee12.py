"""Independent glyph readback, native lookup and final-resource previews."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
from native_core import NativeCore
from PIL import Image, ImageDraw, ImageFont
import numpy as np
SAMPLE = '少女王子物語夢愛希望'

def composite(font, placement, factor):
    image = Image.new('RGBA', (math.ceil(placement['bounds'][2] * factor), 35 * factor), '#727987')
    for node in placement['glyphs']:
        bitmap, _ = decode(font, node['char'])
        bitmap = bitmap.resize((round((node['right'] - node['left']) * factor), 35 * factor), Image.Resampling.LANCZOS)
        image.alpha_composite(bitmap, (round(node['left'] * factor), round((node['y'] - 17.5) * factor)))
    return image.convert('RGB')

def mass(bitmap):
    rgba = np.asarray(bitmap, dtype=np.float32) / 255
    white = rgba[:, :, 0] * rgba[:, :, 3]
    return dict(white=float(white.sum()), dark=float((rgba[:, :, 3] - white).sum()))

def main():
    notes = json.loads((TASK / 'font_bake_manifest.json').read_text('utf-8'))
    required = json.loads((TASK / 'required_characters.json').read_text('utf-8'))
    raw_fonts = {Path(row['file']).stem: (TASK / 'fonts_final' / row['file']).read_bytes() for row in notes['fonts']}
    core = NativeCore(raw_fonts)
    address = core.arena + 1310720
    fonts, evidence = ({}, [])
    for slot, name in enumerate(('sysfont.ffu', 'advfont.ffu', 'font_Normal.ffu')):
        note = next((row for row in notes['fonts'] if row['file'] == name))
        raw = raw_fonts[Path(name).stem]
        assert sha(raw) == note['output_sha256']
        actual = read_font(raw)
        base = read_font((FONT_WORK / 'uniform_font_candidate' / name).read_bytes())
        generated = {row['char']: row for row in note['source_records']}
        assert actual['mapping'] == base['mapping']
        assert actual['prefix'] == base['prefix'] and actual['footer'] == base['footer']
        results, cells = ([], [])
        changed_indices = {actual['mapping'][utf8key(char)] for char in generated}
        for index, (a, b) in enumerate(zip(base['glyphs'], actual['glyphs'], strict=True)):
            if index not in changed_indices:
                assert fingerprint(a) == fingerprint(b)
        for char in required:
            bitmap, glyph = decode(actual, char)
            if char.isspace():
                assert fingerprint(glyph) == fingerprint(base['glyphs'][base['mapping'][utf8key(char)]])
            else:
                expected = generated[char]
                assert fingerprint(glyph) == expected['record_sha256']
                assert list(bitmap.getchannel('A').getbbox()) == expected['ink_bounds']
                assert expected['full_quantized_contour_inside_cell']
                cells.append([char, glyph['width'], glyph['height'], expected['record_sha256']])
            core.cpu.mem_write(address, bytes(8))
            result = core.invoke(1227408, [core.font_states[slot], utf8key(char), address, address + 4])
            dimensions = list(struct.unpack('<2I', core.cpu.mem_read(address, 8)))
            assert result == 1 and dimensions == [glyph['width'], glyph['height']], (name, char, result, dimensions)
            results.append([char, *dimensions])
        fonts[name] = actual
        evidence.append(dict(file=name, sha256=sha(raw), native_characters_checked=len(results), nonblank_source_records_checked=len(cells), source_outline_sha256=FONT_SHA, unused_records_mapping_palette_footer_preserved=True, native_results_sha256=sha(json.dumps(results, ensure_ascii=False).encode()), sample_records={char: fingerprint(actual['glyphs'][actual['mapping'][utf8key(char)]]) for char in SAMPLE}, fit_exceptions=note['fit_exceptions']))
        record(f'{name}全量独立读回及原生查找通过：{len(results)}字，非空白字形{len(cells)}个；同一源字体、无空字、未用记录保留。')
    previous = {name: read_font((FONT_WORK / 'rerasterized_preview_r5' / name).read_bytes()) for name in fonts}
    canvas = Image.new('RGB', (1380, 1120), '#edf0f4')
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(_ptp_config.value('input_bd5f212372'), 28)
    label = ImageFont.truetype(_ptp_config.value('input_bd5f212372'), 22)
    draw.text((20, 12), '全量重新栅格化 · 最终字库十字对照 · 霞鹜文楷', font=title, fill='#1a2535')
    draw.text((20, 54), '字号、白色笔画与黑色描边粗细保持；共同基线上移以保留完整上下轮廓。', font=label, fill='#364258')
    draw.text((20, 86), '正文：上移 1.5 字库像素\u3000normal：上移 4.5 像素\u3000sys：不变。实际 FFU 读回，非游戏截图。', font=label, fill='#364258')
    y = 132
    optics = []
    for name, factor in (('advfont.ffu', 1.25), ('font_Normal.ffu', 1.25), ('sysfont.ffu', 3)):
        draw.text((20, y), name, font=title, fill='#1a2535')
        y += 42
        for caption, source in (('已确认样本', previous[name]), ('最终全字库', fonts[name])):
            draw.text((12, y + 38), caption, font=label, fill='#1a2535')
            for column, char in enumerate(SAMPLE):
                bitmap, _ = decode(source, char)
                bitmap = bitmap.resize((round(bitmap.width * factor), round(bitmap.height * factor)), Image.Resampling.NEAREST)
                cell = Image.new('RGBA', (108, 110), '#727987')
                cell.alpha_composite(bitmap, ((108 - bitmap.width) // 2, (110 - bitmap.height) // 2))
                canvas.paste(cell.convert('RGB'), (150 + column * 118, y))
            y += 118
        for char in SAMPLE:
            a, _ = decode(previous[name], char)
            b, _ = decode(fonts[name], char)
            ma, mb = (mass(a), mass(b))
            optics.append(dict(font=name, char=char, before=ma, after=mb))
        y += 20
    preview = REPORT_DIR / '最终全量字库_十字对照.png'
    assert not preview.exists()
    canvas.crop((0, 0, canvas.width, y)).save(preview)
    body = core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    old_core = NativeCore({Path(name).stem: (FONT_WORK / 'rerasterized_preview_r5' / name).read_bytes() for name in fonts})
    assert body == old_core.render(SAMPLE, index=1, size=35, spacing=-10, line_spacing=0)
    detail = Image.new('RGB', (1380, 1160), '#edf0f4')
    draw = ImageDraw.Draw(detail)
    draw.text((20, 12), '最终正文连续十字 · 原尺寸与 4 倍放大 · 原生排字坐标', font=title, fill='#1a2535')
    draw.text((20, 54), '字号 35、字距 -10；十字横向位置与已确认样本完全一致。CPU 合成，非游戏截图。', font=label, fill='#364258')
    y = 98
    for caption, font in (('已确认的重新栅格化样本', previous['advfont.ffu']), ('全量字库实际读回', fonts['advfont.ffu'])):
        draw.text((20, y), caption, font=label, fill='#1a2535')
        y += 38
        detail.paste(composite(font, body, 1), (20, y))
        y += 47
        detail.paste(composite(font, body, 4), (20, y))
        y += 160
    draw.text((20, y), '标点与边界字：按原生像素排列，额外间距仅用于检查轮廓', font=label, fill='#1a2535')
    y += 42
    text = '，。！？…—0g低角／'
    for name in fonts:
        draw.text((20, y + 15), name.split('.')[0], font=label, fill='#1a2535')
        pen = 210
        for char in text:
            bitmap, _ = decode(fonts[name], char)
            bg = Image.new('RGBA', bitmap.size, '#727987')
            bg.alpha_composite(bitmap)
            detail.paste(bg.convert('RGB'), (pen, y))
            pen += bitmap.width + 8
        y += 100
    detail_path = REPORT_DIR / '最终全量字库_连续正文及边界字.png'
    assert not detail_path.exists()
    detail.crop((0, 0, detail.width, y)).save(detail_path)
    result = dict(status='PASS', required_characters=len(required), fonts=evidence, previews=[dict(path=str(path), sha256=sha(path.read_bytes())) for path in (preview, detail_path)], optical_mass_comparison=optics, body_native_placement=body, body_horizontal_placement_matches_approved=True, shared_baselines=True, geometry_changes_disclosed=True, runtime_tested=False)
    save('native_font_verification.json', result)
    dump('全量字库原生读取与预览记录.json', result, REPORT_DIR)
    print(json.dumps({k: result[k] for k in ('status', 'required_characters', 'previews')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
