from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_20492e9918'))
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
SOURCE = WORK / 'plain' / 'font_psb'
SCRATCH_ROOTS = {'A': WORK / 'scratch_wenyuan_white_outline_a_20261204', 'B': WORK / 'scratch_wenyuan_white_outline_b_20261204'}
OUT = WORK / 'preview' / 'wenyuan_white_outline_20261204'
SHARED = Path(_ptp_config.value('input_edbe16c520'))
CHARS = '彩雪晴明和泉道式神字'
LEVEL_ARGS = {'A': '--sample-white-outline-a', 'B': '--sample-white-outline-b'}
sys.path.insert(0, str(AUDIT))
import build_user_selected_font_resource as resource_builder
import build_user_selected_font_preview as selected_preview

def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def build_samples() -> list[dict]:
    reports = []
    for level, root in SCRATCH_ROOTS.items():
        if root.exists():
            raise FileExistsError(f'Keep existing probe evidence and choose a new path: {root}')
        resource_builder.SAMPLE_ROOT = root
        for slot in (2, 5):
            for variant in (0, 1):
                resource = f'textfont{slot}_16_{variant}'
                sys.argv = [str(AUDIT / 'build_user_selected_font_resource.py'), resource, LEVEL_ARGS[level]]
                resource_builder.main()
                report_path = root / resource / 'resource_build_report.json'
                report = read_json(report_path)
                if report.get('status') != 'PASS' or report.get('required_character_count') != len(CHARS) or report.get('runtime_tested') is not False:
                    raise RuntimeError(f'PSP sample build/readback did not pass: {report_path}')
                compiled = root / resource / 'built' / f'{resource}.psb'
                reports.append({'level': level, 'slot': slot, 'variant': variant, 'resource': resource, 'build_report': str(report_path), 'compiled_psb': str(compiled), 'compiled_psb_sha256': sha256(compiled), 'baking_parameters': report['baking_parameters'], 'readback_mapping_count': report['readback_mapping_count'], 'readback_nonempty_glyph_count': report['required_glyphs_readback_nonempty'], 'existing_texture_pages_pixel_changed': report['existing_texture_pages_pixel_changed']})
    return reports

def collect_sample_reports() -> list[dict]:
    reports = []
    for level, root in SCRATCH_ROOTS.items():
        for slot in (2, 5):
            for variant in (0, 1):
                resource = f'textfont{slot}_16_{variant}'
                report_path = root / resource / 'resource_build_report.json'
                report = read_json(report_path)
                if report.get('status') != 'PASS' or report.get('required_character_count') != len(CHARS):
                    raise RuntimeError(f'PSP sample build/readback did not pass: {report_path}')
                compiled = root / resource / 'built' / f'{resource}.psb'
                reports.append({'level': level, 'slot': slot, 'variant': variant, 'resource': resource, 'build_report': str(report_path), 'compiled_psb': str(compiled), 'compiled_psb_sha256': sha256(compiled), 'baking_parameters': report['baking_parameters'], 'readback_mapping_count': report['readback_mapping_count'], 'readback_nonempty_glyph_count': report['required_glyphs_readback_nonempty'], 'existing_texture_pages_pixel_changed': report['existing_texture_pages_pixel_changed']})
    return reports

def glyph_line(folder: Path, name: str):
    return selected_preview.glyph_line(folder, name)

def make_slot_sheet(slot: int, scale: int):
    from PIL import Image, ImageDraw, ImageFont
    matrix = selected_preview.matrix
    matrix.SAMPLE_SIZE = 16
    matrix.CHARS = CHARS
    original_pair = tuple((glyph_line(SOURCE, f'textfont{slot}_16_{variant}') for variant in (0, 1)))
    variants = {}
    for level, root in SCRATCH_ROOTS.items():
        variants[level] = tuple((glyph_line(root / f'textfont{slot}_16_{variant}' / 'readback', f'textfont{slot}_16_{variant}') for variant in (0, 1)))
    reference = original_pair[0]
    if any((row.size != reference.size for pair in (original_pair, *variants.values()) for row in pair)):
        raise RuntimeError(f'Glyph strip dimensions differ for slot {slot}')
    strip_width = reference.width * scale
    strip_height = reference.height * scale
    margin_left = 205 if scale == 1 else 230
    top = 105 if scale == 1 else 125
    row_gap = 8 if scale == 1 else 12
    row_height = strip_height + row_gap
    panel_gap = 22 if scale == 1 else 30
    rows_per_panel = 3
    panel_height = 37 + rows_per_panel * row_height + 6
    width = margin_left + strip_width + 30
    height = top + 2 * (panel_height + panel_gap) + 15
    font_path = str(SHARED / 'LXGWWenKai-Regular.ttf')
    title_font = ImageFont.truetype(font_path, 23 if scale == 1 else 27)
    label_font = ImageFont.truetype(font_path, 16 if scale == 1 else 19)
    sub_font = ImageFont.truetype(font_path, 14 if scale == 1 else 17)
    image = Image.new('RGB', (width, height), '#17212e')
    draw = ImageDraw.Draw(image)
    font_name = '文渊圆体 Regular（400字重）'
    zoom_note = '原尺寸（16px字格）' if scale == 1 else f'PSP 实读回 ×{scale}'
    draw.text((18, 12), f'{slot}号字库\u3000{font_name}\u3000白度与描边\u3000{zoom_note}', font=title_font, fill='#f3f5f7')
    draw.text((18, 47), f'样字：{CHARS}', font=label_font, fill='#c7d4e5')
    draw.text((18, 75), '方案 A / B 均为单独编译并读回的 PSP 字库。', font=sub_font, fill='#a8b6c8')
    labels = {'original': '原版', 'A': '方案 A：增白 + 细描边', 'B': '方案 B：更亮 + 加强描边'}
    panel_y = top
    for variant in (0, 1):
        draw.rounded_rectangle((10, panel_y, width - 10, panel_y + panel_height), radius=9, fill='#202c3b')
        draw.text((20, panel_y + 7), f'字库变体 {variant}', font=label_font, fill='#f0f2f4')
        row_y = panel_y + 34
        for option, strip in (('original', original_pair[variant]), ('A', variants['A'][variant]), ('B', variants['B'][variant])):
            draw.text((20, row_y + max(0, (strip_height - 18) // 2)), labels[option], font=sub_font, fill='#e2c9a0' if option != 'original' else '#aebed3')
            shown = strip.resize((strip.width * scale, strip.height * scale), Image.Resampling.NEAREST)
            image.paste(shown, (margin_left, row_y), shown)
            row_y += row_height
        panel_y += panel_height + panel_gap
    return image

def main() -> None:
    compose_only = '--compose-only' in sys.argv
    build_reports = collect_sample_reports() if compose_only else build_samples()
    OUT.mkdir(parents=True, exist_ok=True)
    outputs = []
    from PIL import Image
    for slot in (2, 5):
        for scale, suffix in ((1, '原尺寸'), (4, '4倍放大')):
            output = OUT / f'{slot}号_文渊圆体_白度描边对照_{suffix}.png'
            make_slot_sheet(slot, scale).save(output)
            outputs.append({'path': str(output), 'sha256': sha256(output)})
    manifest = {'status': 'PASS', 'sample_characters': CHARS, 'sample_character_count': len(CHARS), 'sample_size': 16, 'slots': [2, 5], 'options': {'A': 'Moderate white-face coverage lift and a thin down-right dark outline.', 'B': 'Stronger white-face coverage lift and stronger down-right dark outline.', 'source': 'Original Japanese PSP texture and native palette.'}, 'build_reports': build_reports, 'preview_images': outputs, 'source_iso_modified': False, 'translation_database_modified': False, 'runtime_tested': False}
    (OUT / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
