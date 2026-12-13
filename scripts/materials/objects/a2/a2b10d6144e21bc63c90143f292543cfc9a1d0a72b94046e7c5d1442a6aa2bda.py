"""Version-locked font correction using the user-named v1.0.0 package."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from pathlib import Path
import sys
BASE = Path(_ptp_config.value('input_21eeef6eec'))
WRAP = Path(_ptp_config.value('input_ee93ff3fce'))
sys.path.insert(0, str(BASE))
from project import *
from verify_release_current import MemoryCpk, PREFIX, TITLE, BUILD, IPS
from font_format import read_font, utf8key
import zipfile
TASK = Path(__file__).resolve().parent
REPORT_DIR = ROOT / '解析报告/忍び恋うつつ_NS_v100原字库恢复_补译软换行_20261206'
identity = json.loads((BASE / 'source_identity.json').read_text('utf-8'))
FONT_SOURCE = Path(identity['previous_patch']['path'])
FONT_SOURCE_SHA = identity['previous_patch']['sha256']
TEXT_SOURCE = Path(json.loads((WRAP / 'release_final.json').read_text('utf-8'))['archive'])
TEXT_SOURCE_SHA = '358edab74d5d94bc65837497061de24cb4f54ceda5d3ae4cd22bf5c8e893e3da'
OUT = FONT_SOURCE.parent / '[NS-JP]忍び、恋うつつ_v1.1.2_恢复v1.0.0原字库_补译软换行_静态待验收_20261206.zip'

def save(name, value):
    return dump(name, value, TASK)

def record(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp}《忍び、恋うつつ NS》{message}\n'
    for path in (TASK / 'progress.md', REPORT_DIR / '进度.md', Path(_ptp_config.value('input_96cb20dd92'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as handle:
            handle.write(line)
    print(message, flush=True)

def measure(text, font, stress=False):
    pen = right = 0.0
    for atom in re.findall('#[A-Za-z]+\\[[^\\]]*\\]|.', text, re.S):
        if atom == '#Name[1]':
            value = '某' * 5 if stress else '片桐'
        elif atom == '#Name[2]':
            value = '某' * 5 if stress else '枫'
        elif atom.startswith('#') or atom == '\t':
            value = ''
        else:
            value = atom
        for char in value:
            glyph = font['glyphs'][font['mapping'][utf8key(char)]]
            right = max(right, pen + glyph['width'] * 35 / glyph['height'])
            pen += (glyph['width'] - 10) * 35 / glyph['height']
    return right
