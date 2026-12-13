from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import json
import re
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_894d993dae'))
from bws_gbnl import read
WORK = Path(_ptp_config.value('input_736ff1cfb3'))
JP = re.compile('[\\u3040-\\u30ff]')
files = ('dbExChapterJump.gbin', 'dbExChapterJumpChara.gbin', 'dbExChapterJumpText.gbin', 'dbHint.gbin', 'dbOptionVoice.gbin', 'dbSwitchTxt.gbin')
report = {}
for filename in files:
    base_path = WORK / 'unpacked' / 'base_system' / 'DATABASE' / filename
    patched_path = WORK / 'unpacked' / 'patched_system' / 'DATABASE' / filename
    if not base_path.exists() or not patched_path.exists():
        continue
    base = read(base_path.read_bytes())
    patched = read(patched_path.read_bytes())
    jp_values = [v for v in patched['values'] if JP.search(v['text'])]
    rows = []
    for item in patched['values']:
        rows.append({'row': item['row'], 'column': item['column'], 'text': item['text'], 'japanese': bool(JP.search(item['text']))})
    report[filename] = {'base_fields': len(base['values']), 'patched_fields': len(patched['values']), 'japanese_active_fields': len(jp_values), 'rows': rows}
    print(filename, 'base', len(base['values']), 'patched', len(patched['values']), 'Japanese active', len(jp_values))
(WORK / 'changed_gbnl_inventory.json').write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding='utf-8')
