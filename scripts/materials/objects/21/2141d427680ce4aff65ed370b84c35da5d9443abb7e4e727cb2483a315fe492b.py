import _ptp_source_config_664804aeb3 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
import sys
W = Path(__file__).resolve().parent
OLD = Path(_ptp_config.value('input_6d0e9a0149'))
S = Path(_ptp_config.value('input_f364506940'))
CASE = S / 'project-cases/yamanote-psv-main-fan-20261205/sources/main'
DOC = Path(_ptp_config.value('input_e86a451fee'))
RELEASES = Path(_ptp_config.value('input_6a9988311b'))
BASE = RELEASES / 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.2_字库偏色修正_待复测_20261205.zip'
BASE_SHA = '265ab3f6359b6e42c4b989d7e626ec70015165274be749428f1f91a5b0b7de5a'
TITLE = 'PCSG01048'
PAYLOAD = {'archive.psarc': '90fcacc727717ab900d7795dda5e7eaafd1fbd9acf2bb6a3b7437cf86008f13b', 'Media/Managed/Assembly-CSharp.dll': 'ad62ce30b9694a9a8e011a87c2d8d7b7f114ec824760bbc2781f1b766f023424', 'Media/Modules/MonoAssembliesPSP2.suprx': '63cd8e469aabf9aab2a085a0f455ddc58f6f9d71f2e6a3bf069e60378b3ee01e'}
sys.path[:0] = [str(S / 'dependencies/python/cp313-win_amd64'), str(S / 'dependencies/python/py3-none-any'), str(CASE)]

def sha(value):
    if isinstance(value, Path):
        h = hashlib.sha256()
        with value.open('rb') as f:
            for block in iter(lambda: f.read(8 << 20), b''):
                h.update(block)
        return h.hexdigest()
    return hashlib.sha256(value).hexdigest()

def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), 'utf8')

def log(text):
    at = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in [DOC / '进度.md', Path(_ptp_config.value('input_b2e8f9223e'))]:
        with path.open('a', encoding='utf8') as f:
            f.write(f'\n- {at} TYB MAIN字库：{text}\n')
    print(text, flush=True)
