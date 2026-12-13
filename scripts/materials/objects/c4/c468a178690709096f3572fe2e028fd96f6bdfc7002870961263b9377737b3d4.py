raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import json
import re
from prepare_bws_translation import translation_table
from audit_yamiiro import yami
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_35f438efb4')
db, = Path(_ptp_config.value('input_d0a35a8c9f')).glob('*闇色の魔珠*.zip')
tx, norm = translation_table(db)
data = json.loads((w / 'text_positions.json').read_text('utf-8'))
names = set()
for r in data['segments']:
    s = r['text']
    body = yami.strip_name(s)
    prefix = s[:-len(body)] if body else ''
    if prefix:
        names.add(prefix.strip('@'))
for s in sorted(names):
    if not re.search('[゠-ヿ]', s):
        continue
    examples = sorted([(k, list(v)) for k, v in tx.items() if s in k], key=lambda x: len(x[0]))[:3]
    print(s, json.dumps(examples, ensure_ascii=False))
