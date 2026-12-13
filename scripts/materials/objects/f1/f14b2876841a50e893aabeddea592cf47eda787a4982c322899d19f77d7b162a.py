"""Persist the actual preview gate without presenting it as a finished patch."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime
import hashlib
import json
from resume_intake import WORK, REPORT, save, progress

def main():
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    summary = json.loads((REPORT / 'intake-summary.json').read_text(encoding='utf-8'))
    preview = json.loads((REPORT / '字体预览/font-preview-evidence.json').read_text(encoding='utf-8'))
    image = Path(preview['preview_image'])
    assert image.is_file()
    consumers = {'body_parameters': {'x_inset': 38, 'y_inset': 39, 'font_size': 14, 'columns': 28, 'line_spacing': 4, 'wind_address_range': '0x123D4..0x12404', 'measurement': 'MIPS instructions; not runtime display'}, 'font_lookup': {'wind_address': '0x3EC68', 'key_semantics': 'signed lb for both CP932 bytes; (signed lead<<8)+signed trail'}, 'halfwidth_tables_segment0': {'keys': '0x8DB20', 'indices': '0x8DBA3', 'widths': '0x8DC2C', 'row_local_x': '0x8DCAE', 'count': 130, 'packing': '26 slots per row, variable widths; same bytes as Earth original, unique matches'}, 'text_metrics_function': '0x66454', 'main_draw_function': '0x3FFB4', 'evidence': str(REPORT / 'font-consumer-disassembly.txt'), 'runtime_tested': False, 'remaining': 'Native init/table-pointer cross-references, page vertical budget, all native prompt carriers and final resource index limits remain to be verified before release.'}
    save('font-consumer-evidence.json', consumers)
    status = {'updated': datetime.now().astimezone().isoformat(timespec='seconds'), 'game': "Solomon's Ring ～風の章～", 'platform': 'PSP', 'disc_id': intake['sfo']['DISC_ID'], 'source': intake['iso'], 'workspace': str(WORK), 'report_directory': str(REPORT), 'phase': 'awaiting_user_font_preview_approval', 'font_preview_approved': False, 'preview': {'path': str(image), 'sha256': hashlib.sha256(image.read_bytes()).hexdigest(), 'sample': preview['sample'], 'choices': [x['label'] for x in preview['candidates']], 'recommended': 'B: Source Han Sans SC Medium 500', 'checked_repertoire': preview['candidates'][0]['coverage_count'], 'missing': []}, 'translation_candidate_status': summary['statuses'], 'translation_frozen': False, 'release_built': False, 'release_path': None, 'planned_delivery_directory': _ptp_config.value('input_bc2901652a'), 'planned_iso_output_rule': "source.stem + '_简体中文.iso', beside source; refuse overwrite", 'runtime_tested': False, 'next_steps': ['Wait for approval of actual Wind font preview before full font/patch production', 'Trace all native display surfaces and dynamic-name substitution', 'Review donor candidates and supply shared/UI translations; freeze wording', 'Wrap by native metrics while preserving flattened wording and all tokens/page boundaries', 'Build native resource and internal-member delta patch; independent final-archive verification']}
    save('当前状态.json', status)
    report = f"# Solomon's Ring 风之章 PSP：字体预览待确认\n\n- 当前光盘：`{status['disc_id']}`；原始 ISO 只读，SHA256 `{intake['iso']['sha256']}{_ptp_config.value('text_data_2fe48124b9')}{preview['sample']}{_ptp_config.value('text_data_8ab4267968')}{status['preview']['checked_repertoire']}** 个字符，A/B 均无 cmap 缺字；补译定稿后必须重新检查，当前不能替代最终字库覆盖验收。\n\n- 预览：`{image}{_ptp_config.value('input_8290a03125')}{status['planned_delivery_directory']}{_ptp_config.value('text_data_93694d9a81')}"
    inventory = json.loads((REPORT / 'resource-inventory.json').read_text(encoding='utf-8'))
    checked = next((x[0] for x in inventory['signature_scores'] if x[2] == inventory['selector']))
    report = report.replace('3,168 个非空', f'{checked:,} 个非空')
    (REPORT / '阶段报告_字体待确认.md').write_text(report, encoding='utf-8')
    progress(f"字体预览已完成并独立回读：同字十字及标点/全半角基线样本，Regular/Medium 对{status['preview']['checked_repertoire']}个当前所需字符均无缺字；推荐B。等待用户明确确认字体，尚未生产全量字库或补丁。")
    print(json.dumps({'phase': status['phase'], 'preview': status['preview'], 'report': str(REPORT / '阶段报告_字体待确认.md')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
