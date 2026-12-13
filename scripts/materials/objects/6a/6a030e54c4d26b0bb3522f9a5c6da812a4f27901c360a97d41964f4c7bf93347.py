"""Bounded progress logging only; performs no resource edits or game launches."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2e42e111e8 as _ptp_config
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time
HERE = Path(__file__).resolve().parent
limit = time.monotonic() + 4 * 60 * 60
while time.monotonic() < limit:
    time.sleep(100)
    try:
        state = json.loads((HERE / 'progress-state.json').read_text('utf-8-sig'))
        if state.get('stop'):
            break
        stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
        approved = '字体预览已获确认，最终补丁尚未验收' if state.get('font_approved') else '字体预览尚未确认，未制作新补丁'
        line = f"\n- {stamp} 《戦場の円舞曲 NS》{state['phase']}。{approved}，runtime_tested:false。\n"
        for path in (HERE / '进度.md', Path(_ptp_config.value('input_0ebba7eb69'))):
            with path.open('a', encoding='utf-8') as stream:
                stream.write(line)
    except (OSError, ValueError, KeyError):
        continue
