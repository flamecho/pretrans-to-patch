"""Current Kannagi refresh: isolated inputs, reports and progress."""
import _ptp_source_config_040fbff805 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
REPORT = ROOT / '解析报告/神凪ノ杜五月雨綴り_补译字体排版_20261205'
SOURCE = Path(_ptp_config.value('input_c2d25a6c07'))
BASELINE = Path(_ptp_config.value('input_9000336585'))
DATABASE = Path(_ptp_config.value('input_c2b5144502'))
TITLE = '0100B5801D7CE000'

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def file_sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    REPORT.mkdir(parents=True, exist_ok=True)
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_9b48ba347e'))):
        with path.open('a', encoding='utf-8') as f:
            f.write(f'\n- {stamp}：《神凪ノ杜 五月雨綴り》{message}\n')
    print(message, flush=True)
