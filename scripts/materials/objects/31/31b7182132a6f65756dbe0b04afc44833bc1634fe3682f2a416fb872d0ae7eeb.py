"""Freeze Water's actual typed shared/display table with exact-source reuse."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime
import hashlib
import json
import re
WORK = Path(__file__).resolve().parents[1]
REPORT = Path(_ptp_config.value('input_cc6091d92e'))
OUT = REPORT / 'agent_native'
CONTROL = re.compile('@(?:#[0-9a-fA-F]{6}|\\d{2}|[A-Z]{2})|%[sd]')

def main():
    source = json.loads((OUT / 'shared-source.json').read_text(encoding='utf-8'))['rows']
    old = {}
    evidence = []
    for title in ('Earth', 'Wind', 'Fire'):
        path = REPORT.parent / f'Solomon_{title}_PSP_汉化_20261206/translation-frozen.json'
        evidence.append({'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        for row in json.loads(path.read_text(encoding='utf-8')):
            if row['kind'] != 'message':
                old.setdefault(row['source'], []).append(row['target_frozen'])
    direct = _ptp_config.value('direct_a8e282c1fa')
    rows = []
    for i, (text, attribute) in enumerate(source):
        if text in direct:
            target = direct[text]
            why = 'Direct Water terminology alignment with matching scenario context by current assistant.'
        else:
            candidates = set(old.get(text, []))
            assert len(candidates) == 1, (i, text, candidates)
            target = next(iter(candidates))
            why = 'Exact Japanese source reused from reviewed same-series shared UI; no row-number matching.'
        assert CONTROL.findall(text) == CONTROL.findall(target), i
        rows.append({'kind': 'shared_visible_candidate', 'index': i, 'source': text, 'attribute': attribute, 'target_frozen': target, 'provenance': why})
    assert len(rows) == 209
    (OUT / 'translation-ui-frozen.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'ui-repertoire.txt').write_text(''.join(sorted(set(''.join((r['target_frozen'] for r in rows))) - set('\r\n\t\x00'))), encoding='utf-8')
    (OUT / 'ui-provenance.json').write_text(json.dumps({'rows': len(rows), 'references': evidence, 'direct_terms': direct, 'dynamic_template_index': 0, 'default_name_index': 28, 'native_helper': '0x12dc searches shared0 then substitutes saved name; default getter0x1980c reads shared28', 'native_keyboard': 'Three original 170-byte CP932 pages at VA0x8e572,0x8e61d,0x8e6c8 retained; glyph coverage required', 'runtime_tested': False}, ensure_ascii=False, indent=2), encoding='utf-8')
    line = f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')}{_ptp_config.value('text_data_3127cea201')}"
    for path in (OUT / 'progress.md', REPORT / '进度.md', Path(_ptp_config.value('input_b39d73ca0f'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    print(json.dumps({'ui': len(rows), 'output': str(OUT / 'translation-ui-frozen.json')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
