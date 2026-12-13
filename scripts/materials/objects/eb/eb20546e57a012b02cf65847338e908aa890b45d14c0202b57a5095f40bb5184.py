import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
ROOT = Path(__file__).parent

def record(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    item = f'\n\n## {stamp} — 雅恋 月詠の夢 PC 汉化\n' + text.replace('\\n', '\n') + '\n'
    for p in (ROOT / 'PROGRESS.md', Path(_ptp_config.value('input_71c4ba649c'))):
        with p.open('a', encoding='utf-8') as f:
            f.write(item)
if __name__ == '__main__':
    import sys
    record(sys.argv[1])
