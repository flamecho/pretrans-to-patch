"""Restore B's matching font information after the user's diagnostic E test."""
import _ptp_source_config_2d6f900037 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
TASK = Path(__file__).resolve().parent
TITLE_ROOT = Path(_ptp_config.value('input_c17b4c8e27')).resolve()
MOD = TITLE_ROOT / '新建文件夹'
INFO_KEY = '新建文件夹/romfs/font_switch_1920/FONT__INFO.PAK'
DESTINATION = TITLE_ROOT / INFO_KEY
SOURCE = TASK / 'eden_fonts_before_diagnostic_C/FONT__INFO.PAK'

def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def hashes(root):
    return {path.relative_to(root).as_posix(): sha256(path) for path in sorted(root.rglob('*')) if path.is_file()}

def ensure_eden_closed():
    result = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', '@(Get-Process -Name eden -ErrorAction SilentlyContinue).Count'], check=True, capture_output=True, text=True)
    if result.stdout.strip() != '0':
        raise RuntimeError('Eden is running; no font files have been changed.')

def main():
    ensure_eden_closed()
    b = json.loads((TASK / 'eden_diagnostic_B_installation.json').read_text('utf-8'))
    e = json.loads((TASK / 'eden_diagnostic_E_installation.json').read_text('utf-8'))
    before = hashes(TITLE_ROOT)
    assert before == e['installed_payloads'], 'Current mod does not match E.'
    expected = b['installed_payloads']
    assert set(before) == set(expected)
    assert [key for key in before if before[key] != expected[key]] == [INFO_KEY]
    assert sha256(SOURCE) == expected[INFO_KEY]
    assert DESTINATION.resolve().is_relative_to(MOD.resolve())
    stamp = datetime.now(timezone(timedelta(hours=8)))
    backup_dir = TASK / ('eden_info_before_restore_B_' + stamp.strftime('%Y%m%d_%H%M%S_%f'))
    assert backup_dir.resolve().is_relative_to(TASK)
    backup_dir.mkdir()
    backup = backup_dir / 'FONT__INFO.PAK'
    replacement = backup_dir / 'B_FONT__INFO.ready'
    shutil.copy2(DESTINATION, backup)
    shutil.copy2(SOURCE, replacement)
    assert sha256(backup) == before[INFO_KEY]
    assert sha256(replacement) == expected[INFO_KEY]
    ensure_eden_closed()
    assert sha256(DESTINATION) == before[INFO_KEY]
    try:
        os.replace(replacement, DESTINATION)
        after = hashes(TITLE_ROOT)
        assert after == expected, 'Restored files do not match B.'
        assert sha256(backup) == before[INFO_KEY]
    except Exception:
        rollback = backup_dir / 'E_FONT__INFO.rollback'
        shutil.copy2(backup, rollback)
        os.replace(rollback, DESTINATION)
        assert hashes(TITLE_ROOT) == before, 'E rollback verification failed.'
        raise
    installed_at = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    record = {'restored': True, 'restored_at': installed_at, 'variant': 'B', 'mod_root': str(MOD), 'E_font_info_backup': str(backup), 'changed_files_relative_to_E': [INFO_KEY], 'installed_payloads': after, 'verified_file_count': len(after), 'runtime_tested': False, 'game_or_emulator_launched': False}
    record_path = TASK / 'eden_diagnostic_B_restored_from_E.json'
    assert not record_path.exists()
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    entry = f"\n- {installed_at}{_ptp_config.value('text_data_aaf9c795a2')}{backup}`。未启动游戏或模拟器，本次恢复runtime_tested:false。\n"
    report = TASK.parent / '解析报告/Yamiiro_NS_20261205'
    for path in (TASK / '进度.md', report / '黑屏修复台账.md', report / '黑屏对照E_交付记录_20261206.md', Path(_ptp_config.value('input_c109e93d8d'))):
        with path.open('a', encoding='utf-8') as target:
            target.write(entry)
    print(json.dumps({key: value for key, value in record.items() if key != 'installed_payloads'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
