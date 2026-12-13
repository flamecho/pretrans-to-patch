"""Title-scoped paths and read-only/native-format helpers."""
import _ptp_source_config_ddac50ad89 as _ptp_config
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
TOOLS = ROOT / 'tools'
sys.path.insert(0, str(TOOLS))
from stcm_typed_rewrite import u
from ghp_stcm_rewrite import layout
TITLE = '010035001D1B2000'
BUILD_ID = '83A298C6E57520BBB7347CF7BCFB449DDBF3A4E5000000000000000000000000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
BASE = WORK / 'baseline/payload' / PREFIX
MARKERS = ('~BP~', '~BC~')
CONTROL = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|#n')
KANA = re.compile('[ぁ-ゖァ-ヺ]')

def font_helper(name):
    """Load guarded helpers without colliding with historical _lib packages."""
    key = 'beasts_refresh_' + name
    if key not in sys.modules:
        path = Path(_ptp_config.value('input_f49390b74f')) / (name + '.py')
        spec = importlib.util.spec_from_file_location(key, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        spec.loader.exec_module(module)
    return sys.modules[key]

def load(path):
    return json.loads(Path(path).read_text('utf-8'))

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def progress(message):
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_36c41ed621')).open('a', encoding='utf-8') as f:
        f.write(f'\n- {stamp}：《猛獣たちとお姫様》{message}\n')
    (WORK / 'current_progress.txt').write_text(stamp + ' ' + message + '\n', encoding='utf-8')
    print(message, flush=True)

def literal(raw, field):
    if field < 0 or field + 16 > len(raw):
        return None
    kind, words, one, length = (u(raw, field + i * 4) for i in range(4))
    if kind != 0 or one != 1 or words * 4 != length or (not 0 < length <= len(raw) - field - 16):
        return None
    data = raw[field + 16:field + 16 + length]
    if b'\x00' not in data:
        return None
    text, tail = data.split(b'\x00', 1)
    if any(tail):
        return None
    try:
        value = text.decode('utf-8')
    except UnicodeDecodeError:
        return None
    if any((ord(c) < 32 for c in value)):
        return None
    return value

def command_strings(raw, address, parameters):
    result = []
    for index in range(parameters):
        field = u(raw, address + 12 + index * 12)
        if not address + 12 + parameters * 12 <= field < address + u(raw, address + 8):
            continue
        value = literal(raw, field)
        if value is not None:
            result.append((index, field, value))
    return result

def flat(text):
    return text.replace('#n', '')

def unmark(text):
    for marker in MARKERS:
        text = text.replace(marker, '')
    return text
