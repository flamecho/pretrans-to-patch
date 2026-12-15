"""Independent baseline-preservation checks and decoded Latin/pinyin preview."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import json
import sys
from pathlib import Path
import repair_proportional_font_glyphs_20261204 as repair

def main():
    sys.path.insert(0, _ptp_config.value('input_0f39767f6b'))
    from PIL import Image, ImageDraw, ImageFont
    import build_user_selected_font_preview as selected
    prod = repair.production
    matrix = selected.matrix
    cp = prod.read_json(repair.CHECKPOINT)
    if cp['status'] != 'PASS' or cp['completed_count'] != 36:
        raise ValueError('Font repair has not finished')
    required = set(prod.read_json(prod.CORPUS)['required_characters'])
    changed = set(filter(repair.repair_character, required))
    results = []
    for item in cp['resources']:
        name = item['resource']
        if prod.sha(item['psb']) != item['sha256']:
            raise ValueError(f'Font hash drift: {name}')
        old, old_pages = matrix.read_font(repair.BASE / name / 'readback', name)
        new, new_pages = matrix.read_font(repair.ROOT / name / 'readback', name)
        report = prod.read_json(repair.ROOT / name / 'resource_build_report.json')
        if set(old['code']) != set(new['code']) or not required.issubset(new['code']):
            raise ValueError(f'Mapping set changed: {name}')
        for char, record in old['code'].items():
            if char not in changed and new['code'][char] != record:
                raise ValueError(f'Unrelated mapping changed: {name}/{char}')
        for i, before in old_pages.items():
            after = new_pages[i]
            if before.size != after.size or before.tobytes() != after.tobytes():
                raise ValueError(f'Unrelated page pixels changed: {name}/{i}')
        size = int(name.split('_')[1])
        for char in changed:
            g, bitmap = matrix.extract_glyph(new, new_pages, char)
            evidence = report['proportional_raster_evidence'][char]
            if evidence['padded_crop_loss_pixels'] or not evidence['wide_canvas_identity']:
                raise ValueError(f'Unverified pre-crop raster: {name}/{char}')
            if not bitmap.getchannel('A').getbbox() or int(g['w']) != int(g['width']):
                raise ValueError(f'Empty or fractional storage: {name}/{char}')
            if abs(float(g['b']) - float(g['a']) - size * 0.875) > 1e-06:
                raise ValueError(f'Shared baseline changed: {name}/{char}')
            if float(g['width']) < evidence['natural_advance']:
                raise ValueError(f'Advance truncates natural width: {name}/{char}')
        results.append({'resource': name, 'repaired_characters': len(changed), 'unchanged_mapping_records': len(old['code']) - len(changed), 'unchanged_original_atlas_pages': len(old_pages), 'padded_crop_loss_pixels': 0})
    sample = 'MWmwgyj āáǎà éěè'
    preview = repair.WORK / 'preview/proportional_font_repair_20261204_r1'
    preview.mkdir(parents=True, exist_ok=True)
    label_face = str(repair.WORK.parent / 'resources/fonts/LXGWWenKai-Regular.ttf')
    font = ImageFont.truetype(label_face, 17)
    title = ImageFont.truetype(label_face, 25)
    sheet = Image.new('RGB', (1400, 2200), '#1b2430')
    draw = ImageDraw.Draw(sheet)
    draw.text((20, 10), '雅恋 PSP：宽字母与拼音裁切修复／原生字库独立读回', font=title, fill='white')
    draw.text((20, 48), '上：原版（缺项留空）\u3000中：旧r2半字宽\u3000下：修复后。左为变体0，右为变体1；3倍最近邻放大。', font=font, fill='#cbd4df')
    draw.text((20, 75), '全部中文字形、旧纹理页和其他映射保持不变；这里展示静态解码，不代表游戏内运行验收。', font=font, fill='#cbd4df')

    def strip(folder, name):
        tree, pages = matrix.read_font(folder, name)
        image = Image.new('RGBA', (205, 32))
        x = 3
        for char in sample:
            if char == ' ':
                x += 6
                continue
            if char not in tree['code']:
                x += 10
                continue
            g, bitmap = matrix.extract_glyph(tree, pages, char)
            y = round(6 - float(g['a']))
            if y < 0 or y + bitmap.height > image.height or x + bitmap.width > image.width:
                raise ValueError(f'Preview clips glyph: {name}/{char}')
            image.alpha_composite(bitmap, (x, y))
            x += round(float(g['width'])) + 1
        return image
    for slot in range(6):
        y = 112 + slot * 345
        draw.text((20, y), f'字库{slot}', font=font, fill='#f1cd87')
        for row, label in enumerate(('原版', '旧r2', '修复')):
            draw.text((20, y + 30 + row * 100), label, font=font, fill='white')
            for variant in (0, 1):
                name = f'textfont{slot}_16_{variant}'
                folder = repair.WORK / 'plain/font_psb' if row == 0 else (repair.BASE if row == 1 else repair.ROOT) / name / 'readback'
                image = strip(folder, name)
                image = image.resize((image.width * 3, image.height * 3), Image.Resampling.NEAREST)
                sheet.paste(image, (85 + variant * 650, y + 13 + row * 100), image)
    path = preview / '六套字库_拉丁与拼音_修复前后实读回.png'
    sheet.save(path)
    output = {'status': 'PASS', 'font_root': str(repair.ROOT), 'baseline_font_root': str(repair.BASE), 'resource_count': 36, 'repaired_characters_per_resource': len(changed), 'repaired_glyphs_total': 36 * len(changed), 'unchanged_nonproportional_glyph_records': sum((x['unchanged_mapping_records'] for x in results)), 'original_atlas_page_pixel_changes': 0, 'pre_crop_pixel_loss': 0, 'shared_baseline_failures': 0, 'preview': str(path), 'preview_sha256': prod.sha(path), 'results': results, 'runtime_tested': False}
    prod.write_json(repair.AUDIT / 'proportional_font_repair_validation_20261204.json', output)
    print(json.dumps({k: v for k, v in output.items() if k != 'results'}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
