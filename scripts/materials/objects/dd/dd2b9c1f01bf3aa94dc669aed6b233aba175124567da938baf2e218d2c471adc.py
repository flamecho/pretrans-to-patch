"""Durable status records for the two-title compatibility revision."""
import _ptp_source_config_51ff48bfbb as _ptp_config
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_6f54374fc4'))
INPUT = Path(_ptp_config.value('input_6995b58c21'))
SKILL = Path(_ptp_config.value('input_f263b92f3a'))

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def record(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp} PSP AAA两作兼容性修订：{message}\n'
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_99a16355f5'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)

def stage(message, done=False):
    save(REPORT / '当前阶段.json', {'message': message, 'done': done, 'runtime_tested': False})
    record(message)
if __name__ == '__main__':
    while not (REPORT / '停止进度记录.flag').exists():
        state = REPORT / '当前阶段.json'
        if state.exists():
            current = json.loads(state.read_text('utf-8'))
            if current.get('done'):
                break
            record('进行中：' + current['message'])
        for _ in range(24):
            if (REPORT / '停止进度记录.flag').exists():
                break
            time.sleep(5)
