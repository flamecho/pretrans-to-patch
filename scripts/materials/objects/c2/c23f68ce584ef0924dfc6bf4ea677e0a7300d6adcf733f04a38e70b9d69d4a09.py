"""Paths and append-only progress for the patcher presentation revision."""
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
WORK = Path(__file__).resolve().parent
BASE = WORK.parent / 'revision_v012'
REPORT = Path(_ptp_config.value('input_82667b3da1'))
SOURCE = Path(_ptp_config.value('input_3e93f2bb9c'))
DEST = Path(_ptp_config.value('input_2e5c63a4ed'))

def record(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp} PSP《スカーレッドライダーゼクス STARDUST LOVERS》：{text}\n'
    for path in (REPORT / '进度.md', REPORT.parent / '进度.md', Path(_ptp_config.value('input_90172412fb'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
