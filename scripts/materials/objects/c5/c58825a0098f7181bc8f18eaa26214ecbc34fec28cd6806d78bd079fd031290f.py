"""Export lossless original PNGs and per-file/per-label handoff data."""
import _ptp_source_config_461353dc2a as _ptp_config
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import csv
import hashlib
import json
import shutil
import numpy as np
from PIL import Image
from revision_support import WORK, REPORT, save, progress
from gim_native import GIM
OUT = Path(_ptp_config.value('input_3015ee1488'))
STAGING = WORK / 'outputs/image_handoff_20261208'

def group_name(path):
    if path.startswith('subimage/'):
        return '金色名札' if '/name_o_' in path else '蓝色名札'
    if path.startswith('image/memory/'):
        return '回想列表图片'
    return '界面图片'

def position_note(row, index):
    label = row['labels'][index]
    name = Path(row['source']).stem
    total = len(row['labels'])
    if name.startswith('charasel_gen_'):
        return ['上卡顶部姓名', '上卡底部倒置姓名', '下卡顶部姓名', '下卡底部倒置姓名'][index]
    if name.startswith('charasel_par_'):
        return ['上半地点标签', '下半地点标签'][index]
    if name.startswith('title_load_'):
        return f'右侧第{index + 1}个按钮，Logo保持原样'
    if name.startswith(('cgm_chhead_',)):
        return ['左侧姓名', '中部完成度', '右侧页标识'][index]
    if name.startswith('cgm_head_'):
        return ['左侧标题', '中部完成度'][index]
    if name.startswith('option_plate_') or name == 'option_vplate':
        return '上半普通状态' if label['box'][1] < (144 if name == 'option_plate_volume' else 48) else '下半选中状态'
    if name.startswith('icon_') and total == 2:
        return f'提示第{index + 1}行'
    if total == 2 and name.startswith(('title_btn_', 'option_btn_', 'mode_', 'dialog_btn_', 'map_', 'cgm_btn_', 'cgm_arraw', 'option_onryo_', 'option_vname_')):
        return ['上半普通状态', '下半选中状态'][index]
    if label.get('rotation'):
        return f"第{index + 1}处，旋转{label['rotation']}度"
    return '单处文字' if total == 1 else f'第{index + 1}处，依位置范围定位'

def image_note(row):
    name = Path(row['source']).stem
    if name.startswith('title_load_'):
        return '仅右侧菜单按钮换字；游戏Logo、左侧插画与版权保持原样。'
    if name.startswith('save_empty'):
        return '仅把EMPTY改为空存档；底下游戏Logo保持原样。'
    if row['source'].startswith('image/memory/'):
        return '仅改回想标题；保留角色插画、边框与装饰。'
    if name.startswith('charasel_gen_'):
        return '上下两张卡的顶部/底部姓名均需处理；底部姓名保持原倒置方向。'
    if name.startswith('option_plate_') or name == 'option_vplate':
        return '保留两种状态、复选框、底纹与设置项顺序；逐处对照中的位置仅供定位。'
    if name.startswith('cgm_btn_'):
        return '只替换齿轮周围的姓名；保留人物头像、齿轮轮廓和两种状态。'
    if len(row['labels']) > 1:
        return '所有区域均需替换，普通/选中状态分别保留原配色与装饰。'
    return '先清除原字与描边，再嵌中文；保留底纹、装饰与原图大小。'

def main():
    assert not OUT.exists(), f'Preserve existing handoff: {OUT}'
    OUT.mkdir(parents=True)
    (OUT / '待P图片').mkdir()
    (OUT / '样式参考').mkdir()
    (OUT / '字体').mkdir()
    STAGING.mkdir(parents=True, exist_ok=True)
    catalog_path = WORK / 'text_audit/image_translation_catalog.json'
    catalog = json.loads(catalog_path.read_text('utf-8'))
    file_rows = []
    label_rows = []
    mappings = []
    for number, row in enumerate(catalog['images'], 1):
        relative = Path(row['source'])
        prefix = 'name' if row['source'].startswith('subimage/') else relative.parts[1]
        filename = prefix + '__' + relative.with_suffix('.png').name
        source = WORK / 'decoded_images' / relative.with_suffix('.png')
        target = OUT / '待P图片' / filename
        assert not target.exists(), filename
        native = GIM(WORK / 'original_images' / relative)
        image = Image.open(source).convert('RGBA')
        assert np.array_equal(np.asarray(image), np.asarray(native.image)), filename
        shutil.copyfile(source, target)
        assert hashlib.sha256(source.read_bytes()).digest() == hashlib.sha256(target.read_bytes()).digest()
        originals = []
        translations = []
        details = []
        for i, item in enumerate(row['labels']):
            position = position_note(row, i)
            originals.append(f"{i + 1}. {item['source']}")
            translations.append(f"{i + 1}. {item['text']}")
            label_rows.append([filename, i + 1, position, item['source'], item['text'], ', '.join((str(v) for v in item['box'])), item['size'], item['fill'], item['stroke'], f"{item.get('rotation', 0)}度" if item.get('rotation') else '保持原方向'])
            details.append(dict(index=i + 1, position=position, original=item['source'], translation=item['text'], suggested_box=item['box'], size=item['size'], fill=item['fill'], outline=item['stroke'], rotation=item.get('rotation', 0)))
        file_rows.append([number, filename, group_name(row['source']), '\n'.join(originals), '\n'.join(translations), f'{image.width} × {image.height}', image_note(row)])
        mappings.append(dict(filename=filename, png_relative='待P图片/' + filename, native_member=row['source'], native_dimensions=[image.width, image.height], png_sha256=hashlib.sha256(target.read_bytes()).hexdigest(), original_gim_sha256=hashlib.sha256(native.data).hexdigest(), labels=details))
    family_dir = Path(_ptp_config.value('input_d0397c7059'))
    for filename in ['ChillRoundFBold.otf', 'LICENSE.txt']:
        shutil.copyfile(family_dir / filename, OUT / '字体' / filename)
    preview = REPORT / '图片文字整体回调预览_v5_20261208/全部样张_原版_上一版_整体回调.png'
    shutil.copyfile(preview, OUT / '样式参考/已确认字重_v5.png')
    spec = _ptp_config.value('text_data_a521f3568e')
    (OUT / '修图要求.txt').write_text(spec, encoding='utf-8-sig')
    with (OUT / '图片文字对照.tsv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, delimiter='\t')
        writer.writerow(['图片文件名', '区域序号', '位置或状态', '需清除的原字', '替换中文', '位置范围像素', '参考字号', '字色', '描边色', '方向'])
        writer.writerows(label_rows)
    save(OUT / '资源回填映射.json', dict(created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), game='おもちゃ箱の国のアリス ～ Wonderful Wonder World ～', catalog_sha256=hashlib.sha256(catalog_path.read_bytes()).hexdigest(), image_count=len(file_rows), label_count=len(label_rows), game_logo_excluded=True, original_images_unmodified=True, runtime_tested=False, images=mappings))
    instructions = _ptp_config.value('instructions_7ca065c32a')
    save(STAGING / 'handoff_data.json', dict(output_dir=str(OUT), files=file_rows, labels=label_rows, instructions=instructions, counts=dict(Counter((r[2] for r in file_rows)))))
    progress(f'已按用户要求导出修图交接原图：{len(file_rows)}张PNG集中到{OUT}/待P图片，逐张与实际GIM解码像素及PNG副本哈希核对一致；{len(label_rows)}处原字/中文/位置对照已整理，正在生成Excel。Logo排除、先清字后嵌字、清晰可读要求已写入交接说明。')
    print(OUT)
if __name__ == '__main__':
    main()
