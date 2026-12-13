import _ptp_source_config_461353dc2a as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import sys
BASE = Path(_ptp_config.value('input_97eeb3acc2'))
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_ced0c86f6e'))
sys.path.insert(0, str(BASE))

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in [REPORT / '进度.md', Path(_ptp_config.value('input_e4092e248b'))]:
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {now} 《おもちゃ箱の国のアリス》PSP修订：{message}\n')
    print(message, flush=True)
