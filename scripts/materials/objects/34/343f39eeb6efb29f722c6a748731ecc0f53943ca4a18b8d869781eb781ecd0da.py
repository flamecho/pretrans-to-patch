"""Apply contextual decisions to the actual v1.1.0 message identities."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_2b5cb54eee'))
from wrap_common import *
from review_layout import measure, kind, valid_cut, WIDTH, CONTROLS
import collections
import gzip
import re
CHANGES = _ptp_config.value('changes_e821903b44')
KEEP_REASONS = _ptp_config.value('keep_reasons_eafbef6566')
DUPLICATES = {16231: 1615, 24684: 3087, 31396: 9789, 32466: 15708, 33227: 19256, 34458: 26032, 35022: 27990, 35297: 28392, 35512: 28673}
SPECIAL_NOTES = _ptp_config.value('special_notes_1ce6b88d40')
TERMS = _ptp_config.value('terms_4d33c17089')

def cuts_of(text):
    result = []
    position = 0
    lines = text.split('\\')
    for left, right in zip(lines, lines[1:]):
        position += len(left)
        result.append((position, kind(left, right)))
    return result

def short_rows(text):
    return collections.Counter((line for line in text.split('\\') if measure(line) <= 112))

def main():
    rows = json.loads(gzip.decompress((WORK / 'baseline-pages.json.gz').read_bytes()))
    by_id = {r['ordinal']: r for r in rows}
    changed = dict(CHANGES)
    reasons = dict(KEEP_REASONS)
    for repeated, original in DUPLICATES.items():
        assert by_id[repeated]['frozen'] == by_id[original]['frozen']
        if original in changed:
            changed[repeated] = changed[original]
        if original in reasons:
            reasons[repeated] = reasons[original]
    counts = collections.Counter()
    audit = []
    internal = []
    specials = []
    changed_rows = []
    new_shorts = []
    for r in rows:
        original = r['baseline']
        target, decision = changed.get(r['ordinal'], (original, None))
        flat = r['frozen']
        assert target.replace('\\', '') == flat == original.replace('\\', '')
        assert [(i, c) for i, c in enumerate(flat) if c in '&' + CONTROLS] == [(i, c) for i, c in enumerate(target.replace('\\', '')) if c in '&' + CONTROLS]
        lines = target.split('\\')
        assert 1 <= len(lines) <= 3 and all(lines)
        widths = [measure(line) for line in lines]
        assert max(widths) <= WIDTH, (r['ordinal'], lines, widths)
        cuts = cuts_of(target)
        for cut, category in cuts:
            assert valid_cut(flat, cut), (r['ordinal'], target, cut)
            for term in TERMS:
                for match in re.finditer(re.escape(term), flat):
                    assert not match.start() < cut < match.end(), (r['ordinal'], term)
            for match in re.finditer('[Ａ-Ｚａ-ｚ０-９A-Za-z0-9]+|……+|——+|――+', flat):
                assert not match.start() < cut < match.end(), (r['ordinal'], match.group())
        old_cuts = cuts_of(original)
        if any((k == 'internal' for _, k in old_cuts)):
            assert r['ordinal'] in changed or r['ordinal'] in reasons, r['ordinal']
            internal.append({**r, 'target': target, 'changed': target != original, 'decision': decision or reasons[r['ordinal']], 'widths': widths, 'whole_width': measure(flat), 'contextually_reviewed': True})
        for cut, category in old_cuts:
            if category == 'special':
                specials.append({'ordinal': r['ordinal'], 'file': r['file'], 'message_index': r['message_index'], 'frozen_sha256': sha(flat.encode('utf8')), 'baseline': original, 'target': target, 'old_cut': cut, 'contextually_reviewed': True, 'decision': SPECIAL_NOTES.get(r['ordinal'], '停顿连接完整话题、从句或叙事补充，字宽与三行上限均满足，保留原有语义停顿。')})
        r['wrapped'] = target
        counts['pages'] += 1
        counts['evaluated_over_15'] += len(flat.replace('#', '')) > 15
        counts['rows_' + str(len(lines))] += 1
        counts['soft_breaks'] += len(cuts)
        counts['changed_pages'] += target != original
        counts['added_breaks'] += len(set((c for c, _ in cuts)) - set((c for c, _ in old_cuts)))
        counts['removed_breaks'] += len(set((c for c, _ in old_cuts)) - set((c for c, _ in cuts)))
        for _, category in cuts:
            counts['cut_' + category] += 1
        record = {'ordinal': r['ordinal'], 'file': r['file'], 'message_index': r['message_index'], 'frozen_sha256': sha(flat.encode('utf8')), 'baseline': original, 'target': target, 'lines': lines, 'widths_name6': widths, 'widths_default': [measure(line, '纮可') for line in lines], 'cuts': cuts, 'flattened_exact': True}
        audit.append(record)
        if target != original:
            record['reason'] = decision
            changed_rows.append(record)
            added_short = short_rows(target) - short_rows(original)
            if added_short:
                new_shorts.append({**record, 'new_short_rows': list(added_short.elements()), 'contextually_reviewed': True})
    assert len(internal) == 38 and len(specials) == 140
    assert set(changed) == {r['ordinal'] for r in rows if r['wrapped'] != r['baseline']}
    with gzip.open(WORK / 'reviewed-pages.json.gz', 'wt', encoding='utf8') as stream:
        json.dump(rows, stream, ensure_ascii=False, separators=(',', ':'))
    with gzip.open(WORK / 'layout-audit.json.gz', 'wt', encoding='utf8') as stream:
        json.dump(audit, stream, ensure_ascii=False, separators=(',', ':'))
    save(REPORT / 'internal-contextual-decisions.json', internal)
    save(REPORT / 'special-contextual-decisions.json', specials)
    save(REPORT / 'changed-page-decisions.json', changed_rows)
    save(REPORT / 'new-short-row-review.json', new_shorts)
    summary = {'created_at': now(), 'baseline': str(BASELINE), 'baseline_sha256': BASELINE_SHA, 'counts': dict(counts), 'internal_baseline_pages_reviewed': len(internal), 'special_baseline_cuts_reviewed': len(specials), 'new_short_row_pages_reviewed': len(new_shorts), 'maximum_measured_line_width': max((max(a['widths_name6']) for a in audit)), 'width_budget': WIDTH, 'custom_name_budget': 6, 'max_rows': 3, 'policy': 'Incremental contextual review. Existing sound layout retained. Sentence/comma before phrase fallbacks. Fifteen is evaluation only. No line balancing.', 'native_geometry': {'viewport': [960, 544], 'ordinary_origin': [115, 414], 'glyph_top': 404, 'glyph_quad_height': 36, 'line_pitch': 43, 'third_row_bottom': 526, 'fourth_row_bottom': 569, 'tracking': -8, 'width_formula': 'sum(glyph_width - 8) + 8', 'width_note': '815 is the inherited conservative budget. Viewport minus origin is845. The30-pixel margin is not a proven serialized inner-margin field.', 'auto_wrap': False}, 'runtime_tested': False}
    save(REPORT / 'layout-plan-summary.json', summary)
    (WORK / 'changed-pages-review.txt').write_text('\n\n'.join((f"{r['ordinal']} {r['file']} [{r['message_index']}]\n" + '原排 ' + r['baseline'].replace('\\', ' / ') + '\n' + '调整 ' + r['target'].replace('\\', ' / ') + '\n' + str(r['widths_name6']) + '\n' + r['reason'] for r in changed_rows)), encoding='utf8')
    progress(f"38页句中断行与140处省略号/破折号断点复核完成，调整{counts['changed_pages']}页，新增断点{counts['added_breaks']}处、撤回{counts['removed_breaks']}处；35,372页去除软换行后正文逐字一致，最大行宽{summary['maximum_measured_line_width']}，最多三行。")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
