"""Verify cancelled-port cleanup, retained archives and protected sources."""
from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parent

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(2 ** 20), b''):
            h.update(block)
    return h.hexdigest()

def load(name: str) -> dict:
    return json.loads((ROOT / name).read_text(encoding='utf-8-sig'))

def main() -> None:
    before = load('protected-files-before.json')
    plan = load('cleanup-plan.json')
    recycled = load('recycle-result.json')
    if recycled['cleanup_complete'] is not True or len(recycled['targets']) != len(plan['targets']):
        raise ValueError('Incomplete recycle operation')
    protected_count = 0
    for row in before['files']:
        p = Path(row['path'])
        if row.get('exists') is False:
            if p.exists():
                raise ValueError('Previously absent artifact unexpectedly recreated')
            continue
        if not p.is_file() or p.stat().st_size != row['bytes'] or sha(p) != row['sha256']:
            raise ValueError('Protected file changed: ' + str(p))
        protected_count += 1
    archive_check = []
    for row in plan['archives']:
        p = Path(row['path'])
        if not p.is_file() or p.stat().st_size != row['bytes'] or sha(p) != row['sha256']:
            raise ValueError('Preserved archive changed')
        archive_check.append(row)
    for row in recycled['targets']:
        if Path(row['path']).exists() or not row['recycle_entry_verified']:
            raise ValueError('Source cleanup/recycle metadata not verified')
        recycle_path = Path(row['recycle_path'])
        if not recycle_path.exists():
            raise ValueError('Recycled item unavailable')
        files = [p for p in recycle_path.rglob('*') if p.is_file()] if recycle_path.is_dir() else [recycle_path]
        if len(files) != row['files'] or sum((p.stat().st_size for p in files)) != row['bytes']:
            raise ValueError('Recycled file inventory mismatch: ' + row['path'])
    result = {'verified_at': datetime.now(timezone(timedelta(hours=8))).isoformat(), 'development_status': 'PSV and NS cancelled by user; no further build or runtime work', 'cleanup_complete': True, 'targets': len(recycled['targets']), 'recycled_files': plan['file_count'], 'recycled_bytes': plan['total_bytes'], 'recycled_gib': round(plan['total_bytes'] / 2 ** 30, 3), 'all_recycled_physical_paths_and_inventories_verified': True, 'protected_file_hashes_verified': protected_count, 'archives': archive_check, 'runtime_tested': False, 'permanent_delete_used': False, 'recycle_bin_emptied': False, 'historical_psv_r24_preserved': True}
    (ROOT / 'final-verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    lines = ['# 雅恋 月咏之梦 PSV／NS 移植取消与清理记录', '', '用户于 2026-12-09 要求“\u200b\u200b不用做了 清理吧”。PSV 与 NS 开发均已停止，不再构建或推进兼容层。', '', f"已将 {len(recycled['targets'])} 个明确目标移入 Windows 回收站，共 {plan['file_count']:,} 文件，{plan['total_bytes']:,} 字节（约 {result['recycled_gib']} GiB）。逐项核对了回收站原始路径元数据、实际文件数和大小。未永久删除，也未清空回收站。", '', '## 回收范围', '']
    for row in plan['targets']:
        lines.append(f"- `{row['path']}`（{row['files']:,} 文件，{row['bytes']:,} 字节）")
    lines += ['', '## 保留归档', '']
    for row in archive_check:
        lines += [f"- `{row['path']}`：{row['files']:,} 条原路径；归档已回读核验。SHA-256：`{row['sha256']}`。"]
    lines += ['', _ptp_config.value('text_data_288182dd39'), '', _ptp_config.value('text_data_260dc3fd19'), '', _ptp_config.value('text_data_5342f2f3cd'), '', '## 保护核对', '', f'原 PC 游戏目录及现存译库/成品共 {protected_count:,} 份文件的清理前后 SHA-256 一致。', '未触及原始游戏、SQLite 翻译库、提取结果、共享字库、Switch SDK、已验收 PSP 成品及外部 PSV r24 历史开发包；未回滚、覆盖或还原游戏。', _ptp_config.value('input_c47ea54d72'), '', '清理原目录中的 build、旧测试可执行文件、转换媒体和缓存已随开发目录一并入回收站；可复用源码/证据和完整工具链已先行封存。', '', '游戏、兼容层、模拟器和实机本轮均未启动；`runtime_tested: false`。', '', '详细证据：`cleanup-plan.json`、`recycle-result.json`、`protected-files-before.json` 和 `final-verification.json`。', '']
    (ROOT / '清理完成报告.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=True, indent=2), flush=True)
if __name__ == '__main__':
    main()
