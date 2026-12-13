raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
from gstl_native import read
from prepare_bws_translation import translation_table, norm
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_a53db8ca84')
root = w / 'ui_source'
database, = Path(_ptp_config.value('input_372d6adbb0')).glob('*Glass Heart Princess*.zip')
exact, normalized = translation_table(database)
out = []
for filename in ('strSystem.gstr', 'strNameEntry.gstr', 'strGame.gstr', 'strKeyHelp.gstr', 'strOption.gstr'):
    for row in read((root / filename).read_bytes())['rows']:
        source = row['value']
        values = exact.get(source) or normalized.get(norm(source)) or set()
        target = next(iter(values)) if len(values) == 1 else None
        out.append({'file': filename, **row, 'translation': target, 'origin': '现有本作NS人工译文' if target else None})
        print(filename, row['key'], repr(source), '->', repr(target))
(w / 'ui_targets_initial.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
