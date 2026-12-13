"""Isolated FAN DISC rebuild; accepted MAIN is a read-only reference."""
import _ptp_source_config_c2377310ae as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import sys
ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent
MAIN = Path(_ptp_config.value('input_c2473034e4'))
DURABLE = Path(_ptp_config.value('input_93a4f3a9cc'))
MAIN_DOC = Path(_ptp_config.value('input_6547fbdd5a'))
SKILL = Path(_ptp_config.value('input_6d706181e9'))
sys.path[:0] = [str(OLD / '_pydeps'), str(MAIN / 'diagnostic_deps'), str(SKILL / 'dependencies/python/cp313-win_amd64')]
TITLE = 'PCSG01049'

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def log(message):
    DURABLE.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    text = f'\n- {stamp} · FAN DISC按MAIN标准重制：{message}\n'
    for path in [DURABLE / '进度.md', OLD / 'progress.md', Path(_ptp_config.value('input_958964cd5b'))]:
        with path.open('a', encoding='utf-8') as stream:
            stream.write(text)
    print(message, flush=True)
