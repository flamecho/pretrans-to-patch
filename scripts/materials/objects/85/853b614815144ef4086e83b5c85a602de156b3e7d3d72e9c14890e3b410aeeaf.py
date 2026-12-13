"""Prepare a presentation-only revision; retain the exact accepted delta."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import shutil
WORK = Path(__file__).resolve().parent
OLD = WORK / 'build/v1.0.1/release'
NEW = WORK / 'build/title_no_version'
TITLE = "Solomon's Ring ～地之章～ 简体中文补丁"

def main():
    (NEW / 'release').mkdir(parents=True, exist_ok=False)
    (NEW / 'patcher').mkdir()
    for p in OLD.iterdir():
        if p.name in ('Solomon_Ring_Earth_SC_Patcher.exe', 'SHA256SUMS.txt'):
            continue
        assert p.is_file()
        shutil.copy2(p, NEW / 'release' / p.name)
    payload = NEW / 'release/patch.srd'
    assert hashlib.sha256(payload.read_bytes()).hexdigest() == '0d25a1571ab2894881ef2fd659d4c01e5424c8582f576919d5d8970b53b164ac'
    source = (WORK / 'patcher_app_v101.py').read_text(encoding='utf-8')
    source = source.replace('PAYLOAD_SHA256_TO_FILL', hashlib.sha256(payload.read_bytes()).hexdigest())
    old_source = (OLD / '补丁工具源码.py').read_text(encoding='utf-8')
    assert source == old_source.replace(TITLE + ' v1.0.1', TITLE)
    (NEW / 'patcher/patcher_app_v101.py').write_text(source, encoding='utf-8')
    (NEW / 'release/补丁工具源码.py').write_text(source, encoding='utf-8')
    readme = NEW / 'release/使用说明.txt'
    text = readme.read_text(encoding='utf-8-sig')
    text = text.replace(_ptp_config.value('original_text_895cf96648'), _ptp_config.value('replacement_text_301cf3347c'), 1)
    readme.write_text(text, encoding='utf-8-sig')
    print(NEW)
if __name__ == '__main__':
    main()
