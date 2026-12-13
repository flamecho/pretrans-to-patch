"""Append bounded task-local progress receipts while the active phase runs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_06afedc74d as _ptp_config
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time
WORK = Path(__file__).resolve().parent
STATE = WORK / 'PROGRESS_STATE.json'
LOG = Path(_ptp_config.value('input_725201ad1b'))
deadline = time.monotonic() + 3 * 60 * 60
while time.monotonic() < deadline:
    time.sleep(110)
    try:
        state = json.loads(STATE.read_text('utf-8'))
    except (OSError, ValueError):
        continue
    if state.get('stop'):
        break
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    recent = sorted((p for p in WORK.rglob('*.json') if '.venv' not in p.parts), key=lambda p: p.stat().st_mtime, reverse=True)[:2]
    receipt = '、'.join((str(p.relative_to(WORK)) for p in recent))
    line = f"\n- {stamp}《ソラユメ》阶段记录：{state['phase']}。该阶段仍在进行，最近检查记录：{receipt}。未启动游戏；尚未最终验收。\n"
    with LOG.open('a', encoding='utf-8') as stream:
        stream.write(line)
