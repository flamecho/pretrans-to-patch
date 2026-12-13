"""Paths and append-only progress for the patcher presentation revision."""
import _ptp_source_config_6ea5c80753 as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
WORK = Path(__file__).resolve().parent
BASE = WORK.parent / 'revision_v012'
REPORT = Path(_ptp_config.value('input_6b03691cf6'))
SOURCE = Path(_ptp_config.value('input_543dd2769b'))
DEST = Path(_ptp_config.value('input_7773772cf7'))

def record(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp} PSP《スカーレッドライダーゼクス STARDUST LOVERS》：{text}\n'
    for path in (REPORT / '进度.md', REPORT.parent / '进度.md', Path(_ptp_config.value('input_3bead98f62'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
