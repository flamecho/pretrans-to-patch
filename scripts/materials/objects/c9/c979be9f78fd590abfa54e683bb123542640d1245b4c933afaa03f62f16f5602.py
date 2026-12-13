raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
import sys
ROOT = Path(__file__).parent
SKILL = Path(_ptp_config.value('input_6dcc5b06e2'))
sys.path[:0] = [str(ROOT), str(ROOT / 'dependencies'), str(SKILL / 'scripts'), _ptp_config.value('input_e729ea42bc'), str(SKILL / 'dependencies/python/cp313-win_amd64')]
BUILD = ROOT / 'build_v1_0_1'
BUILD.mkdir(exist_ok=True)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def file_digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def record(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S +08:00')
    note = f'\n\n### {stamp} · Period Cube PSV 字体修订制作\n{message}\n'
    for path in (ROOT / '进度.md', Path(_ptp_config.value('input_64d740aa37'))):
        with path.open('a', encoding='utf-8') as output:
            output.write(note)
    print(message, flush=True)
