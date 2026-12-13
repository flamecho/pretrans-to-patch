"""Pack original RGBA PNGs at 1:1 and retain an exact inverse crop manifest."""
import _ptp_source_config_461353dc2a as _ptp_config
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import csv
import hashlib
import json
import math
from PIL import Image, ImageDraw, ImageFont
from revision_support import WORK, REPORT, progress, save
HANDOFF = Path(_ptp_config.value('input_290b708974'))
OUTPUT = HANDOFF / '1K拼图交接'
STAGING = WORK / 'outputs/atlas_handoff_20261208'
SIDE = 1024
MARGIN = 8
TOP = 36
LABEL_HEIGHT = 16
GAP = 2

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def contains(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax <= bx and ay <= by and (ax + aw >= bx + bw) and (ay + ah >= by + bh)

def split_free_rectangles(free, used):
    ux, uy, uw, uh = used
    result = []
    for rect in free:
        x, y, width, height = rect
        if ux >= x + width or ux + uw <= x or uy >= y + height or (uy + uh <= y):
            result.append(rect)
            continue
        if uy > y:
            result.append((x, y, width, uy - y))
        if uy + uh < y + height:
            result.append((x, uy + uh, width, y + height - uy - uh))
        if ux > x:
            result.append((x, y, ux - x, height))
        if ux + uw < x + width:
            result.append((ux + uw, y, x + width - ux - uw, height))
    result = list(dict.fromkeys(result))
    return [rect for i, rect in enumerate(result) if not any((i != j and contains(other, rect) for j, other in enumerate(result)))]

def pack(items, key):
    pages = []
    for item in sorted(items, key=key, reverse=True):
        width, height = item['native_dimensions']
        packed_w, packed_h = (width + GAP, height + LABEL_HEIGHT + GAP)
        options = []
        for page_i, page in enumerate(pages):
            for x, y, free_w, free_h in page['free']:
                if packed_w <= free_w and packed_h <= free_h:
                    left_x, left_y = (free_w - packed_w, free_h - packed_h)
                    options.append((min(left_x, left_y), max(left_x, left_y), y, x, page_i))
        if options:
            _, _, y, x, page_i = min(options)
        else:
            page_i = len(pages)
            pages.append({'free': [(MARGIN, TOP, SIDE - MARGIN * 2, SIDE - TOP - MARGIN)], 'items': []})
            x, y = (MARGIN, TOP)
        rectangle = (x, y, packed_w, packed_h)
        pages[page_i]['free'] = split_free_rectangles(pages[page_i]['free'], rectangle)
        pages[page_i]['items'].append(dict(item, card_xy=[x, y], crop_box=[x, y + LABEL_HEIGHT, x + width, y + LABEL_HEIGHT + height]))
    return pages

def best_pack(items):

    def dimensions(item):
        width, height = item['native_dimensions']
        return (width + GAP, height + LABEL_HEIGHT + GAP)
    keys = [lambda item: (dimensions(item)[0] * dimensions(item)[1], max(dimensions(item))), lambda item: (max(dimensions(item)), min(dimensions(item))), lambda item: (dimensions(item)[1], dimensions(item)[0]), lambda item: (dimensions(item)[0], dimensions(item)[1]), lambda item: (sum(dimensions(item)), dimensions(item)[0] * dimensions(item)[1])]
    candidates = [pack(items, key) for key in keys]
    return min(candidates, key=lambda pages: (len(pages), len(pages[-1]['items'])))

def main():
    assert not OUTPUT.exists(), f'Preserve existing output: {OUTPUT}'
    original_mapping = json.loads((HANDOFF / '资源回填映射.json').read_text(encoding='utf-8'))
    old_data = json.loads((WORK / 'outputs/image_handoff_20261208/handoff_data.json').read_text(encoding='utf-8'))
    file_info = {row[1]: row for row in old_data['files']}
    items = []
    for number, item in enumerate(original_mapping['images'], 1):
        items.append(dict(item, asset_id=f'I{number:03d}', category=file_info[item['filename']][2]))
    planned = [('混合', page) for page in best_pack(items)]
    packed_area = sum(((item['native_dimensions'][0] + GAP) * (item['native_dimensions'][1] + LABEL_HEIGHT + GAP) for item in items))
    area_lower_bound = math.ceil(packed_area / ((SIDE - MARGIN * 2) * (SIDE - TOP - MARGIN)))
    assert len(planned) == area_lower_bound == 7
    print('423 images ->', len(planned), 'pages; area lower bound', area_lower_bound, flush=True)
    assert sum((len(page['items']) for _, page in planned)) == len(items) == 423
    (OUTPUT / '待P拼图').mkdir(parents=True)
    (OUTPUT / '逐图文字说明').mkdir()
    (OUTPUT / '处理后拼图').mkdir()
    STAGING.mkdir(parents=True, exist_ok=True)
    id_font = ImageFont.truetype(_ptp_config.value('input_013e8f77e6'), 12)
    title_font = ImageFont.truetype(str(HANDOFF / '字体/ChillRoundFBold.otf'), 18)
    sheets = []
    manifest_items = []
    workbook_rows = []
    label_rows = []
    for page_number, (group, page) in enumerate(planned, 1):
        filename = f'1K_{page_number:02d}.png'
        canvas = Image.new('RGBA', (SIDE, SIDE), '#202A35')
        draw = ImageDraw.Draw(canvas)
        draw.text((MARGIN, 7), f'{filename}    原像素1:1    不移动、不缩放', font=title_font, fill='#F0F4F8')
        page_items = sorted(page['items'], key=lambda item: (item['crop_box'][1], item['crop_box'][0]))
        notes = [f'{filename} 修图文字对照', '画布必须保持1024×1024。原图在拼图中为1:1原始像素，不得移动、旋转、缩放或重新排版。', 'I编号仅用于对照，不是游戏文字。保留透明通道，导出同名PNG。', '先参考同类图片恢复底纹，清除旧字、描边及灰边后再嵌字。', '字体用寒蝉全圆体Bold；字重参照已确认v5最右列，原尺寸下清晰可读。', '保留底纹、装饰、字色、描边及普通/选中状态。游戏Logo、角色插画保持原样。', '']
        for item in page_items:
            source = HANDOFF / item['png_relative']
            assert sha256(source) == item['png_sha256']
            with Image.open(source) as original:
                image = original.convert('RGBA')
            x, y = item['card_xy']
            crop_box = item['crop_box']
            width, height = image.size
            draw.rectangle((x, y, x + width - 1, y + LABEL_HEIGHT - 1), fill='#D5DFE8')
            draw.text((x + 2, y + 1), item['asset_id'], font=id_font, fill='#112336')
            canvas.paste(image, (crop_box[0], crop_box[1]))
            assert canvas.crop(crop_box).tobytes() == image.tobytes(), item['filename']
            manifest_item = dict(item, atlas_filename=filename, image_size=[width, height], scale=1, rotation=0)
            manifest_items.append(manifest_item)
            originals = '\n'.join((f"{label['index']}. {label['original']}" for label in item['labels']))
            translations = '\n'.join((f"{label['index']}. {label['translation']}" for label in item['labels']))
            workbook_rows.append([filename, item['asset_id'], item['filename'], item['category'], originals, translations, ', '.join(map(str, crop_box)), file_info[item['filename']][6]])
            notes.extend([f"{item['asset_id']}  {item['filename']}", f"处理说明：{file_info[item['filename']][6]}"])
            for label in item['labels']:
                box = label['suggested_box']
                atlas_box = [box[0] + crop_box[0], box[1] + crop_box[1], box[2] + crop_box[0], box[3] + crop_box[1]]
                label_rows.append([filename, item['asset_id'], item['filename'], label['index'], label['position'], label['original'], label['translation'], ', '.join(map(str, atlas_box))])
                notes.append(f"  {label['index']}. {label['position']}：{label['original']} → {label['translation']}")
            notes.append('')
        atlas_path = OUTPUT / '待P拼图' / filename
        canvas.save(atlas_path, format='PNG', compress_level=9)
        with Image.open(atlas_path) as saved:
            assert saved.mode == 'RGBA' and saved.size == (SIDE, SIDE)
            for item in page_items:
                with Image.open(HANDOFF / item['png_relative']) as original:
                    assert saved.crop(item['crop_box']).tobytes() == original.convert('RGBA').tobytes(), item['filename']
        (OUTPUT / '逐图文字说明' / filename.replace('.png', '.txt')).write_text('\n'.join(notes), encoding='utf-8-sig')
        sheets.append({'filename': filename, 'category': group, 'image_count': len(page_items), 'label_count': sum((len(item['labels']) for item in page_items)), 'size': [SIDE, SIDE], 'sha256': sha256(atlas_path)})
        print(filename, len(page_items), 'images saved and RGBA-verified', flush=True)
    manifest = {'created_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'original_handoff': str(HANDOFF), 'atlas_directory': str(OUTPUT), 'canvas_size': [SIDE, SIDE], 'image_scale': 1, 'resampling': None, 'image_count': len(items), 'label_count': len(label_rows), 'atlas_count': len(sheets), 'crop_box_convention': '[left, top, right, bottom], right/bottom exclusive; original full RGBA extent', 'all_original_rgba_pixels_preserved': True, 'minimum_pages_for_reserved_label_gap_layout': area_lower_bound, 'sheets': sheets, 'images': manifest_items}
    save(OUTPUT / '拼图切图坐标.json', manifest)
    with (OUTPUT / '拼图文字对照.tsv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, delimiter='\t')
        writer.writerow(['拼图文件', '图块编号', '原图片文件名', '区域序号', '位置或状态', '原字', '替换中文', '文字位置（拼图像素）'])
        writer.writerows(label_rows)
    instructions = [['拼图数量', f'{len(sheets)}张1024×1024 PNG，包含全部423张原图、646处文字。'], ['清晰度', '每张小图按原始像素1:1放置，未缩放、旋转或重采样，RGBA逐像素核对一致。'], ['对照方法', '按拼图文件和I编号查找中文。每张拼图附独立文字说明，可单张交给其他模型处理。'], ['清字', '对齐同类图恢复底纹，彻底清除原字、描边和灰边后再嵌中文。'], ['字体与字重', '使用上级字体文件夹中的寒蝉全圆体Bold，参考已确认v5最右列，保持清晰可读。'], ['保留内容', '保留底纹、装饰、角色插画、原配色、描边及普通/选中状态。游戏Logo保持原样。'], ['画布与位置', '固定1024×1024，不移动、缩放、旋转、裁切或重新排列小图，不增添边缘或留白。'], ['透明度', '保留PNG透明通道，不把透明区域填成白色或黑色。'], ['返回方式', '处理后的整张拼图同名保存到“处理后拼图”文件夹，返回后由我按坐标切回原文件。'], ['编号', 'I编号位于小图外部，不属于游戏素材；切图时自动排除。']]
    guide = ['1K拼图修图说明', ''] + [f'{i + 1}. {key}：{value}' for i, (key, value) in enumerate(instructions)]
    (OUTPUT / '先读我_拼图修图说明.txt').write_text('\n'.join(guide) + '\n', encoding='utf-8-sig')
    save(STAGING / 'atlas_workbook_data.json', {'output_dir': str(OUTPUT), 'summary': [[sheet['filename'], sheet['category'], sheet['image_count'], sheet['label_count'], '1024 × 1024'] for sheet in sheets], 'files': workbook_rows, 'labels': label_rows, 'instructions': instructions})
    progress(f"1K拼图已生成：423张原图以1:1原始像素排入{len(sheets)}{_ptp_config.value('text_data_f150ce6fb2')}")
if __name__ == '__main__':
    main()
