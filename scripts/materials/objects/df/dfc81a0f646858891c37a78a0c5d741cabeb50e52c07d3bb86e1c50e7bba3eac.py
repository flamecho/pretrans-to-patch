raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
SOURCE = Path(_ptp_config.value('input_724676668c'))
DATABASES = Path(_ptp_config.value('input_7fb3c43748'))
OUTPUT = Path(_ptp_config.value('input_0420ea3dc8'))
DURABLE = ROOT / '解析报告/Vinculum_补译排版_20261203'
DURABLE.mkdir(parents=True, exist_ok=True)
EXTRACTION = Path(_ptp_config.value('input_037ec45f65'))
PATCH_SKILL = Path(_ptp_config.value('input_017292baf9'))

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def log(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S +08:00')
    text = f'\n\n### {stamp} · Vinculum Hearts 补译与排版\n{message}\n'
    for path in (DURABLE / '进度.md', Path(_ptp_config.value('input_f7e464f94a'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(text)
    print(message, flush=True)
