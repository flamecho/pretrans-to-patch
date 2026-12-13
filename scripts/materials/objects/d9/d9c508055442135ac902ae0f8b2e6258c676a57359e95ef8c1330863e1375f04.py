"""Reduce only optional soft breaks to fit the audited actual PB page budget."""
import bisect
import collections
import json
import re
from project import ROOT, load, save, log
from audit_inline_structure import clean_comments
from build_translation_audit import TAG_RE
from plan_layout import Wrapper, source_contexts

def main():
    overflows = load(ROOT / 'build/native_cumulative_overflows.json')
    records = list(map(json.loads, (ROOT / 'translation/frozen_records.jsonl').read_text(encoding='utf8').splitlines()))
    by_record = {r['record']: r for r in records}
    plans = {r['record']: r for r in load(ROOT / 'build/script_layout_plan.json')}
    inventory = {r['path_id']: r for r in load(ROOT / 'extract/textasset_inventory_by_id.json')}
    by_asset = collections.defaultdict(list)
    for r in records:
        if 'asset_id' in r:
            by_asset[r['asset_id']].append(r)
    wrapper = Wrapper(records)
    path = ROOT / 'translation/cumulative_row_limits.json'
    limits = load(path) if path.exists() else {}
    review = []
    for over in overflows:
        page = over['final']
        assert max(page['measured']) <= page['width'] + 0.01, page
        excess = len(page['lines']) - page['maxrows']
        assert excess > 0
        pid = page['asset_id']
        raw = __import__('pathlib').Path(inventory[pid]['path']).read_bytes().decode('utf8')
        cleaned = clean_comments(raw)
        breaks = [m.start() for m in TAG_RE.finditer(cleaned) if re.match('</?([\\w]+)', m.group())[1] == 'pb']
        contexts = source_contexts(raw, by_asset[pid])
        ids = [r['record'] for r in by_asset[pid] if r['kind'] == 'body' and bisect.bisect_right(breaks, r['spans'][0][0]) == page['page'] and (contexts[r['record']] == page['kind'])]
        while excess > 0:
            options = []
            for rid in ids:
                p, r = (plans[rid], by_record[rid])
                old_count = len(p['lines'])
                blank_rows = sum((len(b['lines']) for b in p['blank_lines']))
                minimum = len(p['blank_lines']) + 1
                for count in range(max(minimum, old_count - excess), old_count):
                    lines, cuts = wrapper.wrap(r['target'], p['width'], count, p['size'], optional=False, minimum_rows=minimum)
                    if lines is not None:
                        reduction = old_count - len(lines)
                        options.append((len(cuts), -reduction, rid, lines, cuts, blank_rows))
                        break
            assert options, ('No lossless native-page reflow possible', pid, page['page'], ids, excess)
            _, neg_reduction, rid, lines, cuts, blanks = min(options)
            before = plans[rid]['lines']
            plans[rid]['lines'] = lines
            limit = len(lines) + blanks
            limits[str(rid)] = limit
            excess += neg_reduction
            review.append({'asset_id': pid, 'native_page': page['page'], 'record': rid, 'before': before, 'after': lines, 'maxrows_including_internal_blanks': limit, 'phrase_cuts': cuts, 'reason': 'same PB page retains text across wait; also count external fullwidth blank lines'})
    save(path, limits)
    save(ROOT / 'build/cumulative_row_limit_review.json', review)
    log(f'累计页高已为{len(review)}条正文减少可选软换行；冻结译文、控制码、原生留白及点击页界不变，待重建回读。')
if __name__ == '__main__':
    main()
