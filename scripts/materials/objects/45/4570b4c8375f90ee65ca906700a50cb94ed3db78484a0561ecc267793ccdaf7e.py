"""Append accurate project progress without changing release state implicitly."""
import _ptp_source_config_a7e7690570 as _ptp_config
from datetime import datetime, timezone, timedelta
from pathlib import Path
import argparse
import json
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_a08607d77b'))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('message')
    parser.add_argument('--phase')
    args = parser.parse_args()
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text(encoding='utf-8-sig'))
    state['updated_at'] = now
    if args.phase:
        state['phase'] = args.phase
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_b33d0d13bb'))):
        with path.open('a', encoding='utf-8') as handle:
            handle.write(f'\n- {now} 《おもちゃ箱の国のアリス》PSP：{args.message}\n')
    print(now, args.message)
if __name__ == '__main__':
    main()
