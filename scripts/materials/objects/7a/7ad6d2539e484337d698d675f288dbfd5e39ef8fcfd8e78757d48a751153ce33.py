"""Version-locked fresh raster and lossless-wrap release adapters."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from pathlib import Path
import sys
BASE = Path(_ptp_config.value('input_90d223e7d6'))
WRAP = Path(_ptp_config.value('input_2b5f865cea'))
FONT_WORK = Path(_ptp_config.value('input_fcac526102'))
sys.path.insert(0, str(BASE))
from project import *
from verify_release_current import MemoryCpk, PREFIX, TITLE, BUILD, IPS
from font_format import read_font, utf8key, decode
import zipfile
TASK = Path(__file__).resolve().parent
REPORT_DIR = ROOT / '解析报告/忍び恋うつつ_NS_统一字库重新栅格化_20261206'
identity = json.loads((BASE / 'source_identity.json').read_text('utf-8'))
FONT_SOURCE = Path(identity['previous_patch']['path'])
FONT_SOURCE_SHA = identity['previous_patch']['sha256']
TEXT_SOURCE = Path(json.loads((WRAP / 'release_final.json').read_text('utf-8'))['archive'])
TEXT_SOURCE_SHA = '358edab74d5d94bc65837497061de24cb4f54ceda5d3ae4cd22bf5c8e893e3da'
FONT_PATH = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
FONT_SHA = '2d73eea94ad808999d90c0000c239a84a33b09d4bc6ab6c5b8bbf1eda8a7fc8b'
OUT = TEXT_SOURCE.parent / '[NS-JP]忍び、恋うつつ_v1.1.3_统一原中文字体_重新栅格化_补译软换行_静态待验收_20261206.zip'
MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')

def save(name, value):
    return dump(name, value, TASK)

def record(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp}《忍び、恋うつつ NS》{message}\n'
    for path in (TASK / 'progress.md', REPORT_DIR / '进度.md', Path(_ptp_config.value('input_7fd55e745e'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as handle:
            handle.write(line)
    print(message, flush=True)

def expanded(text, stress=False):
    return text.replace('#Name[1]', '某' * 5 if stress else '片桐').replace('#Name[2]', '某' * 5 if stress else '枫')

def measure(text, font, stress=False):
    value = MACRO.sub('', expanded(text, stress)).replace('\t', '')
    pen = right = 0.0
    for char in value:
        row = font['glyphs'][font['mapping'][utf8key(char)]]
        right = max(right, pen + row['width'] * 35 / row['height'])
        pen += (row['width'] - 10) * 35 / row['height']
    return right

def fingerprint(row):
    return sha(struct.pack('<2I', row['width'], row['height']) + row['bytes'])
