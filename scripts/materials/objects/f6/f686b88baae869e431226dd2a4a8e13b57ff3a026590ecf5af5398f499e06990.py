raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import json
import re
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_6ebf7af270'))
import gstl_native
WORK = Path(_ptp_config.value('input_2569eb5130'))
JP = re.compile('[\\u3040-\\u30ff]')
files = ('strGame.gstr', 'strNameEntry.gstr', 'strOption.gstr', 'strSystem.gstr')
report = {}
for filename in files:
    before = gstl_native.read((WORK / 'unpacked' / 'base_system' / 'DATABASE' / filename).read_bytes())
    after = gstl_native.read((WORK / 'unpacked' / 'patched_system' / 'DATABASE' / filename).read_bytes())
    assert len(before['rows']) == len(after['rows'])
    rows = []
    for a, b in zip(before['rows'], after['rows']):
        assert (a['index'], a['id'], a['key']) == (b['index'], b['id'], b['key'])
        rows.append({'index': b['index'], 'id': b['id'], 'source': a['key'], 'value': b['value'], 'base_value': a['value'], 'value_has_kana': bool(JP.search(b['value'])), 'key_has_kana': bool(JP.search(b['key']))})
    report[filename] = rows
    print(filename, 'rows', len(rows), 'Japanese value rows', sum((r['value_has_kana'] for r in rows)), 'Chinese translated rows', sum((bool(re.search('[\\u3400-\\u9fff]', r['value'])) and (not r['value_has_kana']) for r in rows)))
(WORK / 'gstl_ui_inventory.json').write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding='utf-8')
residual = [(filename, row) for filename, rows in report.items() for row in rows if row['value_has_kana']]
(WORK / 'gstl_ui_residual_japanese.json').write_text(json.dumps(residual, ensure_ascii=True, indent=2), encoding='utf-8')
print('Total Japanese value rows:', len(residual))
