"""Read Recycle Bin receipts/payloads and preserved products before final records."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from collections import Counter
from pathlib import Path
import gzip
import hashlib
import json
import shutil
import struct
import zipfile
from closeout_common import CASE, CLOSE, PROJECTS, SKILL, identity, now, progress, save, sha

def parse_receipt(path):
    raw = Path(path).read_bytes()
    version, size, timestamp = struct.unpack_from('<QQQ', raw)
    if version == 2:
        length, = struct.unpack_from('<I', raw, 24)
        text = raw[28:28 + 2 * length].decode('utf-16le').rstrip('\x00')
    elif version == 1:
        text = raw[24:].decode('utf-16le').rstrip('\x00')
    else:
        raise ValueError('Unknown Recycle Bin receipt version')
    return {'version': version, 'original_path': text, 'bytes': size, 'filetime': timestamp}

def main():
    plan = json.loads((CLOSE / 'recycle-plan.json').read_text('utf-8'))
    operation = json.loads((CLOSE / '回收站操作结果.json').read_text('utf-8-sig'))
    assert operation['status'] == 'recycled' and operation['targets'] == 2
    assert not operation['permanent_delete_used'] and (not operation['bin_emptied'])
    receipts = json.loads((CLOSE / '回收站回执.json').read_text('utf-8-sig'))
    assert isinstance(receipts, list) and len(receipts) == 2
    with gzip.open(CLOSE / 'recycle-file-list.jsonl.gz', 'rt', encoding='utf-8') as stream:
        files = [json.loads(line) for line in stream]
    assert len(files) == plan['total_files']
    counts = Counter()
    for scope in plan['targets']:
        receipt, = [r for r in receipts if r['original_path'] == scope['path']]
        parsed = parse_receipt(receipt['recycle_metadata'])
        assert parsed['original_path'] == scope['path']
        assert not Path(scope['path']).exists()
        payload = Path(receipt['recycle_payload'])
        assert '$Recycle.Bin' in payload.parts and payload.name.startswith('$R')
        expected = {r['relative']: r for r in files if r['target'] == scope['path']}
        actual = {p.relative_to(payload).as_posix(): p for p in payload.rglob('*') if p.is_file()}
        assert set(actual) == set(expected)
        for relative, path in actual.items():
            row = expected[relative]
            assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256'], path
            counts['recycled_files_hash_verified'] += 1
            counts['recycled_bytes_hash_verified'] += row['bytes']
        assert len(expected) == scope['files']
    assert counts['recycled_bytes_hash_verified'] == plan['total_bytes']
    preserved = json.loads((CLOSE / 'preserved_inputs_and_fonts.json').read_text('utf-8'))
    for row in preserved['inputs'] + preserved['shared_font_files'] + preserved['title_configs']:
        assert identity(row['path'])['sha256'] == row['sha256'], row['path']
        counts['preserved_source_font_config_files_verified'] += 1
    backups = json.loads((CLOSE / 'preserved_eden_configs_and_backups.json').read_text('utf-8'))
    for row in backups['files']:
        assert sha(row['path']) == row['sha256'], row['path']
    counts['preserved_eden_config_backup_files_verified'] = len(backups['files'])
    for project in PROJECTS:
        assert sha(project['release']) == project['release_sha256']
        mod = Path(project['installed_mod'])
        expected = {r['path']: r for r in project['installed_payload']}
        actual = {p.relative_to(mod).as_posix(): p for p in mod.rglob('*') if p.is_file()}
        assert set(actual) == set(expected)
        for relative, path in actual.items():
            assert sha(path) == expected[relative]['sha256']
        with zipfile.ZipFile(project['release']) as package:
            assert package.testzip() is None
            assert len([m for m in package.infolist() if not m.is_dir()]) == 20
        counts['accepted_zip_files_verified'] += 1
        counts['installed_payload_files_verified'] += len(actual)
    archive = json.loads((CASE / 'archive-manifest.json').read_text('utf-8'))
    for row in archive['files']:
        assert sha(row['archived']) == row['sha256']
    for row in archive['durable_ledgers']:
        raw = gzip.decompress(Path(row['archived']).read_bytes())
        assert sha(row['archived']) == row['compressed_sha256']
        assert hashlib.sha256(raw).hexdigest() == row['uncompressed_sha256']
    assert 'indexed-scb-and-native-font-checks.md' in (SKILL / 'SKILL.md').read_text('utf-8')
    result = {'completed_at': now(), 'status': 'PASS', 'user_release_acceptance': 'accepted_by_user_both_editions', 'recycled_top_level_directories': 2, 'recycled_files': plan['total_files'], 'recycled_bytes': plan['total_bytes'], 'recycled_gib': round(plan['total_bytes'] / 1024 ** 3, 3), 'checks': dict(counts), 'archive_source_evidence_files': len(archive['files']), 'durable_ledger_files': len(archive['durable_ledgers']), 'game_launches_or_runtime_tests_performed': False, 'runtime_tested': False, 'accepted_releases_and_installed_mods_unchanged': True, 'original_inputs_fonts_licenses_and_backups_unchanged': True, 'protected_extraction_modified': False, 'rollback_or_reinstall_performed': False, 'permanent_delete_used': False, 'bin_emptied': False, 'recycle_quota_changed': False, 'prior_recycle_receipts_preserved': operation['existing_receipts_preserved'], 'cleanup_exceptions': [], 'source_cmap_note': 'Seisai U+200B missing from source outline is explicitly reported; final native blank bitmap/advance1 is independently verified. All other native map codepoints have real source glyph mappings.'}
    save(CLOSE / '最终归档清理核验.json', result)
    archive_summary = json.loads((CLOSE / 'archive-summary.json').read_text('utf-8'))
    report_lines = ['# Hoshioji NS 双篇验收归档及回收完成报告', '', f"完成时间：{result['completed_at']}", '', '两部用户验收均已记录。本轮只做资料归档、技能更新和可恢复清理，没有重建、覆盖、还原或重新安装汉化。', '', '## 保留成品', '']
    for project in PROJECTS:
        report_lines.extend([f"- {project['edition']}：`{project['release']}`", f"  - 大小：{project['release_bytes']:,}字节；SHA-256：`{project['release_sha256']}`。", f"  - Eden原安装目录保留：`{project['installed_mod']}`，13项载荷逐文件哈希与成品一致。"])
    report_lines.extend(['', '## 技能更新', '', f'技能：`{SKILL}`。', '', '- SKILL.md增加索引脚本/字库检查入口；资源目录及NS载体、稀疏字库检查参考加入对应导航。', _ptp_config.value('text_data_8d745e9507'), '- references/cases/hoshioji-seigan-seisai-ns-20261207.md：两册专属格式、字库参数、真实计数、Lua原生证据及输入完整性事实，与通用规则分开。', '- scripts/check_font_source_coverage.py及test_font_source_coverage.py：源CMap/非零glyph-ID检查；6项无游戏资源测试通过，实字体和命令行检查通过预期判定。', f"- 案例资产：`{CASE}`；{len(archive['files'])}份脚本/依赖/许可/预览/精简证据，来源哈希逐项一致。", f"- {len(archive['durable_ledgers'])}份完整台账留在两册报告的归档台账目录，共{archive_summary['durable_ledger_compressed_bytes']:,}压缩字节，已反解并核对原始哈希。", '- 技能元数据验证通过，51份Python语法检查通过，新增文档9处链接已核验。未将完整游戏、密钥、票据、数据库、原生字库或本体程序写入技能。', '', '## 已移入回收站', ''])
    for scope in plan['targets']:
        report_lines.append(f"- `{scope['path']}`：{scope['files']}文件，{scope['bytes']:,}字节。")
    report_lines.extend(['', f"合计2个工作目录、{plan['total_files']}文件、{plan['total_bytes']:,}字节（约{result['recycled_gib']} GiB）。", '范围包括重复安装包/译库/旧补丁解包副本、原生资源缓存与转储、预览、中间字库/剧本、未验收候选、发布暂存及隔离覆盖/恢复测试目录。', f"使用Windows回收站接口，删除回调拒绝非回收操作。两个回执与回收站内全部{plan['total_files']}个文件逐项哈希核对通过；回收前已有{operation['existing_receipts_preserved']}项回执保留。未永久删除、未清空回收站、未改变回收站容量设置。", '', '## 保留范围及限制', '', _ptp_config.value('text_data_353feaa04c'), '受保护提取结果目录未改写。完整游戏输入没有恢复到旧位置。历史交付报告里待验收和未清理文字属于先前阶段，当前状态以本报告和各册当前阶段.json为准。', '本轮未启动Eden、游戏或实机；runtime_tested:false。用户验收单独记录，不据此虚构运行测试。', '', '## 记录位置', '', f'- 总记录、进度、白名单、逐文件清单和回收回执：`{CLOSE}`。', '- 两册报告各有验收归档索引.md、用户验收及双篇清理授权_20261207.json及归档台账/索引.json。', ''])
    (CLOSE / '归档与清理完成报告.md').write_text('\n'.join(report_lines), encoding='utf-8')
    for project in PROJECTS:
        directory = Path(project['report'])
        state = json.loads((directory / '当前阶段.json').read_text('utf-8-sig'))
        state.update({'updated_at': now(), 'phase': 'closed_accepted_archived_recycled', 'cleanup_status': 'completed_recycle_bin_only', 'cleanup_performed': True, 'original_workspace_recycled': True, 'accepted_release_unchanged': True, 'closeout_report': str(CLOSE / '归档与清理完成报告.md'), 'closeout_verification': str(CLOSE / '最终归档清理核验.json'), 'runtime_tested': False})
        save(directory / '当前阶段.json', state)
        version = 'v1.1.0' if project['key'] == 'seigan' else 'v1.1.0-r2'
        delivery_path = directory / f'成品交付记录_{version}.json'
        delivery = json.loads(delivery_path.read_text('utf-8-sig'))
        delivery.update({'cleanup_performed': True, 'cleanup_method': 'Windows Recycle Bin only after archival', 'closeout_verification': str(CLOSE / '最终归档清理核验.json'), 'user_release_acceptance': 'accepted_by_user', 'runtime_tested': False})
        if project['key'] == 'seisai':
            delivery['rejected_candidate_historical_path'] = delivery.pop('rejected_candidate_preserved', str(Path(project['work']) / 'rejected_candidates'))
            delivery['rejected_candidate_disposition'] = 'Unaccepted internal candidate recycled with workspace after archival; accepted r2 unchanged.'
        save(delivery_path, delivery)
        delivery_report = directory / f'交付报告_{version}.md'
        marker = '## 用户验收及归档回收收尾'
        text = delivery_report.read_text('utf-8')
        if marker not in text:
            with delivery_report.open('a', encoding='utf-8') as stream:
                stream.write(f"\n{marker}\n\n{now()}{_ptp_config.value('text_data_0080c8c6c3')}{CLOSE / '归档与清理完成报告.md'}`；runtime_tested:false不变。\n")
        index = directory / '验收归档索引.md'
        with index.open('a', encoding='utf-8') as stream:
            stream.write(f"\n## 回收完成\n\n{now()}：本册临时工作目录已确认位于Windows回收站，全部回收文件哈希一致。最终ZIP、已装13项载荷和登记原始输入均保持原状。完成报告：`{CLOSE / '归档与清理完成报告.md'}`。\n")
    progress(_ptp_config.value('text_data_058394a95a'))
    closeout_names = ['closeout_common.py', 'archive_hoshioji.py', 'validate_archive.py', 'prepare_cleanup.py', 'recycle_workspace.ps1', 'finish_closeout.py', 'inventory_before_archive.json', 'archive-summary.json', 'archive-and-skill-validation.json', 'preserved_inputs_and_fonts.json', 'preserved_eden_configs_and_backups.json', 'recycle-plan.json', 'recycle-file-list.jsonl.gz', '回收站预检查.json', '回收站回执.json', '回收站操作结果.json', '最终归档清理核验.json', '归档与清理完成报告.md', '进度.md', 'skill-updates.json']
    for name in closeout_names:
        source = CLOSE / name
        if source.is_file():
            target = CASE / 'closeout' / name
            target.parent.mkdir(exist_ok=True)
            shutil.copy2(source, target)
            assert sha(target) == sha(source)
    case_files = [identity(p) for p in sorted(CASE.rglob('*')) if p.is_file() and p.name != 'case-file-manifest.json']
    save(CASE / 'case-file-manifest.json', {'verified_at': now(), 'files': case_files, 'files_excluding_this_manifest': len(case_files), 'all_hashes_checked': True})
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
