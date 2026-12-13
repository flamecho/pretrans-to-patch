"""Apply the explicitly reused, accepted ten-glyph sample to this title's map."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from dataclasses import asdict
from pathlib import Path
import copy
import hashlib
import json
import shutil
import struct
from PIL import Image, ImageDraw, ImageFont
from intake import ROOT, REPORT, progress, save
from native_font_sample import NativeFont

def main():
    prior_report = Path(_ptp_config.value('input_d587ad1c44'))
    accepted = json.loads((prior_report / '字体浅色描边预览_v3.json').read_text(encoding='utf-8'))
    assert accepted['revised_preview_approved']
    assert json.loads((prior_report / '用户验收记录_20261207.json').read_text(encoding='utf-8'))['status'] == 'USER_ACCEPTED'
    original_data = (ROOT / 'original_font_members/main.bffnt').read_bytes()
    prior_original = Path(_ptp_config.value('input_cab37c1853')).read_bytes()
    assert original_data == prior_original
    original = NativeFont(original_data)
    baseline = NativeFont((ROOT / 'baseline_font_members/main.bffnt').read_bytes())
    source = NativeFont(Path(accepted['native_sample_file']).read_bytes())
    assert (baseline.tglp.cell_width, baseline.tglp.cell_height, baseline.tglp.baseline) == (55, 62, 48)
    assert baseline.texture.array_count == 38
    assert (source.tglp.cell_width, source.tglp.cell_height, source.tglp.baseline) == (55, 62, 48)
    assert (source.texture.width, source.texture.height) == (baseline.texture.width, baseline.texture.height)
    assert max((source.box(c)[1] for c in accepted['sample_text'])) < source.texture.array_count
    data = bytearray(baseline.data)
    copied_blocks = set()
    for sample in accepted['samples']:
        char = sample['char']
        index, sheet, x, y = baseline.box(char)
        _, other_sheet, sx, sy = source.box(char)
        assert (sheet, x, y) == (other_sheet, sx, sy)
        for yy in range(62):
            for xx in range(55):
                destination = baseline.address(sheet, (x + xx) // 4, (1023 - y - yy) // 4)
                origin = source.address(other_sheet, (sx + xx) // 4, (1023 - sy - yy) // 4)
                data[destination:destination + 8] = source.data[origin:origin + 8]
                copied_blocks.add(destination)
        width = source.font.get_char_width(source.font.char_map[ord(char)])
        cwdh = baseline.font.finf.cwdh_offset - 8
        struct.pack_into('<bBB', data, cwdh + 16 + index * 3, width.left, width.glyph_width, width.char_width)
    output = ROOT / 'font_preview_v3_B_thicker_light_edge'
    assert not output.exists()
    output.mkdir()
    native = output / 'preview_only_B_thicker_light_edge_main.bffnt'
    with native.open('xb') as stream:
        stream.write(data)
    target = NativeFont(native.read_bytes())
    for sample in accepted['samples']:
        char = sample['char']
        assert hashlib.sha256(target.glyph(char).tobytes()).hexdigest() == sample['native_decoded_sha256']
        assert asdict(target.font.get_char_width(target.font.char_map[ord(char)])) == sample['native_widths']
    record = copy.deepcopy(accepted)
    record.update({'game': '恋してしまった星の王子 ～制裁院編～', 'native_sample_file': str(native), 'native_sample_sha256': hashlib.sha256(native.read_bytes()).hexdigest(), 'approval_message': '已验收 [NS-JP]恋してしまった星の王子 ～制裁院編～ 同样', 'approval_scope': "Reuse the user-accepted B/v3 family, raster, outline and exact ten glyphs; this title's original face is byte-identical", 'source_approval': str(prior_report / '字体浅色描边预览_v3.json'), 'this_title_mapping_count': len(target.font.char_map), 'this_title_geometry_verified': True, 'native_sample_pixels_and_widths_identical_to_accepted': True, 'copied_sample_blocks': len(copied_blocks), 'runtime_tested': False})
    save(REPORT / '字体浅色描边预览_v3.json', record)
    for filename in ('候选字体来源核验.json',):
        source_path = prior_report / filename
        assert not (REPORT / filename).exists()
        shutil.copy2(source_path, REPORT / filename)
    annotation_font = ImageFont.truetype(_ptp_config.value('input_41d87f7406'), 24)
    title_font = ImageFont.truetype(_ptp_config.value('input_41d87f7406'), 30)
    image = Image.new('RGB', (1400, 420), '#f2f1ed')
    draw = ImageDraw.Draw(image)
    draw.text((24, 16), '制裁院篇：原生字库十字对照', fill='#222222', font=title_font)
    draw.text((24, 64), '样本：星空月夜心恋世界約束｜两行均从游戏实际字库解码，放大2倍', fill='#333333', font=annotation_font)
    for y, font, label in ((140, original, '原版'), (280, target, 'B：沿用已验收方案')):
        draw.text((24, y + 30), label, fill='#222222', font=annotation_font)
        strip = Image.new('RGB', (1050, 130), '#211e2a')
        pen = 12
        for char in record['sample_text']:
            glyph = font.glyph(char)
            width = font.font.get_char_width(font.font.char_map[ord(char)])
            mask = glyph.resize((110, 124), Image.Resampling.NEAREST)
            strip.paste('#fffdf2', (pen + 2 * width.left, 2), mask)
            pen += 2 * width.char_width
        image.paste(strip, (320, y))
    preview_path = REPORT / '十字字库对比_v3_B描边加粗.png'
    assert not preview_path.exists()
    image.save(preview_path)
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text(encoding='utf-8'))
    state.update({'phase': 'same_accepted_font_verified_ready_for_full_bake', 'font_preview_approved': True, 'approved_font_preview_version': 3, 'font_selected': 'B', 'font_preview': str(preview_path), 'outline_radius_native_pixels': 1.25, 'font_approval_basis': record['approval_scope']})
    save(state_path, state)
    progress(_ptp_config.value('text_data_bfd02b77b7'))
    print(json.dumps({'status': 'PASS', 'preview': str(preview_path), 'mapping': len(target.font.char_map), 'samples_identical_to_user_accepted': True}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
