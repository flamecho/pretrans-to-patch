from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import Counter
import json
from build_typography_v0_3_8 import FONT_AUDIT, PACKAGE, RELEASE, REPORTS, STAGE, file_sha, progress, read_json, write_json

def main() -> None:
    release = read_json(RELEASE)
    install = read_json(REPORTS / 'eden_install_2026-12-05_v0.3.8.json')
    generic = read_json(REPORTS / 'generic_zip_verification_2026-12-05_v0.3.8.json')
    plan = read_json(STAGE / 'soft_wrap_applied.json')
    fonts = read_json(FONT_AUDIT)
    if release['status'] != 'PASS' or generic['status'] != 'PASS' or install['status'] != 'INSTALLED_AND_HASH_VERIFIED':
        raise ValueError('Final acceptance or installation is incomplete')
    if file_sha(PACKAGE) != release['sha256'] or install['package_sha256'] != release['sha256']:
        raise ValueError('Final package identity differs')
    preview = REPORTS / 'punctuation_comparison_2026-12-05_v0.3.8.png'
    defects = {'date': '2026-12-05', 'baseline': 'v0.3.7', 'baseline_punctuation_and_layout_acceptance': 'Invalidated by user screenshots; retained as historical baseline only.', 'revision': 'v0.3.8', 'runtime_tested': False, 'items': [{'defect': 'Nameplate middle dot off centre', 'status': 'Static metric correction and ZIP readback passed; runtime pending.'}, {'defect': 'Flattened ideographic full stop', 'status': 'Sampled ink aspect calibrated to 1:1 in all 60 nonempty TMP faces; runtime pending.'}, {'defect': 'Em dash below Han ink centre', 'status': 'Common per-face Han ink centroid alignment and ZIP readback passed; runtime pending.'}, {'defect': 'NORMAL dialogue produces secondary automatic wraps at the 45pt audit size', 'status': '776 soft-wrap revisions parsed from final ZIP; full text and hard boundaries unchanged; runtime pending.'}, {'defect': 'Original extended ellipsis at EV27_01:5320', 'status': 'Known original-source exception, kept unchanged. Exceeds ordinary three-row budget; runtime behavior unverified.'}]}
    write_json(REPORTS / '缺陷修复台账_2026-12-05_v0.3.8.json', defects)
    rows = Counter((r['final_rows'] for r in plan['changed_records']))
    evidence = release['independent_package_readback']
    report = f"# 《sins of KALEIDO》v0.3.8 本轮交付与静态验收\n\n日期：2026-12-05（Asia/Shanghai）。本轮制作、包内独立回读与Eden安装完成；运行验收仍未完成。\n\n完整补丁：`{PACKAGE}`\n\n大小：{release['bytes']:,} 字节。\n\nSHA-256：`{release['sha256']}`\n\n## 本轮变更\n\n- 以已核对的v0.3.7完整包为基线，保留用户确认的1.16倍字形和Noto Sans SC字形风格。\n- 校正{fonts['font_faces_changed']}套非空TMP字库的{fonts['glyph_records_changed']}{_ptp_config.value('text_data_0fd0ed7c83')}{plan['counts']['normal_CMsg_reviewed']:,}条NORMAL对白，修订{len(plan['changed_records'])}条软换行（{rows[2]}条两行、{rows[3]}{_ptp_config.value('text_data_e85c756db7')}{evidence['font_resource_files_reparsed']}个字体资源重新解析，目标字段可逆向还原至基线原始字节，图集和无关对象未改变。\n- ZIP内{evidence['all_packaged_story_bundles_reparsed']}个剧情资源包完整对象树比对通过，{evidence['changed_CMsg_read_back']}条修订对白重新量宽且不超过普通三行预算。\n- 71个Addressables bundle的解压内容CRC、文件大小和catalog.hash通过。\n- 实际安装的{install['runtime_files_verified']}个运行文件再次逐项校验，与最终ZIP清单一致。\n\n## 安装与回退\n\n当前安装：`{install['installed_directory']}`。\n\n旧版备份：`{install['backup_root']}{_ptp_config.value('text_data_efb26d0e4e')}{RELEASE}`\n- 独立资源回读：`{REPORTS / 'independent_readback_2026-12-05_v0.3.8.json'}`\n- 字形度量：`{FONT_AUDIT}`\n- 换行计划：`{REPORTS / 'soft_wrap_final_plan_2026-12-05_v0.3.8.json'}`\n- 标点静态对照：`{preview}`（不是游戏截图）\n- 安装清单：`{REPORTS / 'eden_install_2026-12-05_v0.3.8.json'}`\n"
    target = REPORTS / '补丁验收_2026-12-05_v0.3.8.md'
    target.write_text(report, encoding='utf-8')
    delivery_report = PACKAGE.with_suffix('.说明.md')
    delivery_report.write_text(report, encoding='utf-8')
    PACKAGE.with_suffix('.zip.sha256.txt').write_text(f"{release['sha256']}  {PACKAGE.name}\n", encoding='utf-8')
    release['installation'] = install
    release['final_acceptance_report'] = str(target)
    release['delivery_report'] = str(delivery_report)
    release['static_preview'] = {'path': str(preview), 'sha256': file_sha(preview), 'runtime_screenshot': False}
    release['generic_zip_verification'] = generic
    write_json(RELEASE, release)
    progress('本轮完整补丁、静态验收和Eden安装完成；成品、说明、SHA-256及旧版备份均已保存。运行画面仍未实测，超长原版省略号例外已登记。', True)
    print(json.dumps({'package': str(PACKAGE), 'sha256': release['sha256'], 'bytes': release['bytes'], 'installed_directory': install['installed_directory'], 'acceptance_report': str(target), 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
