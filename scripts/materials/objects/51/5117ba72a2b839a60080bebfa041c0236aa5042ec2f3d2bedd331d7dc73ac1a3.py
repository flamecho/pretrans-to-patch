"""Persist this completed preview phase and its outstanding approval gate."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import datetime
import hashlib
import json
import shutil
from pathlib import Path
from native_font import NativeFont, WORK
from make_font_preview import SAMPLE, TEN
REPORT = Path(_ptp_config.value('input_6c2150d3b2'))
PREVIEW = WORK / 'preview/font_v1'

def main():
    timestamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
    audit = json.loads((PREVIEW / '字体预览核验.json').read_text(encoding='utf-8'))
    original_path = WORK / 'original/effective/members/font.nxonnx32.jaJP.bea/font/main.bffnt'
    original = NativeFont(original_path.read_bytes())
    assert hashlib.sha256(original.data).hexdigest() == '0913f0ac02087c8e0a7d8483ba6a393a9292ad0d9092e9e6608d94677c7f0e72'
    ascii_checks = {}
    for label in ('A', 'B'):
        f = NativeFont((PREVIEW / f'candidate_{label}_sample_only.bffnt').read_bytes())
        assert len(TEN) == 10 and f.cmap == original.cmap
        checked = 0
        for c in SAMPLE:
            index = f.cmap[c]
            box = f.glyph(c).getbbox()
            assert box and box[2] <= f.metrics[index][1]
            if c.isascii():
                assert f.glyph(c).tobytes() == original.glyph(c).tobytes()
                assert f.metrics[index] == original.metrics[index]
                checked += 1
        ascii_checks[label] = {'checked': checked, 'mismatched_glyphs_or_metrics': 0, 'all_sample_ink_fits_native_glyph_width': True}
    audit['final_phase_readback'] = ascii_checks
    (PREVIEW / '字体预览核验.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    REPORT.mkdir(parents=True, exist_ok=True)
    copies = []
    for name in ('十字字体对比.png', '姓名标点数字检查.png', '字体预览核验.json'):
        target = REPORT / '字体预览' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PREVIEW / name, target)
        assert target.read_bytes() == (PREVIEW / name).read_bytes()
        copies.append({'path': str(target), 'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    for path in (WORK / 'intake/project.json', REPORT / '项目状态.json'):
        state = json.loads(path.read_text(encoding='utf-8'))
        state.update({'last_update': timestamp, 'stage': 'font_preview_awaiting_user_approval', 'font_preview_approved': False, 'patch_produced': False, 'runtime_tested': False, 'preview_files': copies, 'recommended_font_candidate': 'A', 'narrative_extracted_rows': 57010, 'included_scripts': 262, 'included_dlc_scripts': 12, 'donor_candidate_matches': {'exact': 56985, 'whitespace_normalized': 25, 'context_review_completed': False}, 'font_candidate_chars_checked_after_explicit_corruption_fix': 3402, 'source_font_missing_current_candidates': 0, 'source_font_original_7111_mappings_missing': 0, 'pending': ['User approval of A/B native ten-character preview', 'Full context review of donor candidates', 'Translate all visible menus/system/default-name/nameplate fields', 'Resolve the BGM table encoding and actual consumer', 'Trace runtime font/layout overrides and prove maximum native widths', 'Full approved-font bake and final glyph audit', 'Semantic soft wrapping with exact flattened-text/control/page proof', 'Native Atmosphere patch build and independent release readback']})
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = f"# 今宵 綺龍・千影・雪之丞 NS：字体预览阶段\n\n更新时间：{timestamp}{_ptp_config.value('input_554946219a')}{TEN}{_ptp_config.value('input_37ab6d749e')}"
    (REPORT / '字体预览阶段报告.md').write_text(report, encoding='utf-8')
    progress = f"\n- {timestamp}{_ptp_config.value('text_data_c95a8b5a5c')}"
    with Path(_ptp_config.value('input_6263be7d4f')).open('a', encoding='utf-8') as stream:
        stream.write(progress)
    print(json.dumps({'state': 'awaiting_font_preview_approval', 'report': str(REPORT / '字体预览阶段报告.md'), 'files': copies, 'retained_ascii_checks': ascii_checks, 'patch_produced': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
