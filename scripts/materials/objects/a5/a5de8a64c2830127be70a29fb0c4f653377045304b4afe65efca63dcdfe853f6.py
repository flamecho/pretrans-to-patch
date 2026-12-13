"""Publish durable evidence only after all packaged-byte checks pass."""
import _ptp_source_config_2acd589aad as _ptp_config
from job import *

def main():
    report = json.loads((TASK / 'final_zip_verification.json').read_text('utf-8'))
    overlay = json.loads((TASK / 'manual_overlay_verification.json').read_text('utf-8'))
    terms = json.loads((TASK / 'post_override_term_audit.json').read_text('utf-8'))
    assert report['status'] == overlay['status'] == 'PASS'
    assert report['manifest_contains_final_independent_layout_counts'] is True
    assert not terms['term_and_dependency_issues']
    assert report['archive_sha256'] == overlay['archive_sha256'] == sha(OUT.read_bytes())
    maxima, counts = (report['maximums'], report['counts'])
    stats_text = '\n'.join((f'- {key}：{value}' for key, value in counts.items()))
    text = f"{_ptp_config.value('text_data_1aa787cbd8')}{OUT}`\n- 文件大小：{report['archive_bytes']:,} 字节\n- SHA-256：`{report['archive_sha256']}`\n- Title ID：0100C1E0102B8000\n- 完整 Build ID：0706A033BC488BA23D1AB843365039AC6B9E6BBB000000000000000000000000\n- 基线：`{BASELINE}`\n- 基线 SHA-256：`{BASELINE_SHA}{_ptp_config.value('text_data_bc773c54ac')}{counts['new_breaks']} 处、移除旧软断点 {counts['removed_breaks']}{_ptp_config.value('text_data_1f66618c74')}{maxima['rows']} 行，最大测量行宽 {maxima['line_width']}，在沿用的 872 候选参考宽度内。默认姓名与每部分五字姓名压力展开均检查，最大单字段 {maxima['field_bytes']}/319 UTF-8 字节、整页 {maxima['message_bytes']}{_ptp_config.value('text_data_6c1eed0804')}{stats_text}{_ptp_config.value('text_data_461fa227d8')}{TASK}`\n- 耐久报告目录：`{REPORT_DIR}{_ptp_config.value('text_data_35248da7e1')}"
    delivery_report = REPORT_DIR / '交付报告_v1.1.1.md'
    delivery_report.write_text(text, encoding='utf-8')
    OUT.with_suffix('.sha256').write_text(report['archive_sha256'] + '  ' + OUT.name + '\n', encoding='utf-8')
    verification_path = OUT.with_suffix('.静态核验.json')
    verification_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    final = {'status': 'static-checks-complete-awaiting-acceptance', 'archive': str(OUT), 'bytes': report['archive_bytes'], 'sha256': report['archive_sha256'], 'report': str(delivery_report), 'verification': str(verification_path), 'font_changes': 0, 'layout_changed_variants': 300, 'new_supplement_occurrences': 4, 'runtime_tested': False, 'cleanup_performed': False}
    save('release_final.json', final)
    candidate = json.loads((TASK / 'packaged_candidate.json').read_text('utf-8'))
    candidate['independent_verification_pending'] = False
    candidate['static_verification_status'] = 'PASS'
    save('packaged_candidate.json', candidate)
    record(f"本轮补译与软换行修订制作完成：v1.1.1新成品{report['archive_bytes']}字节，SHA-256 {report['archive_sha256']}；独立静态检查与隔离覆盖恢复通过，字体保持，未启动游戏，待用户验收，全部工作资料保留。")
    print(json.dumps(final, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
