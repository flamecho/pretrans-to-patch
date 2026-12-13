"""Durable records for this active project; never alter original inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import datetime
import hashlib
import json
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
STATE = WORK / 'intake/project.json'
REPORT = Path(json.loads(STATE.read_text(encoding='utf-8'))['report'])
PROGRESS = Path(_ptp_config.value('input_a5970a2ad6'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
    text = f'\n- {now}《今宵 綺龍・千影・雪之丞 NS》{message}\n'
    with PROGRESS.open('a', encoding='utf-8') as f:
        f.write(text)
    with (REPORT / '制作进度.md').open('a', encoding='utf-8') as f:
        f.write(text)
    print(message, flush=True)

def update_state(**values):
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
    for path in (STATE, REPORT / '项目状态.json'):
        state = json.loads(path.read_text(encoding='utf-8'))
        state.update(last_update=now, **values)
        save_json(path, state)
