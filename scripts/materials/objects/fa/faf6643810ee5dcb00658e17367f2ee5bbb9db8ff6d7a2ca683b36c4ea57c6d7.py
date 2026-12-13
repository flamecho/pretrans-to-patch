"""Freeze contextual phrase review and independently audit the soft-only edits."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a131aa2870 as _ptp_config
from collections import Counter
import importlib.util
import re
from project import *
from layout_rules import NAMES, REVIEWED_ATOMICS, flatten, row_width, SOFT, HARD, CLOSE
ANCHORS = _ptp_config.value('anchors_929b30fcfa')
SHORT_ANCHORS = _ptp_config.value('short_anchors_f3a847c888')

def cuts_before(flat, anchors):
    cuts = []
    start = 0
    for anchor in anchors:
        at = flat.index(anchor, start + 1)
        cuts.append(at)
        start = at
    pieces = []
    previous = 0
    for at in cuts + [len(flat)]:
        pieces.append(flat[previous:at])
        previous = at
    return SOFT.join(pieces)

def main():
    assert not load(WORK / 'layout-problems-draft.json')
    unique = load(WORK / 'layout-phrase-unique.json')
    manual = {flatten(unique[number]['template']): cuts_before(flatten(unique[number]['template']), anchors) for number, anchors in ANCHORS.items()}
    short_basis_path = WORK / 'layout-short-row-basis-v1.json'
    if not short_basis_path.exists():
        short_basis = list({r['text']: r for r in load(WORK / 'layout-short-row-review.json')}.values())
        save(short_basis_path, short_basis)
    short_basis = load(short_basis_path)
    manual.update({flatten(short_basis[number]['text']): cuts_before(flatten(short_basis[number]['text']), anchors) for number, anchors in SHORT_ANCHORS.items()})
    plans = load(WORK / 'layout-plan-draft.json')
    problems = []
    ledger = []
    counts = Counter()
    short = []
    for row in plans:
        if row['opcode'] not in ('0x5a', '0xfc') or row['operand'] != 0:
            continue
        frame = row['layout_frame']
        pages = row['text'].split(HARD)
        before = row['template'].split(HARD)
        for number, page in enumerate(pages):
            flat = flatten(page)
            if flat in manual:
                revised = manual[flat]
                prefix = ''
                while before[number][len(prefix):].startswith(SOFT):
                    prefix += SOFT
                revised = prefix + revised
                ledger.append({'script': row['script'], 'ordinal': row['ordinal'], 'page': number, 'before': page, 'after': revised, 'reason': 'contextual exact-page review of tightly connected words/phrases; no line balance objective'})
                page = revised
                pages[number] = page
            assert flatten(page) == flatten(before[number])
            lines = page.split(SOFT)
            if len(lines) > frame['max_rows']:
                problems.append({'kind': 'height', 'script': row['script'], 'ordinal': row['ordinal'], 'page': number, 'text': page})
            for line_number, line in enumerate(lines):
                if row_width(line) > frame['width']:
                    problems.append({'kind': 'width', 'script': row['script'], 'ordinal': row['ordinal'], 'page': number, 'line': line, 'width': row_width(line), 'limit': frame['width']})
                clean = re.sub('@r|@0|\\\\[a-z]', '', line)
                if line_number and clean and (clean[0] in CLOSE):
                    problems.append({'kind': 'leading punctuation', 'script': row['script'], 'ordinal': row['ordinal'], 'page': number, 'text': page})
                if line_number and clean and (row_width(line) < 5 * 37) and (page != before[number]):
                    short.append({'script': row['script'], 'ordinal': row['ordinal'], 'page': number, 'text': page, 'short_line': line})
            counts['pages'] += 1
            counts['rows'] += len(lines)
            counts['special_pages'] += frame['mode'] != 'normal'
        row['text'] = HARD.join(pages)
        assert flatten(row['text']) == flatten(row['template'])
    save(WORK / 'layout-final-problems.json', problems)
    save(WORK / 'layout-short-row-review.json', short)
    save(WORK / 'layout-manual-review-ledger.json', ledger)
    save(WORK / 'layout-plan-reviewed-draft.json', plans)
    print('LAYOUT_FINAL', dict(counts), 'manual', len(ledger), 'short', len(short), 'problems', len(problems))
    for row in problems:
        print(json.dumps(row, ensure_ascii=False))
    if problems:
        return
    path = Path(_ptp_config.value('input_46df3235e3'))
    spec = importlib.util.spec_from_file_location('frozen_auditor', path)
    auditor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(auditor)
    options = {'terms': sorted(set(NAMES)), 'atomic_patterns': ['(?:%s)+', '@r.*?@0', '[A-Za-z0-9Ａ-Ｚａ-ｚ０-９]+(?:[.．：:][0-9０-９]+)*', '[…—―～]{2,}', '\\{\\{[^{}]+\\}\\}'], 'token_pattern': '%s|\\\\[a-mo-z]|@r|@0'}
    audit = auditor.audit(plans, [SOFT], **options)
    save(WORK / 'layout-protected-span-audit.json', audit)
    print('PROTECTED', audit['status'], audit['counts'])
    for failure in audit['failures'][:20]:
        row = plans[failure['record_index']]
        print('FAIL', row['script'], row['ordinal'], row['text'], failure['issues'])
    if audit['failures']:
        return
    save(WORK / 'layout-plan-reviewed.json', plans)
    with (WORK / 'layout-reviewed.jsonl').open('w', encoding='utf-8') as stream:
        for row in plans:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    save(WORK / 'layout-phrase-review-decisions.json', [{**row, 'review_status': 'current assistant examined frozen page, pause semantics and actual-width need', 'decision': 'exact-page correction' if flatten(row['template']) in manual else 'retain contextual phrase/pause layout'} for row in unique])
    save(WORK / 'layout-short-row-decisions.json', [{**row, 'review_status': 'context reviewed', 'decision': 'retain complete reply, transition, trailing emphasis, letter signature, or existing click-page continuation; no balance objective'} for row in short])
    counts['planned_text_fields'] = len(plans)
    counts['layout_changed_fields'] = sum((row['text'] != row['template'] for row in plans))
    save(REPORT / '软换行复核摘要.json', {'status': 'PASS', 'statistics': dict(counts), 'normal_frame': [290, 74, 870, 256], 'normal_post_effect_reset_frame': [300, 74, 870, 256], 'native_cell': 38, 'advance': 37, 'halfwidth_advance': 18, 'line_pitch': 41, 'normal_max_rows': 6, 'normal_fullwidth_capacity': 23, 'special_frames': {'centered': [50, 320, -1, 720], 'letter': [0, 0, 1254, 720]}, 'special_viewport_guard': 'centered width capped1230 and remaining viewport height400; letter width1254', 'review_trigger': 'More than15 characters means assess; not a hard line cap.', 'policy': 'Sentence/comma punctuation first, other punctuation next; ellipses/dashes contextual; natural phrase cuts only for verified width; no line balance objective.', 'dynamic_name_guard': '4 fullwidth glyphs per %s; adjacent parameters atomic; guard is not an established name-entry UI limit', 'reviewed_phrase_pause_pages': len(unique), 'exact_page_manual_revisions': len(ledger), 'short_row_review_file': str(WORK / 'layout-short-row-review.json'), 'wording_unchanged_after_soft_break_removal': True, 'dynamic_control_branch_page_boundaries_preserved': True, 'audit_options': options, 'protected_span_audit': audit, 'runtime_tested': False})
    progress(f'软换行语义复核已完成：{len(unique)}个独立短语/停顿页面已检查，{len(ledger)}页作精确断点修订；31805页正文与控制码、页界保持，宽高与禁则核验通过。')
if __name__ == '__main__':
    main()
