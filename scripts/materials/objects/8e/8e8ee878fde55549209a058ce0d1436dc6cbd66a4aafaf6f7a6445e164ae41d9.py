"""Finalize user acceptance after archived evidence and recoverable cleanup pass."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_572209b4cf as _ptp_config
from closeout_common import *

def main():
    receipt = load(CLOSEOUT / '回收站清理回执.json')
    assert receipt['status'] == 'OS_RECYCLE_VERIFIED'
    assert receipt['permanent_delete_used'] is False
    assert protected_state() == load(CLOSEOUT / '保留对象_清理前.json')
    assert not any((path.exists() for path in TARGETS))
    validation = load(CLOSEOUT / '归档验证.json')
    assert validation['status'] == 'PASS'
    release = load(REPORT / '成品交付.json')
    installed = load(REPORT / 'Eden安装记录.json')
    release.update(user_release_acceptance='accepted', cleanup_performed=True, user_acceptance_record=str(CLOSEOUT / '用户验收.json'), archive_case=str(CASE), cleanup_receipt=str(CLOSEOUT / '回收站清理回执.json'), runtime_tested=False)
    save(REPORT / '成品交付.json', release)
    task_state = {'status': 'USER_ACCEPTED_ARCHIVED_AND_RECYCLED', 'recorded_at': now(), 'accepted_patch': release['release'], 'sha256': release['sha256'], 'eden_mod_directory': installed['mod_directory'], 'user_accepted': True, 'user_acceptance_message': '已验收', 'agent_runtime_tested': False, 'cleanup_performed': True, 'skill_case': str(CASE), 'durable_evidence_index': str(CASE / 'durable-evidence-index.json'), 'cleanup_receipt': str(CLOSEOUT / '回收站清理回执.json'), 'pending': None}
    save(REPORT / '任务状态.json', task_state)
    with (REPORT / '成品交付.md').open('a', encoding='utf-8') as stream:
        stream.write(f"\n## 用户验收、技能归档与清理补记\n\n{now()}{_ptp_config.value('text_data_2f52430aca')}{CASE}`；完整台账及原始资源缓存保存于`{CLOSEOUT}{_ptp_config.value('text_data_db30b07136')}")
    updates = [SKILL / 'SKILL.md', SKILL / 'references/reusable-assets.md', SKILL / 'references/takuyo-scr2-patch-workflow.md', SKILL / 'references/takuyo-scr2-baseline-refresh.md', SKILL / 'references/cases/tsukikage-moratorium-ns-20261206.md']
    save(CLOSEOUT / '技能更新文件.json', {'files': [{'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)} for path in updates]})
    paths = '\n'.join(('- `' + str(path) + '`' for path in TARGETS))
    text = f"# 《月影の鎖 -狂爛モラトリアム-》验收归档与清理完成\n\n完成时间：{now()}\n\n用户已验收v1.0.1及其Eden安装。代理未启动游戏或模拟器，`runtime_tested: false`保留。\n\n## 成品与现装补丁\n\n- 成品ZIP：`{release['release']}`\n- 大小：{release['bytes']:,}字节。\n- SHA-256：`{release['sha256']}`。\n- Eden安装：`{installed['mod_directory']}{_ptp_config.value('text_data_900ee36c89')}{paths}\n\n共{receipt['totals']['files']:,}个文件、{receipt['totals']['directories']:,}个子目录，\n{receipt['totals']['bytes']:,}字节（{receipt['totals']['bytes'] / 1024 ** 2:.2f}{_ptp_config.value('text_data_4a76557918')}"
    (CLOSEOUT / '归档清理完成报告.md').write_text(text, encoding='utf-8')
    for source in sorted(CLOSEOUT.iterdir()):
        if source.is_file() and source.suffix in ('.py', '.json', '.gz'):
            destination = CASE / 'closeout' / source.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read_bytes())
            assert sha(destination) == sha(source)
    destination = CASE / 'closeout/归档清理完成报告.md'
    destination.write_bytes((CLOSEOUT / '归档清理完成报告.md').read_bytes())
    state = protected_state()
    assert state == load(CLOSEOUT / '保留对象_清理前.json')
    save(CLOSEOUT / '保留对象_清理后.json', state)
    save(CASE / 'closeout/保留对象_清理后.json', state)
    manifest = case_manifest()
    summary = {'status': 'USER_ACCEPTED_ARCHIVED_AND_RECYCLED', 'completed_at': now(), 'skill_case': str(CASE), 'case_files': manifest['file_count'], 'case_bytes': manifest['bytes'], 'case_manifest_sha256': sha(CASE / 'case-evidence-manifest.json'), 'recycle_totals': receipt['totals'], 'accepted_patch_sha256': release['sha256'], 'accepted_patch_and_installed_mod_unchanged': True, 'runtime_tested_by_agent': False, 'user_accepted': True}
    save(CLOSEOUT / '最终归档清理核验.json', summary)
    progress(f"验收归档和回收站清理全部完成：技能案例{manifest['file_count']}个文件，2个临时目录共{receipt['totals']['files']}个文件已回收且逐项核验；成品ZIP和Eden现装补丁哈希不变。")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
