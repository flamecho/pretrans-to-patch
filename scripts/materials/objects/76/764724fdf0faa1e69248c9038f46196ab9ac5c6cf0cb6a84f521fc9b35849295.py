"""Persist delivery evidence only after both final-archive verifiers pass."""
import _ptp_source_config_895dfa7731 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import collections
import hashlib
import json
import shutil
from audit_surfaces import progress
from build_revision import WORK, STAGE, ZIP, TITLE, VERSION
REPORT = WORK.parent / '解析报告/悪役令嬢_NS_补译字体排版_20261205'

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def main():
    verified = load(WORK / 'final_zip_verification.json')
    generic = load(WORK / 'generic_zip_verification.json')
    manifest = load(STAGE / 'patch-manifest.json')
    native = load(WORK / 'native_surface_disposition.json')
    assert verified['pass'] and verified['archive'] == str(ZIP)
    assert verified['patch_version'] == VERSION == '0.2.1'
    assert generic['status'] == 'PASS' and generic['archive'] == str(ZIP)
    assert ZIP.stat().st_size == verified['archive_bytes']
    assert not verified['runtime_tested'] and manifest['native_literal_updates'] == 88
    assert all((not row['missing'] for row in verified['checks']['glyph_coverage'].values()))
    assert not any((row['disposition'] == 'unresolved' for row in native['rows']))
    REPORT.mkdir(parents=True, exist_ok=True)
    stage_report = REPORT / '阶段报告.md'
    history = REPORT / '阶段报告_字体预览历史.md'
    if stage_report.exists() and (not history.exists()):
        shutil.copyfile(stage_report, history)
    evidence = ['source_identity.json', 'extracted_members.json', 'strict_csr_summary.json', 'strict_intake_summary.json', 'font_inventory.json', 'font_sources.json', 'font_approval.json', 'frozen_text_hashes.json', 'translation_supplements.json', 'translation_proofreading.json', 'layout_summary.json', 'layout_review_record.json', 'native_surface_disposition.json', 'revision_v0.2.1_changes.json', 'build_summary.json', 'final_zip_verification.json', 'generic_zip_verification.json']
    for filename in evidence:
        shutil.copyfile(WORK / filename, REPORT / filename)
    for filename in ('patch-manifest.json', 'verification.json', 'SHA256SUMS.txt', '使用说明.md'):
        shutil.copyfile(STAGE / filename, REPORT / filename)
    for preview in (WORK / 'font_previews').glob('*.png'):
        destination = REPORT / preview.name
        if destination.exists():
            assert destination.read_bytes() == preview.read_bytes()
        else:
            shutil.copyfile(preview, destination)
    summary = {'game': manifest['game'], 'platform': 'Nintendo Switch', 'patch_version': VERSION, 'status': 'delivered_static_verified_waiting_user_acceptance', 'archive': str(ZIP), 'archive_bytes': verified['archive_bytes'], 'archive_sha256': verified['archive_sha256'], 'title_id': TITLE, 'build_id': manifest['build_id'], 'source_game_version': 'Japanese base v1.0.0', 'story_records': 9806, 'table_records': manifest['tables'], 'prefab_strings': 39, 'native_literals': 88, 'font_objects': 44, 'glyph_coverage': verified['checks']['glyph_coverage'], 'runtime_tested': False, 'workspace': str(WORK), 'workspace_preserved': True, 'source_and_donor_preserved': True, 'old_releases_preserved': True, 'cleanup_performed': False, 'durable_report': str(REPORT / '交付报告.md'), 'completed_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')}
    (REPORT / '交付清单.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    review_counts = dict(collections.Counter((row['disposition'] for row in native['rows'])))
    body = f"# 《悪役令嬢は隣国の王太子に溺愛される》NS 简体中文补丁 v{VERSION}\n\n日期：2026年12月5日。制作及最终ZIP静态回读已完成，等待用户游戏内验收。`runtime_tested: false`。\n\n## 成品与兼容范围\n\n- 补丁：`{ZIP}`\n- 文件大小：{verified['archive_bytes']:,} 字节（{verified['archive_bytes'] / 1024 ** 2:.2f} MiB）。\n- SHA-256：`{verified['archive_sha256']}`。\n- 平台：Nintendo Switch，Atmosphère LayeredFS。\n- 对应输入：日版基础游戏v1.0.0，Title ID `{TITLE}`，Build ID `{manifest['build_id']}{_ptp_config.value('text_data_bf2621af35')}{review_counts}{_ptp_config.value('input_7a417ca34c')}{WORK}{_ptp_config.value('text_data_ae7412c8bd')}"
    (REPORT / '交付报告.md').write_text(body, encoding='utf-8')
    stage_report.write_text(f"# 悪役令嬢 NS 补译/字体/排版：最终交付阶段\n\nv{VERSION}已制作，最终压缩包静态核验通过，等待用户游戏内验收。`runtime_tested: false`。\n\n成品：`{ZIP}`\n\nSHA-256：`{verified['archive_sha256']}{_ptp_config.value('text_data_d3a05e6857')}", encoding='utf-8')
    progress(f"交付完成：v{VERSION}{_ptp_config.value('text_data_ef35a9e817')}{verified['archive_sha256']}；持久交付报告已保存。未运行游戏，等待用户验收；保留所有原件、旧成品及临时工作目录，未清理。")
    shutil.copyfile(WORK / 'progress.md', REPORT / '进度记录.md')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
