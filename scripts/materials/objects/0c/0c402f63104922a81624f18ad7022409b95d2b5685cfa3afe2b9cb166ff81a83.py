"""PCSG01049-specific paths and durable progress helpers."""
from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import datetime
import hashlib
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '_pydeps'))
SOURCE_ASSET = ROOT / 'extract/cache/psarc/Media/resources.assets'
SOURCE_DLL = ROOT / 'dec/Media/Managed/Assembly-CSharp.dll'

def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def log(message):
    stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
    for path in (ROOT / 'progress.md', Path(_ptp_config.value('input_400cb7992b'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp}：{message}\n')
    print(message, flush=True)
