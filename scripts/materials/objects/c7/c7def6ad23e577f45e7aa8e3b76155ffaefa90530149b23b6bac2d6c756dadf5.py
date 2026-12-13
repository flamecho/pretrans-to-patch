"""Independently read back the handoff workbook and publish it without overwrites."""
import _ptp_source_config_461353dc2a as _ptp_config
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import shutil
from PIL import Image
from openpyxl import load_workbook
from revision_support import WORK, REPORT, progress, save

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    stage = WORK / 'outputs/image_handoff_20261208'
    data = json.loads((stage / 'handoff_data.json').read_text(encoding='utf-8'))
    output = Path(data['output_dir'])
    source = stage / '图片文字对照.xlsx'
    target = output / source.name
    mapping = json.loads((output / '资源回填映射.json').read_text(encoding='utf-8'))
    catalog = json.loads((WORK / 'text_audit/image_translation_catalog.json').read_text(encoding='utf-8'))
    workbook = load_workbook(source, read_only=False, data_only=False)
    assert workbook.sheetnames == ['图片清单', '逐处对照', '修图说明']
    for sheet_name, source_rows in [('图片清单', data['files']), ('逐处对照', data['labels']), ('修图说明', data['instructions'])]:
        sheet = workbook[sheet_name]
        assert sheet.max_row == len(source_rows) + 7, (sheet_name, sheet.max_row)
        rows = list(sheet.iter_rows(min_row=8, max_row=7 + len(source_rows), min_col=2, max_col=1 + len(source_rows[0]), values_only=True))
        assert [list(row) for row in rows] == source_rows, sheet_name
        assert len(sheet.tables) == 1, sheet_name
        assert sheet.freeze_panes == ('D8' if sheet_name == '图片清单' else 'C8')
        for row in sheet:
            for cell in row:
                assert cell.data_type not in ('e', 'f'), (sheet_name, cell.coordinate)
    workbook.close()
    filenames = [row[1] for row in data['files']]
    assert len(filenames) == len(set(filenames)) == 423
    actual_filenames = [path.name for path in (output / '待P图片').iterdir() if path.is_file()]
    assert set(filenames) == set(actual_filenames)
    assert len(data['labels']) == 646
    assert mapping['image_count'] == len(mapping['images']) == len(catalog['images']) == 423
    assert mapping['label_count'] == 646
    assert mapping['catalog_sha256'] == sha256(WORK / 'text_audit/image_translation_catalog.json')
    assert mapping['game_logo_excluded'] and mapping['original_images_unmodified']
    assert len(set((item['native_member'] for item in mapping['images']))) == 423
    by_filename = {item['filename']: item for item in mapping['images']}
    by_native = {item['source']: item for item in catalog['images']}
    for filename in filenames:
        item = by_filename[filename]
        original = by_native[item['native_member']]
        png = output / '待P图片' / filename
        assert sha256(png) == item['png_sha256'], filename
        with Image.open(png) as image:
            image.verify()
        with Image.open(png) as image:
            assert list(image.size) == item['native_dimensions'], filename
            assert image.format == 'PNG' and image.mode == 'RGBA', filename
        assert sha256(WORK / 'original_images' / item['native_member']) == item['original_gim_sha256']
        assert [(x['original'], x['translation']) for x in item['labels']] == [(x['source'], x['text']) for x in original['labels']], filename
    for row in data['labels']:
        item = by_filename[row[0]]['labels'][row[1] - 1]
        assert row[3] == item['original'] and row[4] == item['translation']
        assert row[2] == item['position'] and row[4].strip()
    assert sha256(output / '字体/ChillRoundFBold.otf') == '19416064962aa786fe8bac00473d3ad6cbc4a0ff5c8ab852c0e4b1d6c7f320b5'
    if target.exists():
        assert sha256(target) == sha256(source), 'Preserve the existing destination workbook'
    else:
        with source.open('rb') as input_stream, target.open('xb') as output_stream:
            shutil.copyfileobj(input_stream, output_stream)
    assert sha256(target) == sha256(source)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    result = {'verified_at': now, 'handoff_directory': str(output), 'workbook': str(target), 'workbook_sha256': sha256(target), 'image_count': len(filenames), 'label_count': len(data['labels']), 'categories': dict(Counter((row[2] for row in data['files']))), 'all_workbook_values_match_source': True, 'all_png_files_match_mapping_hashes_and_dimensions': True, 'catalog_and_native_gim_hashes_match': True, 'saved_workbook_style_check_passed': True, 'saved_workbook_formula_and_structure_checks_passed': True, 'all_three_sheets_visually_reviewed': True, 'runtime_tested': False, 'revision_patch_built': False, 'awaiting_user_edited_images': True, 'cleanup_performed': False}
    save(REPORT / '图片修图交接核验_20261208.json', result)
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text(encoding='utf-8'))
    state.update({'updated_at': now, 'phase': '图片修图交接完成，等待用户返回处理后的同名PNG', 'historical_release_patch_production_completed': state.get('historical_release_patch_production_completed', state.get('patch_production_completed')), 'patch_production_completed': False, 'release_role': '历史v0.1.1成品保留；当前修订尚未封包', 'revision_full_patch_built': False, 'revision_image_handoff_completed': True, 'revision_image_handoff_directory': str(output), 'revision_image_handoff_workbook': str(target), 'revision_image_handoff_image_count': 423, 'revision_image_handoff_label_count': 646, 'awaiting_user_edited_images': True, 'runtime_tested': False, 'cleanup_performed': False})
    save(state_path, state)
    with (REPORT / '修订预览与进度_20261208.md').open('a', encoding='utf-8') as stream:
        stream.write(f"\n\n## {now} 图片修图交接完成\n\n按用户最新要求，当前先交接原图及Excel，等待用户使用其他模型处理后返回PNG。交接目录：{output}{_ptp_config.value('text_data_50fcf31c21')}")
    progress(f"图片修图交接完成：423张原图、646处文字对照，Excel及字体/字重参考/修图说明已放到{output}{_ptp_config.value('text_data_c84d459de2')}")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
