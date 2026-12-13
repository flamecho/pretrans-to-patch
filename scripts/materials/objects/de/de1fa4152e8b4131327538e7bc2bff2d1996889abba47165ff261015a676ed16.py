from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_278842508b'))
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
SOURCE = WORK / 'plain' / 'font_psb'
SAMPLE_ROOT = WORK / 'scratch_wenyuan_no_outline_20261204_r4'
OUT = WORK / 'preview' / 'wenyuan_no_outline_20261204_r4'
SHARED = Path(_ptp_config.value('input_61f2b53a11'))
CHARS = '彩雪晴明和泉道式神字'
SLOTS = (2, 5)
VARIANTS = (0, 1)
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
    if SAMPLE_ROOT.exists():
        raise FileExistsError(f'Preserve existing evidence and select a new sample directory: {SAMPLE_ROOT}')
    reports = []
    resource_builder.SAMPLE_ROOT = SAMPLE_ROOT
    for slot in SLOTS:
        for variant in VARIANTS:
            resource = f'textfont{slot}_16_{variant}'
            sys.argv = [str(AUDIT / 'build_user_selected_font_resource.py'), resource, '--sample']
            resource_builder.main()
            report_path = SAMPLE_ROOT / resource / 'resource_build_report.json'
            report = read_json(report_path)
            parameters = report['baking_parameters']
            if report.get('status') != 'PASS' or report.get('required_character_count') != len(CHARS) or report.get('runtime_tested') is not False or (parameters.get('fill_gamma') != 1.0) or (parameters.get('outline_variant_0') != 0.0) or (parameters.get('outline_variant_1') != 0.0) or (parameters.get('variant_shift_alpha') != 0.0) or (parameters.get('downsample_filter') != 'BOX'):
                raise RuntimeError(f'Outline-free PSP build/readback failed: {report_path}')
            compiled = SAMPLE_ROOT / resource / 'built' / f'{resource}.psb'
            reports.append({'slot': slot, 'variant': variant, 'resource': resource, 'build_report': str(report_path), 'compiled_psb': str(compiled), 'compiled_psb_sha256': sha256(compiled), 'baking_parameters': parameters, 'readback_mapping_count': report['readback_mapping_count'], 'readback_nonempty_glyph_count': report['required_glyphs_readback_nonempty'], 'existing_texture_pages_pixel_changed': report['existing_texture_pages_pixel_changed']})
    return reports

def collect_sample_reports() -> list[dict]:
    reports = []
    for slot in SLOTS:
        for variant in VARIANTS:
            resource = f'textfont{slot}_16_{variant}'
            report_path = SAMPLE_ROOT / resource / 'resource_build_report.json'
            report = read_json(report_path)
            parameters = report['baking_parameters']
            if report.get('status') != 'PASS' or report.get('required_character_count') != len(CHARS) or report.get('runtime_tested') is not False or (parameters.get('fill_gamma') != 1.0) or (parameters.get('outline_variant_0') != 0.0) or (parameters.get('outline_variant_1') != 0.0) or (parameters.get('variant_shift_alpha') != 0.0) or (parameters.get('downsample_filter') != 'BOX'):
                raise RuntimeError(f'Outline-free PSP build/readback failed: {report_path}')
            compiled = SAMPLE_ROOT / resource / 'built' / f'{resource}.psb'
            reports.append({'slot': slot, 'variant': variant, 'resource': resource, 'build_report': str(report_path), 'compiled_psb': str(compiled), 'compiled_psb_sha256': sha256(compiled), 'baking_parameters': parameters, 'readback_mapping_count': report['readback_mapping_count'], 'readback_nonempty_glyph_count': report['required_glyphs_readback_nonempty'], 'existing_texture_pages_pixel_changed': report['existing_texture_pages_pixel_changed']})
    return reports

def glyph_line(folder: Path, name: str):
    return selected_preview.glyph_line(folder, name)

def make_slot_sheet(slot: int, scale: int):
    from PIL import Image, ImageDraw, ImageFont
    selected_preview.matrix.SAMPLE_SIZE = 16
    selected_preview.matrix.CHARS = CHARS
    original = {variant: glyph_line(SOURCE, f'textfont{slot}_16_{variant}') for variant in VARIANTS}
    candidate = {variant: glyph_line(SAMPLE_ROOT / f'textfont{slot}_16_{variant}' / 'readback', f'textfont{slot}_16_{variant}') for variant in VARIANTS}
    reference = original[0]
    if any((row.size != reference.size for rows in (original, candidate) for row in rows.values())):
        raise RuntimeError(f'Glyph strip dimensions differ for slot {slot}')
    strip_width = reference.width * scale
    strip_height = reference.height * scale
    margin_left = 180 if scale == 1 else 205
    top = 102 if scale == 1 else 118
    row_gap = 8 if scale == 1 else 12
    row_height = strip_height + row_gap
    panel_gap = 22 if scale == 1 else 28
    panel_height = 35 + 2 * row_height + 6
    width = max(760 if scale == 1 else 0, margin_left + strip_width + 28)
    height = top + 2 * (panel_height + panel_gap) + 14
    font_path = str(SHARED / 'LXGWWenKai-Regular.ttf')
    title_font = ImageFont.truetype(font_path, 23 if scale == 1 else 27)
    label_font = ImageFont.truetype(font_path, 16 if scale == 1 else 19)
    sub_font = ImageFont.truetype(font_path, 14 if scale == 1 else 17)
    image = Image.new('RGB', (width, height), '#17212e')
    draw = ImageDraw.Draw(image)
    zoom_note = '原尺寸（16px字格）' if scale == 1 else f'PSP 实读回 ×{scale}'
    draw.text((18, 12), f'{slot}号字库\u3000文渊圆体 Regular\u3000去描边预览\u3000{zoom_note}', font=title_font, fill='#f3f5f7')
    draw.text((18, 47), f'样字：{CHARS}', font=label_font, fill='#c7d4e5')
    draw.text((18, 75), '候选已去除描边与偏移暗影，保留较白字面。', font=sub_font, fill='#a8b6c8')
    panel_y = top
    for variant in VARIANTS:
        draw.rounded_rectangle((10, panel_y, width - 10, panel_y + panel_height), radius=9, fill='#202c3b')
        draw.text((20, panel_y + 7), f'字库变体 {variant}', font=label_font, fill='#f0f2f4')
        row_y = panel_y + 34
        for label, strip in (('原版', original[variant]), ('去描边', candidate[variant])):
            draw.text((20, row_y + max(0, (strip_height - 18) // 2)), label, font=sub_font, fill='#aebed3' if label == '原版' else '#e2c9a0')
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
    for slot in SLOTS:
        for scale, suffix in ((1, '原尺寸'), (4, '4倍放大')):
            output = OUT / f'{slot}号_文渊圆体_去描边对照_{suffix}.png'
            make_slot_sheet(slot, scale).save(output)
            outputs.append({'path': str(output), 'sha256': sha256(output)})
    manifest = {'status': 'PASS', 'sample_characters': CHARS, 'sample_character_count': len(CHARS), 'sample_size': 16, 'slots': list(SLOTS), 'candidate': {'font': 'WenYuanRoundedSC-Regular', 'outline_variant_0': 0.0, 'outline_variant_1': 0.0, 'variant_shift_alpha': 0.0, 'downsample_filter': 'BOX', 'fill_gamma': 1.0}, 'source_iso_modified': False, 'translation_database_modified': False, 'runtime_tested': False, 'build_reports': build_reports, 'preview_images': outputs}
    (OUT / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
