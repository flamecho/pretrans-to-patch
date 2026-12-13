"""Isolated Moratorium refresh; originals and existing releases are read-only."""
import _ptp_source_config_572209b4cf as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
REPORT = ROOT / '解析报告/月影の鎖狂爛モラトリアム_补译字体排版_20261206'
SOURCE = Path(_ptp_config.value('input_c5a7de34a4'))
BASELINE = Path(_ptp_config.value('input_62d5fc067e'))
DATABASE = Path(_ptp_config.value('input_c37aed719e'))
TITLE = '010076501DAEA000'
EXTRACTION = Path(_ptp_config.value('input_0a960cf736'))

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def file_sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    REPORT.mkdir(parents=True, exist_ok=True)
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_95ef597b1c'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp}：《月影の鎖 -狂爛モラトリアム-》{message}\n')
    print(message, flush=True)
