"""Paths and bounded progress records for Captivation's Kiss only."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import sys
W = Path(__file__).resolve().parent
SKILLS = Path(_ptp_config.value('input_fa0089fb56'))
S = SKILLS / 'pretrans-to-patch/dependencies/python'
sys.path[:0] = [str(W / 'deps'), str(S / 'cp313-win_amd64'), str(S / 'py3-none-any'), str(SKILLS / 'vn-custom-bytecode-text/scripts')]
TZ = timezone(timedelta(hours=8))
ROOT = W / 'source/romfs'
TITLE_ID = '0100E92025CF4000'
PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/'
PATCH = Path(_ptp_config.value('input_d424f32291'))
DONOR = Path(_ptp_config.value('input_38d5042066'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf8')

def progress(message):
    now = datetime.now(TZ).isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_733043f0af')).open('a', encoding='utf8') as f:
        f.write(f'\n- {now} NS《魔界王子 魔性の口づけ》{message}\n')
    print(now, message, flush=True)
