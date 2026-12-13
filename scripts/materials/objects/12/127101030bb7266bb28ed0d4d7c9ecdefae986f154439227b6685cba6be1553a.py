"""Title-scoped context; originals are immutable and outputs are versioned."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
WORK = Path(__file__).resolve().parent
SKILL = Path.home() / _ptp_config.value('input_6032139780')
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK / 'tools312'), str(WORK)]
import lz4.block
import UnityPy
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
GAME_ROOT = Path(_ptp_config.value('input_0c4f65c747'))
SOURCE = WORK / 'update'
BUILD = WORK / 'build_v010_20261211'
EVIDENCE = BUILD / 'evidence'
PREVIEWS = BUILD / 'previews'
TITLE_ID = '01007FF023A0E000'
PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/'

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def save_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message: str) -> None:
    BUILD.mkdir(exist_ok=True)
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    with (BUILD / 'progress.md').open('a', encoding='utf-8') as stream:
        stream.write(f'- {stamp} {message}\n')
    print(message, flush=True)

def mounted_source():
    import switch_source
    return switch_source.views(GAME_ROOT, Path(_ptp_config.value('input_e986683ba4')))

def stable_objects(env):
    result = {}
    for obj in env.objects:
        key = (obj.assets_file.name, obj.path_id, obj.type.name)
        assert key not in result
        result[key] = obj
    return result

def stage_source(member: str, view, files) -> bytes:
    raw = view.read(*files[member])
    path = SOURCE / member
    if path.exists():
        assert path.read_bytes() == raw, f'Source drift: {member}'
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    return raw
