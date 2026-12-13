from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_52f02298e6'))
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
SOURCE = WORK / 'plain' / 'font_psb'
OLD_PREVIEW = WORK / 'preview' / 'user_selected_font_preview_20261203_r2'
SCRATCH = WORK / 'scratch_all_selected_fonts_preview_20261204_r1'
OUT = WORK / 'preview' / 'all_selected_fonts_20261204_r1'
SHARED = Path(_ptp_config.value('input_0a160bc661'))
CHARS = '彩雪晴明和泉道式神字'
sys.path.insert(0, str(AUDIT))
import build_user_selected_font_resource as resource_builder
import build_user_selected_font_preview as selected_preview
SLOT_PREVIEW_CANDIDATES = {0: ('candidate_01_v0', 'candidate_01_v1'), 1: ('candidate_03_v0', 'candidate_03_v1'), 3: ('candidate_09_v0', 'candidate_09_v1'), 4: ('candidate_13_v0', 'candidate_13_v1')}
SLOT_LABELS = _ptp_config.value('slot_labels_18d4f4869d')

def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def build_wenyuan_samples() -> list[dict]:
    if SCRATCH.exists():
        raise FileExistsError(f'Keep existing preview evidence and choose a new path: {SCRATCH}')
    resource_builder.SAMPLE_ROOT = SCRATCH
    reports = []
    for slot in (2, 5):
        for variant in (0, 1):
            resource = f'textfont{slot}_16_{variant}'
            sys.argv = [str(AUDIT / 'build_user_selected_font_resource.py'), resource, '--sample-native-raster']
            resource_builder.main()
            report_path = SCRATCH / resource / 'resource_build_report.json'
            report = read_json(report_path)
            if report.get('status') != 'PASS' or report.get('required_character_count') != len(CHARS) or report.get('runtime_tested') is not False:
                raise RuntimeError(f'PSP sample build/readback did not pass: {report_path}')
            compiled = SCRATCH / resource / 'built' / f'{resource}.psb'
            reports.append({'resource': resource, 'selected_font': report['selected_font'], 'build_report': str(report_path), 'compiled_psb': str(compiled), 'compiled_psb_sha256': sha256(compiled), 'baking_parameters': report['baking_parameters']})
    return reports

def collect_wenyuan_evidence() -> list[dict]:
    reports = []
    for slot in (2, 5):
        for variant in (0, 1):
            resource = f'textfont{slot}_16_{variant}'
            report_path = SCRATCH / resource / 'resource_build_report.json'
            report = read_json(report_path)
            if report.get('status') != 'PASS' or report.get('required_character_count') != len(CHARS):
                raise RuntimeError(f'PSP sample build/readback did not pass: {report_path}')
            compiled = SCRATCH / resource / 'built' / f'{resource}.psb'
            reports.append({'resource': resource, 'selected_font': report['selected_font'], 'build_report': str(report_path), 'compiled_psb': str(compiled), 'compiled_psb_sha256': sha256(compiled), 'baking_parameters': report['baking_parameters']})
    return reports

def selected_font_lines() -> tuple[dict[int, tuple[object, object]], list[dict]]:
    matrix = selected_preview.matrix
    matrix.SAMPLE_SIZE = 16
    matrix.CHARS = CHARS
    old_report = read_json(OLD_PREVIEW / 'font_similarity_report.json')
    profiles = {item['index']: item for item in old_report['profiles']}
    candidate_index = {0: 1, 1: 3, 3: 9, 4: 13}
    lines = {}
    evidence = []
    for slot in (0, 1, 3, 4):
        profile = profiles[candidate_index[slot]]
        if profile['source_index'] != slot:
            raise RuntimeError(f'Candidate source mismatch for font slot {slot}')
        pair = SLOT_PREVIEW_CANDIDATES[slot]
        actual_pair = tuple((item['name'] for item in profile['candidate_samples']))
        if actual_pair != pair:
            raise RuntimeError(f'Unexpected selected candidate pair for font slot {slot}: {actual_pair}')
        if not all((item.get('readback_atlas_verified') and item.get('readback_glyphs_checked') == len(CHARS) for item in profile['candidate_samples'])):
            raise RuntimeError(f'Candidate PSB readback verification is incomplete for font slot {slot}')
        lines[slot] = tuple((selected_preview.glyph_line(OLD_PREVIEW / 'readback', name) for name in pair))
        evidence.append({'slot': slot, 'candidate_names': list(pair), 'candidate_font': profile['candidate'], 'candidate_face_sha256': profile['candidate_file_sha256'], 'compiled_psb_sha256': [item['psb_sha256'] for item in profile['candidate_samples']], 'sample_size': 16, 'readback_glyphs_per_variant': len(CHARS)})
    for slot in (2, 5):
        pair = tuple((selected_preview.glyph_line(SCRATCH / f'textfont{slot}_16_{variant}' / 'readback', f'textfont{slot}_16_{variant}') for variant in (0, 1)))
        lines[slot] = pair
    return (lines, evidence)

def make_sheet(lines_by_slot: dict[int, tuple[object, object]], scale: int):
    from PIL import Image, ImageDraw, ImageFont
    font_path = str(SHARED / 'LXGWWenKai-Regular.ttf')
    title_font = ImageFont.truetype(font_path, 25 if scale == 1 else 30)
    label_font = ImageFont.truetype(font_path, 16 if scale == 1 else 19)
    sub_font = ImageFont.truetype(font_path, 14 if scale == 1 else 16)
    strip = lines_by_slot[0][0]
    strip_width = strip.width * scale
    strip_height = strip.height * scale
    left = 260 if scale == 1 else 300
    column_gap = 32 if scale == 1 else 48
    right_margin = 24
    width = left + strip_width * 2 + column_gap + right_margin
    row_gap = 8 if scale == 1 else 12
    row_height = strip_height + row_gap
    panel_gap = 17 if scale == 1 else 24
    panel_height = 36 + 2 * row_height + panel_gap
    top = 128
    height = top + 6 * (panel_height + panel_gap) + 18
    image = Image.new('RGB', (width, height), '#17212e')
    draw = ImageDraw.Draw(image)
    size_note = '原尺寸：16px 字格' if scale == 1 else f'PSP 字库实读回图，最近邻放大 {scale} 倍'
    draw.text((22, 14), f'雅恋 PSP 六套汉化字体十字实字预览\u3000{size_note}', font=title_font, fill='#f3f5f7')
    draw.text((22, 51), f'样字：{CHARS}', font=label_font, fill='#c7d4e5')
    draw.text((22, 78), '每行逐一对照原版与当前指定中文字体；变体0/1分别保留原字库调色板及效果。', font=sub_font, fill='#a8b6c8')
    draw.text((left, 103), '原版', font=sub_font, fill='#aebed3')
    draw.text((left + strip_width + column_gap, 103), '当前汉化字体', font=sub_font, fill='#e2c9a0')
    y = top
    for slot in range(6):
        original_pair = tuple((selected_preview.glyph_line(SOURCE, f'textfont{slot}_16_{variant}') for variant in (0, 1)))
        target_pair = lines_by_slot[slot]
        if any((item.size != strip.size for item in (*original_pair, *target_pair))):
            raise RuntimeError(f'Glyph strip dimensions differ for font slot {slot}')
        draw.rounded_rectangle((12, y, width - 12, y + panel_height), radius=9, fill='#202c3b')
        source_label, selected_label = SLOT_LABELS[slot]
        draw.text((24, y + 8), f'{slot}号\u3000原字体：{source_label}\u3000→\u3000{selected_label}', font=label_font, fill='#f0f2f4')
        row_y = y + 34
        for variant in (0, 1):
            draw.text((24, row_y + max(0, (strip_height - 18) // 2)), f'变体{variant}', font=sub_font, fill='#e2c9a0')
            for x, glyphs in ((left, original_pair[variant]), (left + strip_width + column_gap, target_pair[variant])):
                shown = glyphs.resize((glyphs.width * scale, glyphs.height * scale), Image.Resampling.NEAREST)
                image.paste(shown, (x, row_y), shown)
            row_y += row_height
        y += panel_height + panel_gap
    return image

def main() -> None:
    from PIL import Image
    compose_only = '--compose-only' in sys.argv
    wenyuan_evidence = collect_wenyuan_evidence() if compose_only else build_wenyuan_samples()
    lines, existing_evidence = selected_font_lines()
    OUT.mkdir(parents=True, exist_ok=True)
    outputs = []
    for scale, filename in ((1, '六套汉化字体_十字PSP实读回_原尺寸.png'), (4, '六套汉化字体_十字PSP实读回_4倍放大.png')):
        output = OUT / filename
        make_sheet(lines, scale).save(output)
        outputs.append({'path': str(output), 'sha256': sha256(output)})
    manifest = {'status': 'PASS', 'sample_characters': CHARS, 'sample_character_count': len(CHARS), 'sample_size': 16, 'font_mapping': [{'slot': slot, 'original_font': SLOT_LABELS[slot][0], 'selected_font': SLOT_LABELS[slot][1], 'variants': [0, 1], 'comparison': 'original native PSP atlas vs selected-font PSP compile/readback'} for slot in range(6)], 'previously_verified_samples': existing_evidence, 'new_wenyuan_samples': wenyuan_evidence, 'preview_images': outputs, 'source_iso_modified': False, 'translation_database_modified': False, 'runtime_tested': False}
    manifest_path = OUT / 'preview_manifest.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
