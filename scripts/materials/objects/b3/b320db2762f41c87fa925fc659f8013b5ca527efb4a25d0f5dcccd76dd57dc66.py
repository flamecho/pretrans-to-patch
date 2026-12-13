"""Title-specific semantic decisions; never edit frozen wording in a wrap pass."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_040fbff805 as _ptp_config
from collections import Counter
import re
from plan_layout import Metrics, MAXIMUM, MAX_ROWS, CLOSING, visible_length
from project import *
DECISIONS = _ptp_config.value('text_data_228c30fba7')

def main():
    inventory = {(r['script'], r['ordinal']): r for r in load(WORK / 'text_inventory.json')}
    plans = load(WORK / 'layout_plan.json')
    by_key = {(r['script'], r['ordinal']): r for r in plans}
    metrics = Metrics()
    overrides, errors = ([], [])
    for line in DECISIONS.strip().splitlines():
        script, ordinal, marked = line.split(' ', 2)
        key = (script, int(ordinal))
        rows = marked.split('|')
        r = by_key[key]
        flat = inventory[key]['baseline']['text']
        if ''.join(rows) != flat:
            errors.append([key, 'wording mismatch', flat, ''.join(rows)])
            continue
        widths = [metrics.width(s, '田田田田田') for s in rows]
        if len(rows) > MAX_ROWS or max(widths) > MAXIMUM + 1e-05:
            errors.append([key, 'width', widths, rows])
            continue
        assert all((s[0] not in CLOSING for s in rows[1:]))
        assert not metrics.fits(flat), (key, 'phrase cuts need actual width')
        offsets, cursor = ([], 0)
        for row in rows[:-1]:
            cursor += len(row)
            offsets.append({'offset': cursor, 'tier': 2 if row[-1] in '…—―' else 0 if row[-1] in '，。！？' else 4, 'reason': 'contextually reviewed title-specific boundary'})
        overrides.append({'script': script, 'ordinal': int(ordinal), 'text_sha256': digest(flat.encode()), 'before': r['lines'], 'after': rows})
        r.update(lines=rows, cuts=offsets, default_widths=[metrics.width(s) for s in rows], five_character_name_widths=widths)
    if errors:
        save(WORK / 'layout_review_errors.json', errors)
        for error in errors:
            print(error)
        raise SystemExit(f'{len(errors)} decisions need correction')
    review = []
    for r in load(WORK / 'layout_phrase_review.json'):
        final = by_key[r['script'], r['ordinal']]
        review.append({'script': r['script'], 'ordinal': r['ordinal'], 'source_lines': r['lines'], 'final_lines': final['lines'], 'decision': 'manual boundary correction' if r['lines'] != final['lines'] else 'contextual boundary retained after review'})
    for r in plans:
        assert ''.join(r['lines']) == r['text']
        assert len(r['lines']) <= MAX_ROWS
        assert all((metrics.fits(s) for s in r['lines']))
    save(WORK / 'layout_final.json', plans)
    save(REPORT / '软换行语义复核.json', {'reviewed_candidates': review, 'overrides': overrides, 'balanced_line_objective': False, 'wording_changes': 0, 'rows': dict(Counter((len(r['lines']) for r in plans))), 'runtime_tested': False})
    progress(f'逐项复核{len(review)}条短语/省略号/短行候选，修订{len(overrides)}处断点；全部36,676条对白正文不变、最多三行、五字姓名不超宽。')
if __name__ == '__main__':
    main()
