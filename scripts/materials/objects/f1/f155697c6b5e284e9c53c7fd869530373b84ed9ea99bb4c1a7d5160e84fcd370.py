raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import gzip, json, sys
from pathlib import Path
p = Path(_ptp_config.value('input_fb865daa75'))
src = json.loads(gzip.decompress((p / 'source_messages.json.gz').read_bytes()))
zh = json.loads(gzip.decompress((p / 'baseline_messages.json.gz').read_bytes()))
for a, b in zip(src, zh):
    if '�' in b['text'] or '�' in b['name']:
        print(json.dumps({'source': a, 'baseline': b}, ensure_ascii=False))
sys.path.insert(0, _ptp_config.value('input_83e75561d8'))
from digit_ui_zh import UI_TRANSLATIONS
print('UI replacements', [(k, v) for k, v in UI_TRANSLATIONS.items() if '�' in v])
