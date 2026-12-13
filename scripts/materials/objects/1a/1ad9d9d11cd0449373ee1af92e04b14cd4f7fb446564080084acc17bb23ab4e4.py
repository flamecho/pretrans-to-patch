"""Publish human-readable acceptance evidence only after final ZIP readback PASS."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_11c317c3c7 as _ptp_config
import hashlib
from pathlib import Path
import shutil
from audit_final_layout import WORK, REPORT, read_json, save
from freeze_reviewed_layout import progress
from package_release import RELEASE, BASELINE, FONT_DIR
from cpk_stream_repack import file_sha

def main():
    verification = read_json(REPORT / '最终交付独立核验.json')
    assert verification['status'] == 'PASS' and verification['runtime_tested'] is False
    identity = read_json(WORK / 'final/release_identity.json')
    assert file_sha(RELEASE) == identity['sha256']
    assert file_sha(BASELINE) == '73507697f35121223cffd0083e7b5f1cbad6194da4aa809ffdc25555327a93fe'
    resource = read_json(REPORT / '交付包资源独立排版核验.json')
    counts = resource['counts']
    fonts = read_json(WORK / 'final/font_report.json')
    notes = f"{_ptp_config.value('text_data_a20ea55d16')}{RELEASE}\n- 大小：{identity['bytes']} 字节（{identity['bytes'] / (1024 * 1024):.2f} MiB）。\n- SHA-256：{identity['sha256']}{_ptp_config.value('text_data_5745f91e41')}{resource['collected_final_required_characters']}字符在三套字库中均通过UTF-8解码、原生索引查找与非空笔画检查。未使用的其他语种字形有保留原版的情形，不能声称原30k所有多语言字形均改为寒蝉。\n\n字体缓存：{FONT_DIR}。版本v3.200，SIL OFL1.1；Regular与Bold文件、来源及许可均保留。系统只封入寒蝉全圆方案。\n\n## 排版及结构\n\n- 全量检查{counts['checked_message_groups']}{_ptp_config.value('text_data_369a8304d8')}"
    durable = REPORT / '最终交付报告_v1.0.1.md'
    durable.write_text(notes, 'utf-8')
    output_report = RELEASE.with_name(RELEASE.stem + '_交付核验.md')
    with output_report.open('x', encoding='utf-8') as stream:
        stream.write(notes)
    checksum = RELEASE.with_name(RELEASE.name + '.sha256')
    with checksum.open('x', encoding='utf-8') as stream:
        stream.write(f"{identity['sha256']}  {RELEASE.name}\n")
    for source, name in [(WORK / 'final/native_supplements.json', '原生补译与来源.json'), (WORK / 'final/native_font_verification.json', '制库阶段原生字体核验.json'), (WORK / 'final/script_rewrite_manifest.json', '正文回写精确清单.json'), (WORK / 'final/table_layout_edits.json', '固定表软行修改清单.json')]:
        shutil.copy2(source, REPORT / name)
    snapshot = REPORT / '本作工具快照'
    snapshot.mkdir(exist_ok=False)
    paths = ['page_inventory.py', 'plan_layout.py', 'freeze_reviewed_layout.py', 'build_final_scripts.py', 'reflow_tables.py', 'finish_font_native.py', 'audit_final_layout.py', 'prepare_release_cpk.py', 'package_release.py', 'verify_release.py', 'verify_fonts_native.py', 'verify_geometry.py', 'verify_specials.py', 'native_supplements.py', 'build_fonts.py', 'make_font_preview.py', 'make_system_round_preview.py', 'finalize_delivery.py']
    for name in paths:
        shutil.copy2(WORK / name, snapshot / name)
    save(snapshot / '文件哈希.json', {name: file_sha(snapshot / name) for name in paths})
    save(REPORT / '交付文件清单.json', {**identity, 'report': str(output_report), 'checksum': str(checksum), 'runtime_tested': False, 'old_release_preserved': True, 'temporary_workspace_retained_pending_acceptance': True})
    progress('v1.0.1已完成独立封包核验并交付NS目录；正文/系统均为获批寒蝉全圆方案。旧成品、原始游戏、译库及待验收工作区保留，未启动游戏。')
    print(durable)
    print(output_report)
    print(checksum)
if __name__ == '__main__':
    main()
