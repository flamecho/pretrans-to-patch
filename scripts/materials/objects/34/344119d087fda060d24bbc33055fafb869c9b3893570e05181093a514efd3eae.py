"""Show spacing 6 versus 0 using a guarded in-memory native-code variant."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
import math
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from PIL import Image, ImageDraw, ImageFont
from preview_body_spacing import WORK, SAMPLE, LABEL_FONT, sha, decode
from bws_ffu_font import read_uf
from ghp_native_renderer import Renderer
OUT = WORK / 'body_spacing_preview_20261205'

def strip_at_native_positions(face, result):
    factor, pad = (8, 12)
    right = max((p['right'] for p in result['placements']))
    width = math.ceil(right) + 2 * pad
    view = Image.new('RGBA', (width * factor, 72 * factor), '#30434f')
    for p in result['placements']:
        glyph = decode(face, p['char'])
        quad_width = p['right'] - p['left']
        quad_height = glyph.height * quad_width / glyph.width
        glyph = glyph.resize((round(quad_width * factor), round(quad_height * factor)), Image.Resampling.BILINEAR)
        view.alpha_composite(glyph, (round((p['left'] + pad) * factor), round((p['y'] - quad_height / 2 + pad) * factor)))
    return view.resize((width, 72), Image.Resampling.LANCZOS).convert('RGB')

def main():
    release = json.loads((WORK / 'release_record.json').read_text(encoding='utf-8'))
    before = (WORK / 'main.revision.flat').read_bytes()
    assert sha(before) == release['summary']['patched_flat_sha256']
    after = bytearray(before)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    edits = []
    for offset, operation, operand, shift in ((1508292, 'mov', 'w10, #6', 5), (1539860, 'cmp', 'w9, #6', 10), (1581848, 'cmp', 'w10, #6', 10), (1588612, 'mov', 'w10, #6', 5)):
        word = struct.unpack_from('<I', before, offset)[0]
        ins, = md.disasm(before[offset:offset + 4], offset)
        assert (ins.mnemonic, ins.op_str) == (operation, operand)
        assert word >> shift & (65535 if shift == 5 else 4095) == 6
        revised = word & ~((65535 if shift == 5 else 4095) << shift)
        struct.pack_into('<I', after, offset, revised)
        revised_ins, = md.disasm(after[offset:offset + 4], offset)
        assert revised_ins.mnemonic == operation and revised_ins.op_str.endswith('#0')
        edits.append({'offset': hex(offset), 'before': ins.mnemonic + ' ' + ins.op_str, 'after': revised_ins.mnemonic + ' ' + revised_ins.op_str})
    fonts = {name: (WORK / 'fonts' / (name + '.ffu')).read_bytes() for name in ('advfont', 'sysfont')}
    for name, data in fonts.items():
        assert sha(data) == release['summary']['font_faces'][name]['sha256']
    previous, current = (Renderer(before, fonts), Renderer(bytes(after), fonts))
    rows = []
    for marker, site in (('~GH~', 362636), ('~GF~', 362636), ('#Color[3]~GH~', 302916), ('#Color[3]~GF~', 302916)):
        a = previous.render(marker + SAMPLE, call_site=site)
        b = current.render(marker + SAMPLE, call_site=site)
        assert ''.join((p['char'] for p in a['placements'])) == SAMPLE
        assert ''.join((p['char'] for p in b['placements'])) == SAMPLE
        for old, new in zip(a['placements'], b['placements']):
            assert old['y'] == new['y']
            assert abs(old['right'] - old['left'] - (new['right'] - new['left'])) < 0.0001
        step = b['placements'][1]['left'] - b['placements'][0]['left']
        assert abs(step - 82 * 48 / 99) < 0.001
        rows.append({'consumer': marker, 'call_site': hex(site), 'before': a, 'after': b})
    face = read_uf(fonts['advfont'])
    canvas = Image.new('RGB', (1440, 690), '#202b35')
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(LABEL_FONT, 32)
    label = ImageFont.truetype(LABEL_FONT, 25)
    note = ImageFont.truetype(LABEL_FONT, 22)
    draw.text((30, 18), '正文缩小字间距 · 同样十个字对比', font=title, fill='white')
    draw.text((30, 65), '字号、字重、描边相同；均为 3 倍放大。成品字库 + 原生 CPU 排字预览', font=note, fill='#bdcfdf')
    for y, which, text, name in ((106, 'before', '现有字距 6 · 相邻字格起点 42.67 逻辑像素', '现有字距6'), (376, 'after', '缩小到 0 · 相邻字格起点 39.76 逻辑像素', '缩小字距0')):
        draw.text((30, y), text, font=label, fill='#f3cc90')
        strip = strip_at_native_positions(face, rows[0][which])
        strip.save(OUT / (name + '_原比例.png'))
        canvas.paste(strip.resize((strip.width * 3, strip.height * 3), Image.Resampling.NEAREST), (30, y + 40))
    draw.text((30, 650), '缩小后字形本身的留白仍保留；这次仅生成预览，现有补丁文件未改动。', font=note, fill='#c8d8e5')
    output = OUT / '正文十字_字距6与0对比.png'
    canvas.save(output)
    report = {'sample': SAMPLE, 'font_unchanged': True, 'candidate_spacing': 0, 'baseline_spacing': 6, 'preview_code_edits': edits, 'native_cases': rows, 'preview_image': str(output), 'patch_zip_modified': False, 'runtime_tested': False}
    (OUT / '字距0候选_原生度量.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'preview': str(output), 'step_before': 88 * 48 / 99, 'step_after': 82 * 48 / 99, 'native_cases': len(rows), 'patch_zip_modified': False}, ensure_ascii=False))
if __name__ == '__main__':
    main()
