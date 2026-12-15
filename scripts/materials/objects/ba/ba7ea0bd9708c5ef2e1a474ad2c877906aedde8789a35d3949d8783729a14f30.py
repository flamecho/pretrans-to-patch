"""Verify real Recycle Bin payloads, retained assets and write final receipts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
from archive_closeout import CASE, REPORT, ROOT, KEYS, TZ, digest, now, progress, read, row, save, verify_archive

def normalized(path):
    return os.path.normcase(os.path.abspath(path))

def parse_metadata(path):
    raw = path.read_bytes()
    version, size, deleted = struct.unpack_from('<QQQ', raw)
    if version == 2:
        length = struct.unpack_from('<I', raw, 24)[0]
        assert 28 + length * 2 <= len(raw)
        original = raw[28:28 + length * 2].decode('utf-16le').rstrip('\x00')
    elif version == 1:
        original = raw[24:].decode('utf-16le').split('\x00', 1)[0]
    else:
        raise ValueError((path, version))
    return dict(metadata=str(path), version=version, original=original, recorded_bytes=size, deleted_at=(datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=deleted // 10)).astimezone(TZ).isoformat())

def main():
    receipt = read(REPORT / 'recycle-shell-receipt.json')
    assert receipt['status'] == 'ALL_SHELL_RECYCLES_CONFIRMED'
    plan = read(REPORT / 'recycle-plan.json')
    existing = {normalized(i['path']) for i in receipt['existing_bin_entries']}
    binpath = Path(receipt['bin_path'])
    inventory = {}
    with gzip.open(REPORT / 'recycle-file-inventory.jsonl.gz', 'rt', encoding='utf8') as stream:
        for line in stream:
            item = json.loads(line)
            inventory.setdefault(item['root'], []).append(item)
    observed = []
    for target in plan['paths']:
        source = Path(target['path'])
        assert not source.exists(), str(source)
        matches = []
        for p in binpath.glob('$I*'):
            if normalized(p) in existing:
                continue
            item = parse_metadata(p)
            if normalized(item['original']) == normalized(source):
                matches.append(item)
        assert len(matches) == 1, (source, len(matches))
        record = matches[0]
        metadata = Path(record['metadata'])
        payload = metadata.with_name('$R' + metadata.name[2:])
        assert payload.exists(), str(payload)
        expected = inventory.get(str(source), [])
        actual = [p for p in payload.rglob('*') if p.is_file()] if payload.is_dir() else [payload]
        assert len(actual) == len(expected) == target['files'], source
        assert sum((p.stat().st_size for p in actual)) == target['bytes'], source
        for entry in expected:
            relative = Path(entry['path']).relative_to(source)
            moved = payload / relative if payload.is_dir() else payload
            assert moved.is_file() and moved.stat().st_size == entry['bytes'] and (digest(moved) == entry['sha256']), str(moved)
        record.update(payload=str(payload), verified_files=len(actual), verified_bytes=target['bytes'], all_payload_hashes_match=True, source_absent=True)
        observed.append(record)
        if payload.is_dir():
            progress(f'已核对回收站实际内容：{source.name}，{len(actual)}文件，原路径已清理。')
    for item in receipt['existing_bin_entries']:
        assert Path(item['path']).exists() and digest(item['path']) == item['sha256']
        if item['payload_present']:
            assert Path(item['payload']).exists()
    result = dict(status='PASS_RECYCLED_PAYLOADS_HASH_VERIFIED', checked_at=now(), entries=observed, recycled_top_level_targets=len(observed), recycled_files=plan['total_files'], recycled_bytes=plan['total_bytes'], existing_bin_entries_preserved=True, permanent_delete_used=False, original_sources_not_restored=True)
    save(REPORT / 'recycle-payload-verification.json', result)
    progress('回收站13个目标内容/哈希核对通过，原有回收站内容保留；开始最终成品、当前安装与原始输入复核。')
    verify_archive('post-recycle-verification.json')
    protected = read(REPORT / 'protected-before.json')
    config_unchanged = all((digest(i['path']) == i['sha256'] for i in [protected['eden_config']['config']] + protected['eden_config']['relevant_per_title_configs']))
    current = []
    for key, game in zip(KEYS, protected['installations']):
        state = read(REPORT / 'workspace-evidence' / f'makai_{key}_ns_20261207' / 'project_state.json')
        state.update(phase='user_accepted_archived_and_cleaned', remaining=[], cleanup_performed=True, updated_at=now(), runtime_tested=False, user_reported_accepted=True, cleanup_receipt=str(REPORT / 'recycle-payload-verification.json'))
        save(REPORT / 'current-state' / (key + '.json'), state)
        save(Path(state['durable_audit']) / 'project_state.json', state)
        save(ROOT / f'outputs/makai_{key}_ns' / '当前归档状态_20261207.json', state)
        current.append(dict(game=game['game'], patch=game['patch'], sha256=game['sha256'], installed_path=game['installed_path'], files=game['files']))
    summary = dict(status='COMPLETE_USER_ACCEPTED_ARCHIVED_RECYCLED_AND_PROTECTED_ASSETS_VERIFIED', completed_at=now(), games=current, skill=str(CASE.parents[2]), skill_case=str(CASE), durable_report=str(REPORT), recycled_top_level_targets=len(observed), recycled_files=plan['total_files'], recycled_bytes=plan['total_bytes'], retained_formal_and_accepted_prior_releases=True, installed_files_verified=2914, rollback_backup_files_verified=2007, original_games_and_translation_archives_preserved=True, shared_fonts_and_licenses_preserved=True, eden_configs_unchanged=config_unchanged, existing_recycle_bin_contents_preserved=True, unrelated_projects_untouched=True, rollback_or_original_restore_performed=False, permanent_delete_used=False, game_or_emulator_launched=False, runtime_tested=False)
    save(REPORT / 'closeout-summary.json', summary)
    text = ['# 魔界王子三作：验收归档与清理完成', '', f"完成时间：{summary['completed_at']}", '', '三作当前版本均按用户明确声明记录验收。成品、历史已验收包、Eden当前安装/备份保持原样；未运行游戏，runtime_tested:false。', '', '## 正式补丁']
    for game in current:
        text += ['', f"- {game['game']}：`{game['patch']}`", f"  SHA256：`{game['sha256']}`"]
    text += ['', '## 技能新增和更新', '', '- 新增 references/unity-sibling-font-revisions-and-eden.md：独立版本/字体调查、CFF处理、旧新溢出差分、Eden暂存与提交。', '- 新增 references/cases/makai-three-ns-20261207.md：三作专属结构、字体/版式数值、已知甘美长姓名限制、成品与来源证据。', '- 新增 scripts/audit_outline_font.py：TTF/CFF映射、非空轮廓/栅格和批准样本核对；正反例验证通过。', '- 更新 SKILL.md、unity-embedded-font-readback.md、reusable-assets.md 的入口与工具说明。', '- project-cases/makai-three-ns-20261207：历史脚本、提取适配器、依赖清单、预览、紧凑证据、许可和清理回执。', '- 保留可复用freetype-py2.5.1及其许可到技能兼容依赖缓存。完整补译/排版台账和最终开放字库存放在独立解析报告，不将游戏本体或密钥打包进技能。', '', '## 回收范围', '', f"13个顶层目标，{plan['total_files']:,}个文件，{plan['total_bytes']:,}字节（约{plan['total_bytes'] / 1000000000.0:.2f} GB / {plan['total_bytes'] / 2 ** 30:.2f} GiB）。", '四个Makai工作目录包含三作解包/依赖/测试字库/候选构建和两作宋体修订暂存；另含八份工作区重复ZIP/过期候选，以及一个已空的Eden暂存容器。', '均通过Windows回收站操作，13项目的回收站实际负载已逐文件核对哈希；没有永久删除，也没有清空/挤出原回收站内容。', '', '## 保留与恢复索引', '', f'技能案例：`{CASE}`', f'完整解析/验收/清理报告：`{REPORT}`', _ptp_config.value('input_6ba8b965de'), '正式NS补丁目录、Eden load与_backups、原始译库压缩包、共享字体及所有无关项目未列入回收。', '历史报告中的旧work绝对路径仅表示当时来源；archive-copy-manifest.json提供逐文件新归档地址和哈希。', '仍保留甘美已知额外9/9/10姓名压力下331条既有超宽的说明；字体修订未新增超宽，本次归档不改排版。', '']
    (REPORT / '归档清理完成报告.md').write_text('\n'.join(text), 'utf8')
    for name in ('archive_closeout.py', 'seal_skill_archive.py', 'validate_outline_helper.py', 'recycle_makai.ps1', 'verify_recycle_and_finalize.py'):
        source = REPORT / name
        dest = CASE / 'sources/closeout' / name
        shutil.copy2(source, dest)
        assert digest(source) == digest(dest)
    for name in ('pre-recycle-verification.json', 'post-recycle-verification.json', 'recycle-plan.json', 'recycle-shell-receipt.json', 'recycle-payload-verification.json', 'closeout-summary.json', '归档清理完成报告.md'):
        shutil.copy2(REPORT / name, CASE / 'closeout' / name)
    shutil.copy2(REPORT / '归档清理完成报告.md', ROOT / 'outputs/魔界王子三作_归档清理完成报告_20261207.md')
    save(CASE / 'closeout/final-case-manifest.json', dict(created_at=now(), files=[row(p) for p in CASE.rglob('*') if p.is_file() and p.name != 'final-case-manifest.json']))
    progress(f"三作全部归档清理完成：{plan['total_files']:,}文件已移入回收站；正式成品、2914安装文件和2007备份文件复核保持，未回滚、未覆盖成品。")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
