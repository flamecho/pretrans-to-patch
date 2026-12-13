"""Change only the 13 lines made too wide by corrected Latin metrics."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_6ea5c80753 as _ptp_config
import hashlib
import json
import re
from intake import WORK, REPORT, record
from build_font import encode

def main():
    path = WORK / 'translation_layout.json'
    old = json.loads(path.read_text('utf-8'))
    baseline = json.loads((WORK.parent / 'translation_layout.json').read_text('utf-8'))
    assert old == baseline
    mapping = json.loads((WORK / 'glyph_map.json').read_text('utf-8'))
    advances = json.loads((WORK / 'native_advances.json').read_text('utf-8'))
    edits = _ptp_config.value('edits_25e764b241')
    failures = json.loads((REPORT / '旧换行新字宽初检.json').read_text('utf-8'))['failures']
    assert set(edits) == {(r['file'].rsplit('/', 1)[-1], r['pool_offset']) for r in failures}
    changes = []
    tokens = lambda t: re.findall('@(?:Vs\\d{2}|Y\\d{4}|[IPSK])', t)
    for row, before in zip(old['records'], baseline['records']):
        key = (row['file'].rsplit('/', 1)[-1], row['pool_offset'])
        if key in edits:
            new = edits[key]
            assert new.replace('@L', '') == row['target_wrapped'].replace('@L', '')
            assert tokens(new) == tokens(row['target_wrapped'])
            changes.append({'file': row['file'], 'pool_offset': row['pool_offset'], 'before': row['target_wrapped'], 'after': new, 'reason': 'Corrected native Latin advance requires semantic reflow'})
            row['target_wrapped'] = new
        else:
            assert row['target_wrapped'] == before['target_wrapped']
        metrics = []
        for page in row['target_wrapped'].split('@P'):
            page_lines = []
            for line in page.split('@L'):
                visible = re.sub('@(?:Y\\d{4}|[IPSK])', '', line)
                if not visible:
                    continue
                parts = re.split('(@Vs\\d{2})', visible)
                size = sum((10 if re.fullmatch('@Vs\\d{2}', p) else len(encode(p, mapping)) for p in parts))
                width = sum((90 if re.fullmatch('@Vs\\d{2}', p) else sum((advances[c] for c in p)) for p in parts))
                if row['modes'] != ['LABEL']:
                    assert size <= 42 and width <= row['width'], (key, visible, width, size)
                metrics.append({'text': visible, 'bytes_worst_name': size, 'advance_worst_name': width})
                page_lines.append(visible)
            if row['modes'] != ['LABEL'] and '@S' not in page:
                assert len(page_lines) <= (12 if row['modes'] == ['NOVEL'] else 3), key
        row['metrics'] = metrics
        assert row['target_wrapped'].replace('@L', '') == row['target_frozen'].replace('@L', '')
    assert len(changes) == 13
    old['report'].update({'status': 'PASS_STATIC_LAYOUT', 'font_revision': '0.1.1', 'changed_wrap_records': 13, 'frozen_ledger_sha256': hashlib.sha256((WORK / 'translation_ledger.json').read_bytes()).hexdigest(), 'over_budget_pages': [], 'all_other_soft_wraps_preserved': True})
    path.write_text(json.dumps(old, ensure_ascii=False, indent=2), 'utf-8')
    (REPORT / '换行修订核验.json').write_text(json.dumps({'status': 'PASS', 'changed_records': changes, 'all_10904_flattened_text_identical': True, 'native_ledger_unchanged': True, 'other_10891_wraps_identical': True, 'runtime_tested': False}, ensure_ascii=False, indent=2), 'utf-8')
    (WORK / 'wrap_decisions.json').write_text('[]', 'utf-8')
    record(_ptp_config.value('text_data_73a470f53e'))
    print('PASS_13_WRAP_REVISIONS_TEXT_UNCHANGED')
if __name__ == '__main__':
    main()
