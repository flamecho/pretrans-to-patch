"""Native scalar text metrics plus native-atlas final visual evidence."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import json
import struct
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_0d3d1852c1'))
sys.path.insert(0, str(WORK))
sys.path.insert(0, _ptp_config.value('input_8e5ff63d3d'))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *
from native_probe import progress
from preview_fonts import decode_tx

def main():
    elf = (WORK / 'build/native/EBOOT.readback.elf').read_bytes()
    uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    uc.mem_map(0, 67108864)
    uc.mem_write(0, elf[192:192 + 639464])
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    rows = json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8'))

    def word(p, n):
        uc.mem_write(p, struct.pack('<I', n))
    obj = 50331648
    word(812232, obj)
    for offset, value in ((5048, 582496), (5052, 130), (5056, 582764), (5064, 582627), (5032, 18), (5068, 634916), (5072, 634768)):
        word(obj + offset, value)
    regs = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2)

    def measure(raw, columns=255):
        uc.mem_write(50397184, raw + b'\x00')
        uc.mem_write(50462720, bytes(8))
        for reg, value in zip(regs, (0, 50397184, 4, columns, 14, 50462720, 50462722)):
            uc.reg_write(reg, value)
        uc.reg_write(UC_MIPS_REG_SP, 66977792)
        uc.reg_write(UC_MIPS_REG_RA, 67043328)
        uc.emu_start(392468, 67043328, count=500000)
        assert uc.reg_read(UC_MIPS_REG_PC) == 67043328
        return list(struct.unpack('<HH', bytes(uc.mem_read(50462720, 4))))

    def encode(text):
        return b''.join((bytes.fromhex(mapping[c]['bytes']) if c not in '\r\n' else c.encode() for c in text))
    ui_metrics = []
    for row in rows:
        if row['kind'] != 'nameplate':
            continue
        a, b = (measure(row['source'].encode('cp932')), measure(encode(row['target_layout'])))
        ui_metrics.append({'index': row['index'], 'source_px_at14': a, 'target_px_at14': b})
        if row['index'] <= 68 or row['index'] >= 192:
            assert b[0] <= 140, row
        if 69 <= row['index'] <= 81:
            assert b[1] <= a[1] and b[0] <= max(a[0], 300), row['index']
        if 125 <= row['index'] <= 181:
            assert b[1] <= a[1] and b[0] <= 392, row['index']
    body_cases, max_width, max_height = (0, 0, 0)
    for row in rows:
        if row['kind'] != 'message' or row['status'] in ('empty', 'developer_test'):
            continue
        text = row['target_layout'].replace(_ptp_config.value('original_text_4df793df6e'), _ptp_config.value('replacement_text_a4094a3d77'))
        w, h = measure(encode(text))
        assert w <= 392 and h <= 50, (row['index'], w, h)
        native_wrapped = measure(encode(text), columns=28)
        assert native_wrapped == [w, h], (row['index'], text, [w, h], native_wrapped)
        max_width, max_height = (max(w, max_width), max(h, max_height))
        body_cases += 1
    report = {'native_metrics_function': '0x5FD14', 'shared_metrics': ui_metrics, 'body_messages_native_measured': body_cases, 'native_28_column_auto_wrap_adds_no_rows': True, 'native_original_kinsoku_tables': ['0x9B024', '0x9AF90'], 'body_max_measured_px': [max_width, max_height], 'geometry_evidence': {'frame_setup': '0x5C0C calls 0x5A450: element 0x26 x=0, y=168; caller 0xB91C renders this element via 0x12064.', 'text_origin': '0x12434/0x12444 add x38,y39 => (38,207) at settled frame position.', 'native_width': '0x1244C..0x12464 passes 14px CJK size, 28-column limit and 4px row spacing to 0x12B9C.', 'vertical_budget': 'Three rows occupy y207..257 (14*3+4*2=50); fourth row would end y275 beyond 272px display. No invented continuation pages.', 'cjk_storage_vs_display': '18px stored cell, native inner quad and 14px text advance are distinct. Native text size and row spacing retained.'}, 'runtime_tested': False, 'limits': 'CPU scalar metrics and static screen geometry; no GPU clipping, menu interaction or PSP system-dialog runtime test. Font source coverage includes game text and native keyboard; arbitrary external characters are not promised.'}
    (REPORT / 'native-layout-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    original = decode_tx((WORK / 'common/02.bin').read_bytes())
    current = decode_tx((WORK / 'build/font/main.tx').read_bytes())
    old_chars = (WORK / 'common/01.bin').read_bytes().decode('cp932').replace('\n', '').rstrip('\x00')
    sample = '春花月天地心夢愛物語，。…―「」'
    canvas = Image.new('RGB', (1080, 450), '#202830')
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(_ptp_config.value('input_f7e6f636df'), 20)
    draw.text((25, 15), '最终原生字库回读：原版 → 思源黑体 Medium 500（已确认B）', font=label, fill='white')
    for row, atlas, slots, title in ((0, original, {c: old_chars.index(c) for c in sample}, '原版字库'), (1, current, {c: mapping[c]['slot'] for c in sample}, '最终字库：批准的十字蒙版逐字一致')):
        masks = []
        for c in sample:
            slot = slots[c]
            x, y = (slot % 28 * 18, slot // 28 * 18)
            masks.append(atlas[y:y + 18, x:x + 18])
        strip = Image.fromarray(np.concatenate(masks, axis=1) * 17)
        rendered = Image.new('RGB', strip.size, '#202830')
        rendered.paste('#fafafa', mask=strip)
        draw.text((25, 62 + row * 110), title, font=label, fill='white')
        canvas.paste(rendered.resize((strip.width * 3, strip.height * 3), Image.Resampling.NEAREST), (25, 92 + row * 110))
    draw.text((25, 287), '半角字库按原游戏变宽字格回读（实际间距），不使用预览阶段的固定格假设', font=label, fill='white')
    latin = decode_tx((WORK / 'build/font/ascii.tx').read_bytes())
    font_report = json.loads((REPORT / 'font-build.json').read_text(encoding='utf-8'))
    masks = []
    for c in 'ABCxyz0123,.;!?':
        r = font_report['latin_records'][c]
        masks.append(latin[r['y']:r['y'] + 18, r['x']:r['x'] + r['width']])
    strip = Image.fromarray(np.concatenate(masks, axis=1) * 17)
    rendered = Image.new('RGB', strip.size, '#202830')
    rendered.paste('#fafafa', mask=strip)
    canvas.paste(rendered.resize((strip.width * 3, 54), Image.Resampling.NEAREST), (25, 323))
    draw.text((25, 398), '以上为存储字形放大3倍；游戏内沿用原版字号、字距、调色板及阴影行为。', font=label, fill='white')
    target = REPORT / '字体预览/最终字库回读.png'
    canvas.save(target)
    print({'body_cases': body_cases, 'max_px': [max_width, max_height], 'preview': str(target)})
    progress(_ptp_config.value('text_data_8249628bee'))
if __name__ == '__main__':
    main()
