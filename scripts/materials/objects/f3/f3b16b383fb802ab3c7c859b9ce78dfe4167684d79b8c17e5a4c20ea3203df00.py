"""Independent mapping/bounds/sample checks of the 36 compiled PSP fonts."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import argparse
import json
import sys
from pathlib import Path
import build_production_fonts_20261204 as production
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
PREVIEW = WORK / 'preview/production_fonts_20261204_r2'
CHARS = '彩雪晴明和泉道式神字'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--font-root', type=Path)
    parser.add_argument('--corpus', type=Path)
    parser.add_argument('--preview-root', type=Path, default=PREVIEW)
    parser.add_argument('--story-plan', type=Path, default=AUDIT / 'story_soft_wrap_plan_20261204_r3.json')
    parser.add_argument('--replay-plan', type=Path, default=AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r2.json')
    parser.add_argument('--shadow-preview-root', type=Path)
    parser.add_argument('--preserve-baseline', type=Path)
    parser.add_argument('--report', type=Path, default=AUDIT / 'production_font_rasterized_validation_20261205_r3.json')
    args = parser.parse_args()
    if args.corpus:
        production.CORPUS = args.corpus.resolve()
    if args.font_root:
        production.ROOT = args.font_root.resolve()
        production.CHECKPOINT = production.ROOT / 'build_checkpoint.json'
    sys.path.insert(0, _ptp_config.value('input_7f225ecd0a'))
    from PIL import Image, ImageDraw, ImageFont
    import build_user_selected_font_preview as selected
    checkpoint = production.read_json(production.CHECKPOINT)
    if checkpoint['status'] != 'PASS' or checkpoint['completed_count'] != 36:
        raise ValueError('All 36 fonts must finish before final independent checks')
    corpus = production.read_json(production.CORPUS)
    required = set(corpus['required_characters'])
    matrix = selected.matrix
    matrix.CHARS = CHARS
    matrix.SAMPLE_SIZE = 16
    resource_results = []
    for item in checkpoint['resources']:
        name = item['resource']
        if production.sha(item.get('psb') or item.get('path')) != item['sha256']:
            raise ValueError(f'Compiled font hash drift: {name}')
        tree, pages = matrix.read_font(production.ROOT / name / 'readback', name)
        original = production.read_json(WORK / f'plain/font_psb/{name}.json')
        if tree.get('spec') != 'psp' or not required.issubset(tree['code']):
            raise ValueError(f'Invalid native font lookup: {name}')
        nonempty = 0
        for char in required:
            glyph, bitmap = matrix.extract_glyph(tree, pages, char)
            page = pages[int(glyph['id'])]
            x, y, w, h = (float(glyph[k]) for k in ('x', 'y', 'w', 'h'))
            if x < 0 or y < 0 or x + w > page.width or (y + h > page.height):
                raise ValueError(f'Glyph atlas bounds invalid: {name}/{char}')
            if char.isspace():
                if char in original['code'] and glyph != original['code'][char]:
                    raise ValueError(f'Original spacing mapping changed: {name}/{char!r}')
            else:
                if not bitmap.getchannel('A').getbbox():
                    raise ValueError(f'Blank required glyph: {name}/{char}')
                if int(glyph['id']) < len(original['source']):
                    raise ValueError(f'Required glyph kept an old Japanese atlas: {name}/{char}')
                nonempty += 1
        resource_results.append({'resource': name, 'lookup_characters': len(required), 'nonspacing_glyphs_checked': nonempty, 'atlas_bounds_failures': 0, 'empty_visible_glyphs': 0})
    sample_identity = []
    for slot in (2, 5):
        for variant in (0, 1):
            name = f'textfont{slot}_16_{variant}'
            output, output_pages = matrix.read_font(production.ROOT / name / 'readback', name)
            approved, approved_pages = matrix.read_font(WORK / 'scratch_wenyuan_no_outline_20261204_r4' / name / 'readback', name)
            for char in CHARS:
                a, pixels_a = matrix.extract_glyph(output, output_pages, char)
                b, pixels_b = matrix.extract_glyph(approved, approved_pages, char)
                metric_fields = ('a', 'b', 'd', 'h', 'height', 'w', 'width')
                if any((a[k] != b[k] for k in metric_fields)):
                    raise ValueError(f'Approved Wenyuan metrics drift: {name}/{char}')
                if pixels_a.size != pixels_b.size or pixels_a.tobytes() != pixels_b.tobytes():
                    raise ValueError(f'Approved Wenyuan sample pixels drift: {name}/{char}')
            sample_identity.append({'resource': name, 'sample_characters': CHARS, 'identical_glyph_pixels_and_metrics': 10})
    shadow_identity = []
    if args.shadow_preview_root:
        for slot in (0, 1, 3, 4):
            name = f'textfont{slot}_16_1'
            output, output_pages = matrix.read_font(production.ROOT / name / 'readback', name)
            shown, shown_pages = matrix.read_font(args.shadow_preview_root / name / 'readback', name)
            for char in CHARS:
                a, pixels_a = matrix.extract_glyph(output, output_pages, char)
                b, pixels_b = matrix.extract_glyph(shown, shown_pages, char)
                if any((a[k] != b[k] for k in ('a', 'b', 'd', 'h', 'height', 'w', 'width'))) or pixels_a.size != pixels_b.size or pixels_a.tobytes() != pixels_b.tobytes():
                    raise ValueError(f'Shown halo-repair sample changed: {name}/{char}')
            shadow_identity.append({'resource': name, 'identical_glyph_pixels_and_metrics': 10})
    baseline_preservation = None
    if args.preserve_baseline:
        native_baseline = production.read_json(args.preserve_baseline / 'build_checkpoint.json')
        base_items = {x['resource']: x for x in native_baseline['resources']}
        copied_count = 0
        advances_checked = 0
        for item in checkpoint['resources']:
            name = item['resource']
            slot, size, variant = map(int, name.removeprefix('textfont').split('_'))
            if not (slot in (0, 1, 3, 4) and variant == 1):
                if item['sha256'] != base_items[name]['sha256']:
                    raise ValueError(f'Unrequested font binary changed: {name}')
                copied_count += 1
            before = production.read_json(args.preserve_baseline / name / 'readback' / f'{name}.json')['code']
            after = production.read_json(production.ROOT / name / 'readback' / f'{name}.json')['code']
            for char in required:
                if before[char]['width'] != after[char]['width']:
                    raise ValueError(f'Halo repair changes actual text advance: {name}/{char}')
                advances_checked += 1
        baseline_preservation = {'binary_identical_untouched_fonts': copied_count, 'actual_glyph_advances_identical': advances_checked, 'baseline': str(args.preserve_baseline)}
    actual_codes = [production.read_json(production.ROOT / f'textfont{slot}_16_0/readback/textfont{slot}_16_0.json')['code'] for slot in range(6)]

    def actual_width(text, scale=1):
        text = text.replace('$cf.playerName;', '彩雪')
        return max((sum((float(code[c]['width']) for c in text)) * scale for code in actual_codes))
    replay = production.read_json(args.replay_plan)
    replay_rows = 0
    layout_overflows = []
    for item in replay['items']:
        if item['surface'] != 'replay_summary_synopsis':
            continue
        for source_line, target_line in zip(item['source'].split('\n'), item['target'].split('\n')):
            indent_len = len(source_line) - len(source_line.lstrip('\t '))
            content = target_line[indent_len:]
            measured = actual_width(content, 15 / 16)
            if measured > 120 + 1e-06:
                layout_overflows.append({'surface': 'replay', 'location': item['location'], 'line': content, 'width': measured, 'limit': 120})
            replay_rows += 1
    story = production.read_json(args.story_plan)
    checked_story_lines = 0
    for item in story['items']:
        if item['status'] not in ('source_single_line_retained_fits', 'punctuation_partition_proposed', 'width_driven_extra_rows_proposed', 'manual_phrase_or_pause_reviewed'):
            continue
        for line in item['target'].split('\n'):
            measured = actual_width(line)
            if measured > item['width_limit'] + 1e-06:
                layout_overflows.append({'surface': 'story', 'location': item['location'], 'line': line, 'width': measured, 'limit': item['width_limit']})
            checked_story_lines += 1
    args.preview_root.mkdir(parents=True, exist_ok=True)
    face = str(WORK.parent / 'resources/fonts/LXGWWenKai-Regular.ttf')
    label_font = ImageFont.truetype(face, 17)
    title_font = ImageFont.truetype(face, 25)
    image = Image.new('RGB', (1100, 160 + 6 * 170), '#1b2430')
    painter = ImageDraw.Draw(image)
    painter.text((20, 12), '雅恋 PSP：正式36份字库中的16px十字实读回核查', font=title_font, fill='white')
    painter.text((20, 51), '彩雪晴明和泉道式神字    上行原版，下行汉化；左变体0，右变体1；2倍最近邻放大', font=label_font, fill='#d4dbe5')
    painter.text((20, 80), '2/5号的40个字形像素和度量与已确认的无描边样张逐字相同', font=label_font, fill='#d4dbe5')
    labels = {0: '0 霞鹜975黑 400W', 1: '1 霞鹜文楷 Light', 2: '2 文渊圆体 Regular', 3: '3 霞鹜975黑 400W', 4: '4 霞鹜975黑 400W', 5: '5 文渊圆体 Regular'}

    def preview_strip(folder, name):
        tree, pages = matrix.read_font(folder, name)
        line = Image.new('RGBA', (len(CHARS) * 19 + 12, 28))
        pen_x = 6.0
        for char in CHARS:
            glyph, bitmap = matrix.extract_glyph(tree, pages, char)
            top = round(4 - float(glyph['a']))
            if top < 0 or top + bitmap.height > line.height:
                raise ValueError(f'Preview clips a native glyph: {name}/{char}')
            line.alpha_composite(bitmap, (round(pen_x), top))
            pen_x += float(glyph['width']) + 3
        return line
    for slot in range(6):
        top = 123 + slot * 170
        painter.text((20, top), labels[slot], font=label_font, fill='#f2cd87')
        for row, source in enumerate((True, False)):
            painter.text((20, top + 40 + row * 59), '原版' if source else '汉化', font=label_font, fill='#d4dbe5')
            for variant in (0, 1):
                name = f'textfont{slot}_16_{variant}'
                folder = WORK / 'plain/font_psb' if source else production.ROOT / name / 'readback'
                strip = preview_strip(folder, name)
                scaled = strip.resize((strip.width * 2, strip.height * 2), Image.Resampling.NEAREST)
                image.paste(scaled, (90 + variant * 500, top + 21 + row * 59), scaled)
    output_preview = args.preview_root / '六套正式字库_16px十字实读回.png'
    image.save(output_preview)
    report = {'status': 'PASS' if not layout_overflows else 'FONT_PASS_LAYOUT_REVIEW_REQUIRED', 'font_structural_status': 'PASS', 'layout_status': 'PASS' if not layout_overflows else 'NEEDS_REVIEW', 'layout_overflows': layout_overflows, 'font_root': str(production.ROOT), 'story_plan': str(args.story_plan), 'date': '2026-12-05', 'native_resources': len(resource_results), 'required_characters_per_resource': len(required), 'total_required_lookup_checks': len(required) * len(resource_results), 'missing_glyphs': 0, 'empty_visible_glyphs': 0, 'out_of_atlas_glyphs': 0, 'accepted_wenyuan_sample_identity': sample_identity, 'shadow_edge_preview_identity': shadow_identity, 'baseline_preservation': baseline_preservation, 'replay_lines_checked_against_actual_compiled_advances': replay_rows, 'story_lines_checked_against_actual_compiled_advances': checked_story_lines, 'preview': str(output_preview), 'preview_sha256': production.sha(output_preview), 'resource_results': resource_results, 'runtime_tested': False}
    production.write_json(args.report, report)
    print(json.dumps({k: v for k, v in report.items() if k != 'resource_results'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
