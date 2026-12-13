"""Locate retained native glyphs among the selected v1.0.0 display fonts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from context import *

def main():
    required = json.loads((TASK / 'required_characters.json').read_text('utf-8'))
    reports = []
    for name in ('advfont.ffu', 'font_Normal.ffu', 'sysfont.ffu'):
        original = read_font((BASE / 'original_fonts' / name).read_bytes())
        old_patch = read_font((TASK / 'v1_0_0_fonts' / name).read_bytes())
        current = read_font((TASK / 'fonts_final' / name).read_bytes())
        same_native, differing, not_native = ([], [], [])
        for char in required:
            key = utf8key(char)
            if key not in old_patch['mapping']:
                continue
            before = old_patch['glyphs'][old_patch['mapping'][key]]
            if key not in original['mapping']:
                not_native.append(char)
                continue
            source = original['glyphs'][original['mapping'][key]]
            if (before['width'], before['height'], before['bytes']) == (source['width'], source['height'], source['bytes']):
                same_native.append(char)
            else:
                differing.append(char)
        reports.append({'font': name, 'required_old_glyphs_identical_to_retail_font': same_native, 'old_glyphs_changed_from_retail': differing, 'old_glyphs_not_in_retail_mapping': not_native, 'restoring_v100_retains_mixed_native_and_chinese_glyphs': bool(same_native and differing), 'current_original_restoration_sha256': sha(current['raw'])})
    save('mixed_font_diagnosis.json', reports)
    dump('原补丁混合字形诊断.json', reports, REPORT_DIR)
    record('已确认整份恢复v1.0.0会带入其混合字形：部分实际用字仍与零售原字库相同，其他字使用中文字体。开始按用户要求统一实际用字的字体，并保留原中文字体的生成参数。')
    print(json.dumps([{'font': row['font'], 'retail_identical': len(row['required_old_glyphs_identical_to_retail_font']), 'changed_from_retail': len(row['old_glyphs_changed_from_retail']), 'not_in_retail': len(row['old_glyphs_not_in_retail_mapping']), 'native_sample': ''.join(row['required_old_glyphs_identical_to_retail_font'][:60])} for row in reports], ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
