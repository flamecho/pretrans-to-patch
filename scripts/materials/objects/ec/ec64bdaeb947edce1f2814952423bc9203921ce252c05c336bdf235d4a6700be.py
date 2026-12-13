"""Read confirmed recycle receipts and finalize the accepted title handoff."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
import shutil
from archive_closeout import WORK, REPORT, CLOSEOUT, SKILL, CASE, sha_file, save, record

def main():
    receipt = json.loads((CLOSEOUT / 'cleanup-receipt.json').read_text('utf-8-sig'))
    assert receipt['status'] == 'RECYCLED_AND_VERIFIED' and (not WORK.exists())
    assert receipt['no_permanent_delete'] and receipt['preexisting_bin_payloads_preserved']
    cache = json.loads((CLOSEOUT / '临时字节码回收回执.json').read_text('utf-8-sig'))
    assert cache['status'] == 'RECYCLED_AND_VERIFIED'
    protected = json.loads((CLOSEOUT / 'protected-files.json').read_text('utf-8'))['files']
    for item in protected:
        assert sha_file(Path(item['path'])) == item['sha256']
    acceptance = json.loads((CLOSEOUT / '用户验收记录.json').read_text('utf-8'))
    for name in ['archive_closeout.py', 'finalize_archive.py', 'finish_closeout.py', 'recycle_workspace.ps1', 'recycle_only_native.cs', 'recycle_workspace_v2.ps1', '共享技能更新保留说明.json', 'recycle_template_cache.ps1', 'cleanup-receipt.json', '临时字节码回收回执.json']:
        source = CLOSEOUT / name
        assert source.exists()
        target = CASE / 'closeout' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert sha_file(source) == sha_file(target)
        else:
            shutil.copy2(source, target)
    templates = [{'path': str(p), 'sha256': sha_file(p)} for p in sorted((SKILL / 'assets/psp-iso-patcher-template').iterdir()) if p.is_file()]
    total_files = receipt['files'] + sum((r['files'] for r in cache['items']))
    total_bytes = receipt['bytes'] + sum((r['bytes'] for r in cache['items']))
    final = {'status': 'USER_ACCEPTED_ARCHIVED_AND_RECYCLED', 'accepted_release': acceptance['release'], 'user_accepted': True, 'accepted_at': '2026-12-07', 'runtime_tested': False, 'psp_template_required_for_subsequent_psp_iso_patches': True, 'template_directory': str(SKILL / 'assets/psp-iso-patcher-template'), 'template_files': templates, 'case_directory': str(CASE), 'project_recovery_archive': str(CLOSEOUT / '本作可复现源码与冻结资料.zip'), 'recycled_files': total_files, 'recycled_bytes': total_bytes, 'main_recycle_receipt': receipt, 'cache_recycle_receipt': cache, 'accepted_release_old_releases_sources_fonts_preserved': True, 'permanent_deletion_performed': False}
    save(CLOSEOUT / '最终验收归档与清理报告.json', final)
    save(CASE / 'closeout/最终验收归档与清理报告.json', final)
    release = acceptance['release']
    note = f"# STARDUST LOVERS PSP 验收归档与清理（2026-12-07）\n\n用户已验收v0.1.3。补丁：`{release['path']}`，{release['size']:,}字节，SHA256 `{release['sha256']}`。\n\n## 技能更新\n\n固定PSP工具模板：`{SKILL / 'assets/psp-iso-patcher-template'}{_ptp_config.value('text_data_b890277bb4')}{CASE}`。完整冻结文本、映射、原生分析、最终变更资源和工具源码保存在`{CLOSEOUT / '本作可复现源码与冻结资料.zip'}`，330项均经重开核对。完整SDK及许可保留于共享tools目录，字体及来源许可保留共享fonts目录。\n\n## 已实际移入回收站\n\n本作临时工作区`{WORK}`：{receipt['files']:,}文件、{receipt['directories']:,}目录、{receipt['bytes']:,}{_ptp_config.value('text_data_d0f35ae531')}{total_files:,}文件、{total_bytes:,}{_ptp_config.value('text_data_a2d69490ec')}"
    (CLOSEOUT / '验收归档与清理说明.md').write_text(note, 'utf-8')
    status = f"# PSP《スカーレッドライダーゼクス STARDUST LOVERS》汉化阶段状态\n\n状态：`USER_ACCEPTED_V013_ARCHIVED_AND_RECYCLED_20261207`。用户2026-12-07已验收。`user_accepted:true`，代理未运行游戏，`runtime_tested:false`。\n\n保留补丁：`{release['path']}`\n\n大小：{release['size']:,}字节。\n\nSHA256：`{release['sha256']}{_ptp_config.value('text_data_8fff45e4c9')}{total_files:,}文件/{total_bytes:,}{_ptp_config.value('text_data_0dd8640080')}"
    (REPORT / '阶段状态.md').write_text(status, 'utf-8')
    record(f'验收归档与清理全部完成：v0.1.3成品SHA保持，5脚本PSP固定模板/通用经验和独立本作案例已入技能；已验证回收{total_files}文件/{total_bytes}字节，无永久删除，原始输入与四版成品保持。')
    (CLOSEOUT / '停止进度记录.flag').write_text('completed\n', 'utf-8')
    print(json.dumps({'status': final['status'], 'files_recycled': total_files, 'bytes_recycled': total_bytes, 'accepted_release': release['path'], 'template': final['template_directory']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
