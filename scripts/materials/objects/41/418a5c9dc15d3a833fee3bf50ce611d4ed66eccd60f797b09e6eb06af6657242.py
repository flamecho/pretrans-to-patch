"""Candidate fonts for visual review, all selected text drawn from one family.

No patch ZIP is created. The pending preview must be confirmed before packaging.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
from prepare_original_fonts import generator_environment, FONT_PATH
from font_format import decode
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
import bws_ffu_font as uf

def is_cjk(char):
    return '㐀' <= char <= '鿿' or '豈' <= char <= '\ufaff'

def main():
    destination = TASK / 'uniform_font_candidate'
    assert not destination.exists()
    destination.mkdir()
    sample = '少女王子物語夢愛希望'
    required = sorted(set(json.loads((TASK / 'required_characters.json').read_text('utf-8'))) | set(sample))
    with TTFont(FONT_PATH) as source:
        cmap = source.getBestCmap()
    assert all((ord(char) in cmap for char in required))
    helpers = generator_environment()
    font_proofs = []
    decoded_candidates = {}
    for name, size, baseline, cjk_width, cjk_height in (('advfont.ffu', 72, 65, 80, 80), ('font_Normal.ffu', 64, 66, 72, 75), ('sysfont.ffu', 28, 27, 30, 33)):
        raw = (TASK / 'v1_0_0_fonts' / name).read_bytes()
        original = read_font(raw)
        mapping = dict(original['mapping'])
        glyphs = [(row['width'], row['height'], row['bytes']) for row in original['glyphs']]
        renderer = ImageFont.truetype(str(FONT_PATH), size)
        changes, kept_space = ([], [])
        source_record_hashes = {}
        for char in required:
            key = utf8key(char)
            index = mapping.get(key)
            if char.isspace() and index is not None:
                kept_space.append(char)
                continue
            if is_cjk(char) or index is None:
                width, height = (cjk_width, cjk_height)
                padding = 6 if name == 'advfont.ffu' else 0
            else:
                width, height = glyphs[index][:2]
                padding = 0
            if name == 'advfont.ffu':
                value = helpers['_outlined_dialogue_glyph'](renderer, char, height, baseline, width, original['prefix'])
                if padding:
                    value = helpers['_pad_uf_glyph_right'](value, padding, original['transparent_index'])
            elif name == 'font_Normal.ffu':
                value = helpers['_outlined_normal_glyph'](renderer, char, height, baseline, width, original['prefix'])
            else:
                value = uf.glyph(renderer, char, height, baseline, palette=original['prefix'], advance_width=width)
            if index is None:
                index = len(glyphs)
                mapping[key] = index
                glyphs.append(value)
                kind = 'added'
            else:
                kind = 'replaced' if glyphs[index] != value else 'already-identical'
                glyphs[index] = value
            changes.append({'char': char, 'action': kind, 'width': value[0], 'height': value[1]})
            source_record_hashes[char] = sha(struct.pack('<2I', *value[:2]) + value[2])
        packed = uf.write_uf(uf.UF(raw[:32], original['prefix'], original['footer'], glyphs, mapping))
        actual = read_font(packed)
        assert actual['prefix'] == original['prefix'] and actual['footer'] == original['footer']
        assert all((actual['mapping'][key] == index for key, index in original['mapping'].items()))
        assert len(actual['glyphs']) == len(glyphs)
        for index, value in enumerate(glyphs):
            row = actual['glyphs'][index]
            assert (row['width'], row['height'], row['bytes']) == value
        used_keys = {utf8key(char) for char in required}
        for key, index in original['mapping'].items():
            if key not in used_keys:
                before, after = (original['glyphs'][index], actual['glyphs'][index])
                assert (before['width'], before['height'], before['bytes']) == (after['width'], after['height'], after['bytes'])
        for char, digest in source_record_hashes.items():
            row = actual['glyphs'][actual['mapping'][utf8key(char)]]
            assert digest == sha(struct.pack('<2I', row['width'], row['height']) + row['bytes'])
        (destination / name).write_bytes(packed)
        decoded_candidates[name] = actual
        proof = {'file': name, 'candidate_sha256': sha(packed), 'original_v100_sha256': sha(raw), 'source_outline': str(FONT_PATH), 'source_outline_sha256': sha(FONT_PATH.read_bytes()), 'raster_size': size, 'baseline': baseline, 'cjk_advance': cjk_width + (6 if name == 'advfont.ffu' else 0), 'cjk_height': cjk_height, 'used_characters_checked': len(required), 'used_nonblank_characters_generated_from_one_outline': len(source_record_hashes), 'blank_space_records_retained': kept_space, 'actions': dict(Counter((row['action'] for row in changes))), 'all_used_nonblank_records_match_source_raster': True, 'source_raster_record_hashes': source_record_hashes, 'changes': changes, 'unused_records_mapping_palette_footer_preserved': True}
        font_proofs.append(proof)
        record(f'{name}统一字体候选已生成：{len(source_record_hashes)}个实际非空白用字均来自同一字体，已按实际FFU记录回读核对。等待十字预览确认后制作补丁。')
    preview = Image.new('RGB', (1380, 1120), '#edf0f4')
    draw = ImageDraw.Draw(preview)
    label = ImageFont.truetype(_ptp_config.value('input_e9bb53ca0a'), 22)
    heading = ImageFont.truetype(_ptp_config.value('input_e9bb53ca0a'), 28)
    draw.text((20, 12), '原补丁混合字形与统一字体候选 · 实际字库十字对照', font=heading, fill='#1a2535')
    draw.text((20, 53), '上行取自 v1.0.0，下行全部用同一中文字体重新生成。原生调色板渲染，非游戏截图。', font=label, fill='#364258')
    y = 98
    checks = []
    for name, factor in (('advfont.ffu', 1.25), ('font_Normal.ffu', 1.25), ('sysfont.ffu', 3)):
        old = read_font((TASK / 'v1_0_0_fonts' / name).read_bytes())
        actual = decoded_candidates[name]
        proof = next((value for value in font_proofs if value['file'] == name))
        draw.text((20, y), f"{name}  /  中文源字形字号 {proof['raster_size']}", font=heading, fill='#1a2535')
        y += 41
        for caption, font in (('v1.0.0', old), ('统一候选', actual)):
            draw.text((20, y + 37), caption, font=label, fill='#1a2535')
            for index, char in enumerate(sample):
                raster, row = decode(font, char)
                raster = raster.resize((round(raster.width * factor), round(raster.height * factor)), Image.Resampling.NEAREST)
                cell = Image.new('RGBA', (108, 110), '#727987')
                cell.alpha_composite(raster, ((108 - raster.width) // 2, (110 - raster.height) // 2))
                preview.paste(cell.convert('RGB'), (150 + index * 118, y))
                if caption == '统一候选':
                    digest = sha(struct.pack('<2I', row['width'], row['height']) + row['bytes'])
                    if char not in proof['source_raster_record_hashes']:
                        raise AssertionError(('preview character must be generated from the selected source', name, char))
                    assert digest == proof['source_raster_record_hashes'][char]
                    checks.append({'font': name, 'char': char, 'source_raster_record_sha256': digest})
            y += 118
        y += 22
    preview = preview.crop((0, 0, 1380, y))
    preview_path = TASK / '统一字体候选_三套实际字库十字对照.png'
    preview.save(preview_path)
    (REPORT_DIR / preview_path.name).write_bytes(preview_path.read_bytes())
    value = {'status': 'font-preview-awaiting-user-confirmation', 'sample': sample, 'preview': str(preview_path), 'fonts': font_proofs, 'preview_records_checked': checks, 'runtime_tested': False, 'patch_generated_from_this_candidate': False}
    save('uniform_font_candidate_manifest.json', value)
    dump('统一字体候选记录.json', value, REPORT_DIR)
    issue = {'status': 'superseded-font-consistency-review', 'affected_candidate': str(OUT), 'reason': 'Byte-preserving restoration retained the mixture of native and Chinese glyphs present in v1.0.0.', 'replacement_font_preview': str(preview_path), 'awaiting_user_preview_confirmation': True, 'runtime_tested': False}
    save('font_consistency_issue.json', issue)
    dump('混合字形缺陷与处理记录.json', issue, REPORT_DIR)
    print(json.dumps({'status': value['status'], 'preview': str(preview_path), 'fonts': [{'file': row['file'], 'actions': row['actions'], 'all_used_nonblank_records_match_source_raster': True} for row in font_proofs]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
