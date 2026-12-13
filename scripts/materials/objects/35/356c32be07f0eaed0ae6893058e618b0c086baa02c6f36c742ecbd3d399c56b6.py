import _ptp_source_config_943f422ec3 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import sys
WORK = Path(__file__).resolve().parent

def log(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S +08:00')
    entry = f'\n- {stamp} NS《闇色の魔珠》：{text}\n'
    for path in (WORK / '进度.md', Path(_ptp_config.value('input_2ac475bddc'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(entry)
    print(entry.strip(), flush=True)
if __name__ == '__main__':
    log(sys.argv[1])
