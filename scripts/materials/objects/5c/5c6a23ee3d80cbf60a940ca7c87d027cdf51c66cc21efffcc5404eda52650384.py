"""Font approval revision: thicken faces 1/3 and replace face 2 with 975 Yuan.

Reuse the exact native codec/raster/placement functions from preview v1.
Keep v1 artifacts intact, and verify unchanged face 4 byte-for-byte.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_cef921c101 as _ptp_config
import base64
import copy
import hashlib
import json
import shutil
import struct
from datetime import datetime
from pathlib import Path
import hyakki_font_preview as preview
from hyakki_intake import REPORT, WORK, progress, save_json, sha256
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
V1 = REPORT / '字体预览_v1'
V2 = REPORT / '字体预览_v2'
SHARED = Path(_ptp_config.value('input_f0e975d4b7'))
ORIGINAL_FACES = copy.deepcopy(preview.FACES)
FACES = copy.deepcopy(preview.FACES)
FACES['a'].update({'family': '思源宋体 Bold', 'file': 'SourceHanSerifSC-Bold.otf', 'source': Path(_ptp_config.value('input_64030c7b7f'))})
FACES['b'].update({'family': '霞鹜975圆体 400W', 'file': 'LXGW975YuanSC-400W.ttf', 'source': Path(_ptp_config.value('input_58cf2d1dfd'))})
FACES['c'].update({'family': '思源宋体 Medium', 'file': 'SourceHanSerifSC-Medium.otf', 'source': Path(_ptp_config.value('input_6a3acd125f'))})
ORIGINAL_RASTER = preview.raster_glyph
PUNCTUATION_CALIBRATION = []

def raster_with_native_punctuation(font_path: Path, character: str, size: int, baseline: int, advance: int) -> dict:
    glyph = ORIGINAL_RASTER(font_path, character, size, baseline, advance)
    if font_path.name == 'LXGW975YuanSC-400W.ttf' and character in {'…', '―', '—'}:
        native_path = preview.native_font_path(f'font{size}b.fnt')
        native_glyphs = preview.read_fnt(native_path.read_bytes())['glyphs']
        reference_cp = ord(character) if ord(character) in native_glyphs else 8213
        native = native_glyphs[reference_cp]
        old_top = glyph['top']
        glyph['top'] = round(native['top'] + (native['height'] - glyph['height']) / 2)
        PUNCTUATION_CALIBRATION.append({'font': font_path.name, 'codepoint': f'U+{ord(character):04X}', 'size': size, 'natural_top': old_top, 'calibrated_top': glyph['top'], 'native_reference_codepoint': f'U+{reference_cp:04X}', 'native_top': native['top'], 'native_height': native['height'], 'replacement_height': glyph['height'], 'advance_changed': False, 'source_native_font': str(native_path)})
    return glyph

def prepare_sources() -> list[dict]:
    SHARED.mkdir(parents=True, exist_ok=True)
    online = WORK / 'font_search_v2'
    data_rows = []
    for face, config in FACES.items():
        blob = config['source'].read_bytes()
        target = SHARED / config['file']
        if target.exists():
            assert target.read_bytes() == blob
        else:
            target.write_bytes(blob)
        row = {'face': face, 'family': config['family'], 'path': str(target), 'bytes': len(blob), 'sha256': sha256(blob), 'reused_shared_download': True, 'fresh_font_download': False, 'license': 'SIL OFL 1.1'}
        if face in 'ac':
            name = 'serif_bold' if face == 'a' else 'serif_medium'
            metadata = json.loads((online / f'{name}.json').read_text(encoding='utf-8'))
            git_blob = hashlib.sha1(b'blob ' + str(len(blob)).encode() + b'\x00' + blob).hexdigest()
            assert git_blob == metadata['sha'] and len(blob) == metadata['size']
            row.update({'online_verified': True, 'source_url': metadata['html_url'], 'official_git_blob': git_blob})
        elif face == 'b':
            release = json.loads((online / 'yuan_release.json').read_text(encoding='utf-8'))
            asset = next((a for a in release['assets'] if a['name'] == config['file']))
            assert asset['size'] == len(blob)
            assert asset['digest'] == 'sha256:' + sha256(blob)
            row.update({'online_verified': True, 'source_url': asset['browser_download_url'], 'release': release['tag_name'], 'published_digest': asset['digest']})
        else:
            old = Path(_ptp_config.value('input_af25927817')) / config['file']
            assert old.read_bytes() == blob
            row.update({'unchanged_from_v1': True, 'source_url': 'https://github.com/CyanoHao/Resource-Han-Rounded/releases/tag/v0.990'})
        font = TTFont(target)
        row['weight'] = font['OS/2'].usWeightClass
        row['version'] = font['name'].getDebugName(5)
        font.close()
        data_rows.append(row)
    license_metadata = json.loads((online / 'yuan_license.json').read_text(encoding='utf-8'))
    assert license_metadata['encoding'] == 'base64'
    (SHARED / 'LICENSE-LXGW975Yuan.txt').write_bytes(base64.b64decode(license_metadata['content']))
    shutil.copy2(WORK / 'font_search' / 'serif_license.txt', SHARED / 'LICENSE-SourceHanSerif.txt')
    shutil.copy2(WORK / 'font_search' / 'resource_round_license.txt', SHARED / 'LICENSE-ResourceHanRounded.md')
    shutil.copy2(online / 'query_summary.json', SHARED / 'official_queries.json')
    save_json(SHARED / '字体修订来源与授权.json', {'fonts': data_rows, 'user_request': '1 3加粗 2换个圆体', 'face4': 'Preserve v1 pixels, positions and FNT sample bytes'})
    return data_rows

def coverage_audit() -> dict:
    manifest = json.loads((REPORT / 'selected_members_by_id.json').read_text(encoding='utf-8'))
    source = Path(next((row['path'] for row in manifest if row['name'] == 'font11a.fnt'))).read_bytes()
    count = int.from_bytes(source[2:4], 'little')
    original = {int.from_bytes(source[36 + i * 10:38 + i * 10], 'little') for i in range(count)}
    current = {ord(c) for c in (REPORT / 'preview_conservative_repertoire.txt').read_text(encoding='utf-8') if not c.isspace() and c != '�'}
    union = original | current
    results = []
    for face, config in FACES.items():
        font = TTFont(SHARED / config['file'])
        cmap = font.getBestCmap()
        misses = sorted((cp for cp in union if cp not in cmap or cmap[cp] == '.notdef'))
        current_misses = sorted(set(misses) & current)
        assert not current_misses
        assert misses == ([8786] if face == 'b' else [])
        font.close()
        results.append({'face': face, 'family': config['family'], 'original_codepoints': len(original), 'current_codepoints': len(current), 'combined_codepoints': len(union), 'source_font_missing_in_current_corpus': current_misses, 'source_font_missing_in_original_repertoire': [f'U+{cp:04X}' for cp in misses]})
    parser = preview.read_fnt(source)
    symbol = parser['glyphs'][8786]
    retained = {'codepoint': 'U+2252', 'character': '≒', 'present_in_current_display_corpus': False, 'strategy': 'Retain the original glyph for face B at each original native font size during full build.', 'not_part_of_current_ten_character_samples': True, 'full_font_built': False, 'example_original_record': symbol['record'].hex(), 'example_original_payload_sha256': sha256(symbol['payload'])}
    result = {'fonts': results, 'explicit_original_symbol_retention': retained, 'final_ui_and_native_encoding_coverage_still_pending': True}
    save_json(V2 / 'coverage_original_and_current_corpus.json', result)
    return result

def revised_progress(message: str) -> None:
    message = message.replace(_ptp_config.value('original_text_21150b1d96'), _ptp_config.value('replacement_text_4d7efd4262'))
    progress('字体预览v2：' + message)

def before_after_image() -> Path:
    label = ImageFont.truetype(_ptp_config.value('input_69b1ea7f86'), 20)
    small = ImageFont.truetype(_ptp_config.value('input_69b1ea7f86'), 17)
    bold = ImageFont.truetype(_ptp_config.value('input_5b9f820128'), 26)
    image = Image.new('RGB', (1180, 1420), (241, 243, 246))
    draw = ImageDraw.Draw(image)
    draw.text((28, 24), '百鬼夜行 PSP｜1、3 加粗，2 更换圆体', font=bold, fill=(20, 29, 44))
    draw.text((28, 65), '同十字、同21px、同基线与步进｜小行1:1，大行×3最近邻', font=label, fill=(46, 59, 79))
    for index, face in enumerate('abc'):
        top = 120 + index * 420
        draw.rounded_rectangle((20, top, 1160, top + 395), radius=15, fill='white')
        number = index + 1
        draw.text((40, top + 18), f"{number}：{ORIGINAL_FACES[face]['family']} → {FACES[face]['family']}", font=label, fill=(17, 39, 61))
        name = f'font21{face}.fnt'
        for row_index, (version, directory) in enumerate((('修改前', V1), ('修改后', V2))):
            blob = (directory / 'native_samples' / name).read_bytes()
            row, evidence = preview.line_image(blob, preview.CHINESE_TEXT)
            y = top + 65 + row_index * 145
            draw.text((42, y + 5), version, font=label, fill=(41, 51, 68))
            image.paste(row, (150, y))
            image.paste(row.resize((row.width * 3, row.height * 3), Image.Resampling.NEAREST), (425, y))
    draw.text((28, 1390), '第4套资源圆体Bold保持；此图为实际FNT小样的CPU回读，未制作正式补丁。', font=small, fill=(70, 83, 101))
    target = V2 / '00_用户修订_修改前后十字对比.png'
    image.save(target)
    return target

def punctuation_image() -> Path:
    text = '「夜行。・―…！？」'
    assert len(text) == 10
    label = ImageFont.truetype(_ptp_config.value('input_69b1ea7f86'), 20)
    small = ImageFont.truetype(_ptp_config.value('input_69b1ea7f86'), 17)
    bold = ImageFont.truetype(_ptp_config.value('input_5b9f820128'), 26)
    image = Image.new('RGB', (1180, 1510), (241, 243, 246))
    draw = ImageDraw.Draw(image)
    draw.text((28, 24), '标点十字核对｜原版与本轮字体', font=bold, fill=(20, 29, 44))
    draw.text((28, 65), '21px｜小行1:1，大行×3最近邻｜新圆体省略号、横线对齐原字库位置', font=small, fill=(46, 59, 79))
    samples = []
    for index, face in enumerate('abcd'):
        config = FACES[face]
        source_bytes = preview.native_font_path(f'font21{face}.fnt').read_bytes()
        source = preview.read_fnt(source_bytes)
        cap = source['glyphs'][ord('H')]
        baseline = cap['top'] + cap['height']
        glyphs = [raster_with_native_punctuation(SHARED / config['file'], character, 21, baseline, source['glyphs'][ord(character)]['advance']) for character in text]
        candidate = preview.write_fnt(21, glyphs)
        target = V2 / 'native_punctuation_samples' / f'font21{face}.fnt'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(candidate)
        original_line, original_readback = preview.line_image(source_bytes, text)
        new_line, new_readback = preview.line_image(target.read_bytes(), text)
        assert original_readback['pen_width'] == new_readback['pen_width']
        top = 120 + index * 340
        draw.rounded_rectangle((20, top, 1160, top + 315), radius=15, fill='white')
        draw.text((40, top + 15), f"{index + 1}：{config['family']}", font=label, fill=(17, 39, 61))
        for line_index, (title, row) in enumerate((('原版', original_line), ('本轮', new_line))):
            y = top + 52 + line_index * 124
            draw.text((42, y + 5), title, font=label, fill=(41, 51, 68))
            image.paste(row, (150, y))
            image.paste(row.resize((row.width * 3, row.height * 3), Image.Resampling.NEAREST), (425, y))
        samples.append({'face': face, 'text': text, 'file': str(target), 'sha256': sha256(candidate), 'positions': new_readback['positions']})
    output = V2 / '04_标点十字核对.png'
    image.save(output)
    save_json(V2 / 'punctuation_sample_evidence.json', samples)
    return output

def main() -> None:
    V2.mkdir(parents=True, exist_ok=True)
    original_v1_hashes = {str(p.relative_to(V1)): sha256(p.read_bytes()) for p in V1.rglob('*') if p.is_file()}
    preview.SHARED = SHARED
    preview.PREVIEW = V2
    preview.FACES = FACES
    preview.archive_font_evidence = prepare_sources
    preview.progress = revised_progress
    preview.raster_glyph = raster_with_native_punctuation
    preview.main()
    coverage = coverage_audit()
    same_d = []
    sample_evidence = json.loads((V2 / 'native_sample_evidence.json').read_text(encoding='utf-8'))
    old_evidence = json.loads((V1 / 'native_sample_evidence.json').read_text(encoding='utf-8'))
    old_by_name = {row['source_font']: row for row in old_evidence['samples']}
    for row in sample_evidence['samples']:
        name = row['source_font']
        previous = (V1 / 'native_samples' / name).read_bytes()
        current = (V2 / 'native_samples' / name).read_bytes()
        assert row['baseline'] == old_by_name[name]['baseline']
        assert row['raster_px'] == old_by_name[name]['raster_px']
        assert [x['pen'] for x in row['candidate_positions']['positions']] == [x['pen'] for x in old_by_name[name]['candidate_positions']['positions']]
        if row['face'] == 'd':
            assert previous == current
            same_d.append({'font': name, 'sha256': sha256(current), 'byte_identical_v1': True})
    assert len(same_d) == 4
    now_v1_hashes = {str(p.relative_to(V1)): sha256(p.read_bytes()) for p in V1.rglob('*') if p.is_file()}
    assert original_v1_hashes == now_v1_hashes
    comparison = before_after_image()
    punctuation = punctuation_image()
    timestamp = datetime.now().astimezone().isoformat(timespec='seconds')
    result = {'updated': timestamp, 'user_request': '1 3加粗 2换个圆体', 'previous_preview_retained_exactly': True, 'fonts': {face: {'family': value['family'], 'source': str(SHARED / value['file'])} for face, value in FACES.items()}, 'changes': {'1': 'SemiBold 600 → Bold 700', '2': 'Resource Han Rounded Regular → LXGW 975 Yuan SC 400W', '3': 'Regular 400 → Medium 500', '4': 'unchanged'}, 'same_raster_sizes_baselines_and_pen_positions': True, 'unchanged_face4': same_d, 'native_punctuation_calibration': PUNCTUATION_CALIBRATION, 'coverage': coverage, 'comparison': str(comparison), 'punctuation_preview': str(punctuation), 'font_approval_received': False, 'patch_produced': False, 'runtime_tested': False}
    save_json(V2 / '修订与验证.json', result)
    if not (REPORT / '当前阶段_v1保留.json').exists():
        save_json(REPORT / '当前阶段_v1保留.json', json.loads((REPORT / '当前阶段.json').read_text(encoding='utf-8')))
    state = {'updated': timestamp, 'game': '百鬼夜行 ～怪談ロマンス～', 'platform': 'PSP', 'disc_id': 'ULJM06184', 'stage': 'awaiting_user_font_preview_v2_confirmation', 'font_approval_received': False, 'patch_produced': False, 'runtime_tested': False, 'revision': str(V2 / '修订与验证.json'), 'comparison': str(comparison), 'handoff': str(REPORT / '字体预览修订_v2_20261208.md')}
    save_json(REPORT / '当前阶段.json', state)
    progress(_ptp_config.value('text_data_86f5f7606d'))
    print(json.dumps({'comparison': str(comparison), 'face4_unchanged': same_d, 'coverage': coverage}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
