"""Bounded closeout progress receipts; never runs a build or a deletion."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a1a52ea8d4 as _ptp_config
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time
HERE = Path(__file__).resolve().parent
deadline = time.monotonic() + 4 * 60 * 60
while time.monotonic() < deadline:
    time.sleep(100)
    try:
        state = json.loads((HERE / 'progress-state.json').read_text('utf-8-sig'))
        if state.get('stop'):
            break
        stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
        line = f"\n- {stamp}《ソラユメ》验收归档仍在进行：{state['phase']}。成品保护要求保持；未启动游戏。\n"
        for path in [HERE / '进度.md', Path(_ptp_config.value('input_588d9c7395'))]:
            with path.open('a', encoding='utf-8') as stream:
                stream.write(line)
    except (OSError, ValueError, KeyError):
        continue
