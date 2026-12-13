"""Freeze exactly two accepted Hoshioji workspaces after verified archival."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import gzip
import json
import os
from closeout_common import CASE, CLOSE, PROJECTS, ROOT, SKILL, identity, now, progress, save, sha

def main():
    validation = json.loads((CLOSE / 'archive-and-skill-validation.json').read_text('utf-8'))
    assert validation['status'] == 'PASS'
    preserved = json.loads((CLOSE / 'preserved_inputs_and_fonts.json').read_text('utf-8'))
    for row in preserved['inputs'] + preserved['shared_font_files'] + preserved['title_configs']:
        assert identity(row['path'])['sha256'] == row['sha256'], row['path']
    misc = []
    eden = Path(_ptp_config.value('input_d7fe049671'))
    global_config = eden / 'config/qt-config.ini'
    if global_config.is_file():
        misc.append(identity(global_config))
    backups = eden / '_patch_backups'
    if backups.is_dir():
        for directory in backups.iterdir():
            if directory.is_dir() and directory.name.startswith(('Hoshioji_Seigan', 'Hoshioji_Seisai')):
                misc.extend((identity(p) for p in directory.rglob('*') if p.is_file()))
    save(CLOSE / 'preserved_eden_configs_and_backups.json', {'checked_at': now(), 'files': misc})
    targets, files = ([], [])
    for project in PROJECTS:
        target = Path(project['work'])
        assert target.parent == ROOT
        assert target.name == f"{_ptp_config.value('input_98302bebce')}{project['key']}_revision_20261207"
        assert target.resolve() == target
        for ancestor in [target] + list(target.parents):
            assert not ancestor.is_symlink() and (not ancestor.is_junction()), ancestor
        count, size = (0, 0)
        for directory, subdirs, filenames in os.walk(target, followlinks=False):
            for name in subdirs + filenames:
                path = Path(directory) / name
                assert not path.is_symlink() and (not path.is_junction()), path
                assert not path.stat().st_file_attributes & 1024, path
            for name in filenames:
                path = Path(directory) / name
                assert path.stat().st_nlink == 1, path
                row = {'target': str(target), 'relative': path.relative_to(target).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)}
                files.append(row)
                count += 1
                size += row['bytes']
        assert count == project['total_work_files'] and size == project['total_work_bytes'], 'Work inventory changed; reclassify first'
        targets.append({'path': str(target), 'files': count, 'bytes': size, 'scope': 'Disposable working copies: duplicated source packages/DB/base-patch extractions, raw caches, previews, intermediate text/fonts, native dumps, staging, scratch overlay/restore and rejected candidates; reusable code/evidence already archived.'})
    listing = CLOSE / 'recycle-file-list.jsonl.gz'
    assert not listing.exists(), 'Inspect existing cleanup inventory before retry'
    with listing.open('xb') as stream:
        with gzip.GzipFile(filename='', fileobj=stream, mode='wb', mtime=0) as output:
            for row in files:
                output.write((json.dumps(row, ensure_ascii=False) + '\n').encode('utf-8'))
    plan = {'prepared_at': now(), 'user_authorized': True, 'archive_verified': True, 'authorization': '用户已验收两部，明确要求归档后将临时文件移入回收站，不永久删除，不回滚/覆盖/还原成品。', 'targets': targets, 'total_files': len(files), 'total_bytes': sum((r['bytes'] for r in files)), 'archive_manifest': identity(CASE / 'archive-manifest.json'), 'validation': identity(CLOSE / 'archive-and-skill-validation.json'), 'per_file_inventory': identity(listing), 'preserved_inputs': identity(CLOSE / 'preserved_inputs_and_fonts.json'), 'preserved_configs_and_backups': identity(CLOSE / 'preserved_eden_configs_and_backups.json'), 'recycler_source': identity(SKILL / 'scripts/recycle_only_native.cs'), 'permanent_delete_allowed': False, 'empty_recycle_bin_allowed': False, 'accepted_products_and_live_installations_outside_cleanup_scope': True}
    save(CLOSE / 'recycle-plan.json', plan)
    for project in PROJECTS:
        report = Path(project['report'])
        lines = ['# 验收归档索引', '', f'记录时间：{now()}', '', '两部成品均已获用户验收。代理未新增运行测试，runtime_tested:false。', '', f"- 最终ZIP：`{project['release']}`", f"- SHA-256：`{project['release_sha256']}`", f"- 历史工作目录：`{project['work']}`；已授权归档后移入回收站。", f'- 脚本/许可/精简证据：`{CASE}`。历史脚本不可原地运行，先按新项目适配路径和版本。', '- 完整补译、换行、显示记录和字形度量：`归档台账/索引.json`，逐项记录新位置与压缩/原文哈希。', f'- 本轮收尾与回收回执：`{CLOSE}`。回收完成以最终归档清理核验和回执为准。', '- 原始游戏包已由用户移到“做完了”，4包哈希符合原始记录；不还原到旧目录。', '- 最终ZIP、旧ZIP、已装Eden模组、配置/恢复备份、原始译库、共享字体/许可及受保护提取资料均保留。', '', '旧交付报告中的“待验收/尚未清理”和工作路径属于历史阶段；当前验收与清理状态以本索引及收尾记录为准。', '']
        (report / '验收归档索引.md').write_text('\n'.join(lines), encoding='utf-8')
        state = json.loads((report / '当前阶段.json').read_text('utf-8-sig'))
        state.update({'updated_at': now(), 'phase': 'accepted_archive_verified_cleanup_ready', 'cleanup_status': 'ready_recycle_only', 'durable_ledger_index': str(report / '归档台账/索引.json'), 'skill_case_archive': str(CASE), 'closeout_report_directory': str(CLOSE), 'current_original_input_directory': str(Path(_ptp_config.value('input_57e4b8e801')) / f"[NS-JP]恋してしまった星の王子 ～{project['edition']}～")})
        save(report / '当前阶段.json', state)
    progress(f"回收前白名单已冻结：仅两部专属工作目录，共{len(files)}文件/{plan['total_bytes']}字节；原始包、译库、旧/新ZIP、共享字体、Eden配置和备份仍哈希一致。全部来源和台账可从新路径读取。")
    print(json.dumps({'targets': targets, 'files': len(files), 'bytes': plan['total_bytes']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
