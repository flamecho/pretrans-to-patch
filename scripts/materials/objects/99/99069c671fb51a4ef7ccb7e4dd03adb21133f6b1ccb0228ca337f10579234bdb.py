import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib, json
WORK = Path(__file__).resolve().parent
DURABLE = Path(_ptp_config.value('input_1acfed0a7d'))
SOURCE = Path(_ptp_config.value('input_dc87fd39d5'))
EXTRACT = Path(_ptp_config.value('input_47e29a99a4'))
PATCH_SKILL = Path(_ptp_config.value('input_22a4d53894'))
DEPS = PATCH_SKILL / 'dependencies/python/cp313-win_amd64'
FONTS = Path(_ptp_config.value('input_9e5490d04c'))

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def log(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    entry = f'\n\n### {stamp} · TOKYOヤマノテBOYS MAIN DISC 汉化\n{text}\n'
    for p in (DURABLE / '进度.md', Path(_ptp_config.value('input_3f382ff72f'))):
        with p.open('a', encoding='utf-8') as f:
            f.write(entry)
    print(text, flush=True)
