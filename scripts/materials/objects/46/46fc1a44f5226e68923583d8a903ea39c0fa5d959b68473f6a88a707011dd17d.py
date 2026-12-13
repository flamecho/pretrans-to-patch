import _ptp_source_config_b7539fcd08 as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import sys
ROOT = Path(_ptp_config.value('input_850b430ce4'))
WORK = ROOT / _ptp_config.value('input_555ae5970f')
PRIOR_WORK = ROOT / _ptp_config.value('input_94e5ec6410')
PRIOR_REPORT = ROOT / '解析报告/[NS-JP]数乱digit_补译字体排版_20261206'
REPORT = ROOT / '解析报告/[NS-JP]数乱digit_软换行复核_20261206'
OUTPUT = Path(_ptp_config.value('input_8aee190a6b'))
BASELINE = OUTPUT / '[NS-JP]数乱digit_v1.1.0_简体中文补丁_字体加粗与排版_20261206.zip'
BASELINE_SHA = '23d5cd8a69c45b949e26670f3db0ed2600e969ca418533beb8d0f03fb8056b44'
TITLE = '01009A60205DE000'
PREFIX = f'atmosphere/contents/{TITLE.lower()}/'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(PRIOR_WORK))

def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def progress(message):
    REPORT.mkdir(parents=True, exist_ok=True)
    text = f'\n- {now()}《数乱digit》软换行复核：{message}\n'
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_298e98792c'))):
        with path.open('a', encoding='utf8') as stream:
            stream.write(text)
