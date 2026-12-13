"""Isolated manual deployment check, durable report and corrected status."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *

def verify_manual_overlay(proof):
    fixture = TASK / 'manual_overlay_check'
    assert not fixture.exists() and fixture.resolve().is_relative_to(TASK.resolve())
    fixture.mkdir()
    current = fixture / 'installed'
    old_backup = fixture / 'prior_payload_backup'
    retained_new = fixture / 'new_payload_retained'
    with zipfile.ZipFile(TEXT_SOURCE) as old_zip, zipfile.ZipFile(OUT) as new_zip:
        old_manifest = json.loads(old_zip.read('PATCH_MANIFEST.json'))
        new_manifest = json.loads(new_zip.read('PATCH_MANIFEST.json'))
        assert {row['path'] for row in old_manifest['payloads']} == {row['path'] for row in new_manifest['payloads']}
        for row in old_manifest['payloads']:
            path = current / row['path']
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(old_zip.read(row['path']))
            assert sha(path.read_bytes()) == row['sha256']
        for row in new_manifest['payloads']:
            path, backup = (current / row['path'], old_backup / row['path'])
            assert path.resolve().is_relative_to(fixture.resolve()) and backup.resolve().is_relative_to(fixture.resolve())
            backup.parent.mkdir(parents=True, exist_ok=True)
            path.rename(backup)
            path.write_bytes(new_zip.read(row['path']))
            assert sha(path.read_bytes()) == row['sha256']
        for row in old_manifest['payloads']:
            path, backup, kept = (current / row['path'], old_backup / row['path'], retained_new / row['path'])
            assert all((value.resolve().is_relative_to(fixture.resolve()) for value in (path, backup, kept)))
            kept.parent.mkdir(parents=True, exist_ok=True)
            path.rename(kept)
            backup.rename(path)
            assert sha(path.read_bytes()) == row['sha256']
        for row in new_manifest['payloads']:
            assert sha((retained_new / row['path']).read_bytes()) == row['sha256']
    result = {'status': 'PASS', 'fixture': str(fixture), 'manual_overlay_and_restore_hashes_verified': True, 'runtime_files': 4, 'all_prior_and_new_payloads_retained': True, 'live_game_modified': False, 'runtime_tested': False, 'archive_sha256': proof['archive_sha256']}
    save('manual_overlay_verification.json', result)
    dump('隔离覆盖恢复核验.json', result, REPORT_DIR)
    record('在隔离副本中完成v1.1.2四文件覆盖与恢复，全部哈希通过，测试副本保留。')
    return result

def main():
    proof = json.loads((TASK / 'final_zip_verification.json').read_text('utf-8'))
    assert proof['status'] == 'PASS' and proof['archive_sha256'] == sha(OUT.read_bytes())
    overlay = verify_manual_overlay(proof)
    required = json.loads((TASK / 'required_characters.json').read_text('utf-8'))
    fonts = json.loads((TASK / 'sparse_font_preservation.json').read_text('utf-8'))
    summary = json.loads((TASK / 'planner_summary.json').read_text('utf-8'))
    font_rows = '\n'.join((f"| {row['file']} | {row['original_glyphs_preserved']:,} | {len(row['missing_only_added'])} | `{row['output_sha256']}` |" for row in fonts['fonts']))
    text = f"{_ptp_config.value('text_data_68024d79ca')}{FONT_SOURCE.name}{_ptp_config.value('text_data_414b279416')}{font_rows}\n\n缺字源为 `{fonts['source_outline']}`，SHA-256 为 `{fonts['source_outline_sha256']}`。正文 4 个新增字为“删、妩、擎、邮”。三套字库分别检查本次所需的 {len(required):,}{_ptp_config.value('text_data_e9c2e0ef1c')}{TEXT_SOURCE.name}{_ptp_config.value('text_data_7b75e1d6cf')}{proof['maximums']['width']}，单字段最大 {proof['maximums']['field_bytes']}/319 UTF-8 字节，整页最大 {proof['maximums']['message_bytes']}{_ptp_config.value('text_data_59c26a44b1')}{OUT}`\n- 大小 {proof['archive_bytes']:,} 字节\n- SHA-256 `{proof['archive_sha256']}`\n- 原字体补丁 SHA-256 `{FONT_SOURCE_SHA}`\n- 译文基线补丁 SHA-256 `{TEXT_SOURCE_SHA}`\n- Title ID `{TITLE}`\n- Build ID `{BUILD}`\n- 活动工作目录 `{TASK}`\n- 本报告及耐久证据目录 `{REPORT_DIR}`\n\n按包内使用说明安装四个白名单文件。本版包含全部既有补丁内容。旧 ZIP、原始资料、译库、字体、工作目录和测试副本均保留。\n"
    report_path = REPORT_DIR / '交付报告_v1.1.2.md'
    report_path.write_text(text, encoding='utf-8')
    for name in ('sparse_font_preservation.json', 'context_decisions.json', 'required_characters.json', 'ten_glyph_preservation_proof.json', 'native_font_readback.json'):
        (REPORT_DIR / name).write_bytes((TASK / name).read_bytes())
    OUT.with_suffix('.sha256').write_text(proof['archive_sha256'] + '  ' + OUT.name + '\n', encoding='utf-8')
    OUT.with_suffix('.静态核验.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    old_status_path = WRAP / 'release_final.json'
    old_status_raw = old_status_path.read_bytes()
    old_status = json.loads(old_status_raw)
    archived_status = REPORT_DIR / 'v1.1.1旧交付状态_字体基线有误.json'
    assert not archived_status.exists()
    archived_status.write_bytes(old_status_raw)
    old_status.update(status='superseded-after-user-font-source-correction', font_requirement_status='rejected-v1.1.0-was-not-the-user-original-font-baseline', corrected_by=str(OUT), corrected_report=str(report_path))
    old_status_path.write_text(json.dumps(old_status, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    old_report = WRAP.parent / '解析报告/忍び恋うつつ_NS_保留原补丁字体_补译软换行_20261206/交付报告_v1.1.1.md'
    if old_report.exists():
        original = old_report.read_text('utf-8')
        (REPORT_DIR / 'v1.1.1旧交付报告_字体纠正前.md').write_text(original, encoding='utf-8')
        notice = f'> 2026-12-06 用户已纠正字体来源。v1.1.1 使用的字体基线不符合用户指定的 v1.0.0 原补丁，字体验收结论失效。修正版为 `{OUT.name}`。以下原报告作为历史记录保留。\n\n'
        old_report.write_text(notice + original, encoding='utf-8')
    final = {'status': 'static-checks-complete-awaiting-acceptance', 'archive': str(OUT), 'bytes': proof['archive_bytes'], 'sha256': proof['archive_sha256'], 'font_source': str(FONT_SOURCE), 'font_source_sha256': FONT_SOURCE_SHA, 'original_glyphs_preserved': 45996, 'new_missing_glyphs': 868, 'layout_changed_variants': 2982, 'report': str(report_path), 'preview': str(REPORT_DIR / '原补丁与修正版_三套字库十字对照.png'), 'runtime_tested': False, 'cleanup_performed': False}
    save('release_final.json', final)
    candidate = json.loads((TASK / 'packaged_candidate.json').read_text('utf-8'))
    candidate.update(independent_verification_pending=False, static_verification_status='PASS')
    save('packaged_candidate.json', candidate)
    record(f"v1.1.2字体来源纠正和交付完成：45,996个原v1.0.0字形全部保留，补齐868个缺字映射，2,982个分支按原字距复排；成品{proof['archive_bytes']}字节，SHA-256 {proof['archive_sha256']}。静态检查和隔离覆盖恢复通过，待实际画面验收。")
    print(json.dumps(final, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
