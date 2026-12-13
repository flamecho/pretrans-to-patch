"""Apply explicit per-record semantic cut decisions to a read-only candidate."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
from pathlib import Path
import re
import sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import reflow_story as native
SOFT = native.SOFT
MACRO = re.compile('<param=[^<>]+>')
TAG = re.compile('<[^<>]+>')
RUBY = native.RUBY
OPEN = set('「『（([【《〈“‘〔〖〘')
CLOSE = set('」』）)]】》〉”’〕〗〙，。、！？：；,.!?;:%％…')

def read(path):
    return [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def js(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def jsonl(path, rows):
    path.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf8')

def key(row):
    return (row['pid'], row['sheet'], row['row'])

def macro_counts(text):
    return collections.Counter(MACRO.findall(text))

def visible(text):
    return native.display(text)

def measure_lines(target, profile, advance):
    current_size = profile['font_size']
    output = []
    for line in SOFT.split(target):
        atoms = native.tokens(line)
        prefix = [f'<size={current_size}>'] if current_size != profile['font_size'] else []
        output.append(sum(native.atom_widths(prefix + atoms, profile, advance)))
        for atom in atoms:
            match = re.fullmatch('<size=([+-]?[0-9.]+)>', atom)
            if match:
                value = match[1]
                current_size = profile['font_size'] + float(value) if value.startswith(('+', '-')) else float(value)
            elif atom == '</size>':
                current_size = profile['font_size']
    return output

def protected_intervals(flat):
    return [(m.start(), m.end()) for pattern in (TAG, RUBY) for m in pattern.finditer(flat)]

def cut_at_markers(flat, markers):
    cuts = []
    for marker in markers:
        assert flat.count(marker) == 1, (marker, flat)
        at = flat.index(marker) + len(marker)
        assert 0 < at < len(flat), (marker, flat)
        assert all((not a < at < b for a, b in protected_intervals(flat))), (marker, flat)
        cuts.append(at)
    assert cuts == sorted(set(cuts)), (markers, flat)
    boundaries = [0] + cuts + [len(flat)]
    return '\\n'.join((flat[a:b] for a, b in zip(boundaries, boundaries[1:])))

def boundary_issues(target, *, empty_tail_allowed=False):
    issues = []
    lines = SOFT.split(target)
    for i in range(len(lines) - 1):
        before = visible(lines[i]).rstrip()
        after = visible(lines[i + 1]).lstrip()
        if not after and empty_tail_allowed:
            continue
        if not before or not after:
            issues.append({'line': i, 'type': 'empty_content_boundary'})
            continue
        if before[-1] in OPEN:
            issues.append({'line': i, 'type': 'opening_mark_at_line_end'})
        if after[0] in CLOSE:
            issues.append({'line': i, 'type': 'closing_or_pause_mark_at_line_start'})
    return issues

def init_native():
    chapter = json.loads((ROOT / 'native_ui/chapter_parsed.json').read_text(encoding='utf8'))
    for row in read(ROOT / 'native_ui/ui_ledger.jsonl'):
        if row['surface'] != 'Param.csv':
            continue
        grid = chapter['grids'][row['grid']]
        header = grid['rows'][grid['header_row']]['cells']
        fields = dict(zip(header, grid['rows'][row['row']]['cells']))
        if fields.get('Label') == 'defaultName_Japanese':
            native.DEFAULTS['name'] = row['target']
        elif fields.get('Label') == 'defaultFamilyName_Japanese':
            native.DEFAULTS['familyName'] = row['target']
    assert set(native.DEFAULTS) == {'name', 'familyName'}
    geometry = json.loads((ROOT / 'font_layout/geometry.json').read_text(encoding='utf8'))
    profiles = {}
    for component in geometry['components']:
        if component['game_object'] == 'MessageText':
            window = next((n for n in component['chain'] if n.startswith('MessageWindow') and n != 'MessageWindowManager'))
            profiles[window] = component
        if component['pid'] == 3943:
            profiles['Selection'] = component
    advance = json.loads((ROOT / 'font_layout/advances_30.json').read_text(encoding='utf8'))['Medium']
    return (profiles, advance)

def main():
    profiles, advance = init_native()
    frozen = {name: sha(ROOT / name) for name in ('story_reflowed.jsonl', 'wrap_phrase_review.jsonl', 'story_intake/story_ledger.jsonl', 'font_layout/geometry.json', 'font_layout/advances_30.json')}
    candidates = read(ROOT / 'wrap_phrase_review.jsonl')
    corpus = read(ROOT / 'story_reflowed.jsonl')
    baseline = read(ROOT / 'story_intake/story_ledger.jsonl')
    numbered = read(HERE / 'numbered_phrase_candidates.jsonl')
    assert len(candidates) == len(numbered) == 471
    assert [key(r) for r in candidates] == [key(r) for r in numbered]
    assert all((a['target'] == b['target'] for a, b in zip(candidates, numbered)))
    cuts = {}
    for line in (HERE / 'manual_cuts.txt').read_text(encoding='utf8').splitlines():
        number, markers = line.split(' ', 1)
        number = int(number)
        assert number not in cuts
        cuts[number] = None if markers == '-' else markers.split('|')
    assert set(cuts) == set(range(1, 472))
    reviews = []
    overrides = []
    errors = []
    for number, row in enumerate(candidates, 1):
        flat = SOFT.sub('', row['target'])
        markers = cuts[number]
        try:
            after = row['target'] if markers is None else cut_at_markers(flat, markers)
            assert SOFT.sub('', after) == flat
            assert len(SOFT.split(after)) == len(SOFT.split(row['source']))
            assert macro_counts(row['source']) == macro_counts(after)
            assert TAG.findall(flat) == TAG.findall(SOFT.sub('', after))
            widths = measure_lines(after, profiles[row['window']], advance)
            assert max(widths) <= profiles[row['window']]['usable_width'] + 0.001, widths
            assert not boundary_issues(after), boundary_issues(after)
            changed = after != row['target']
            before_lines = SOFT.split(row['target'])
            after_lines = SOFT.split(after)
            before_boundaries = [visible(a)[-10:] + '｜' + visible(b)[:10] for a, b in zip(before_lines, before_lines[1:])]
            after_boundaries = [visible(a)[-10:] + '｜' + visible(b)[:10] for a, b in zip(after_lines, after_lines[1:])]
            reason = '逐条审读后将断点移到标点、完整人名/术语之外或完整主语、状语、宾语、并列/因果短语边界；原断点：' + '；'.join(before_boundaries) + '。调整后：' + '；'.join(after_boundaries) if changed else '逐条审读保留：现断点位于完整短语边界，继续挪动会割裂其他语义单位或削弱句意。'
            review = {'number': number, 'pid': row['pid'], 'sheet': row['sheet'], 'row': row['row'], 'source': row['source'], 'before': row['target'], 'after': after, 'reason': reason, 'disposition': 'changed' if changed else 'retained', 'window': row['window'], 'line_widths': widths, 'width_limit': profiles[row['window']]['usable_width']}
            reviews.append(review)
            if changed:
                overrides.append({k: review[k] for k in ('pid', 'sheet', 'row', 'before', 'after', 'reason')})
        except (AssertionError, KeyError) as exc:
            errors.append({'number': number, 'pid': row['pid'], 'row': row['row'], 'markers': markers, 'error': str(exc), 'flat': flat, 'before': row['target']})
    js(HERE / 'decision_validation_errors.json', errors)
    if errors:
        print(json.dumps(errors, ensure_ascii=False, indent=2))
        raise AssertionError(f'{len(errors)} manual cut decisions need adjustment')
    jsonl(HERE / 'overrides.jsonl', overrides)
    jsonl(HERE / 'phrase_reviews.jsonl', reviews)
    js(HERE / 'preliminary_review_status.json', {'status': 'all_phrase_decisions_measured_pass_corpus_audit_pending', 'phrase_rows_reviewed': len(reviews), 'phrase_rows_changed': len(overrides), 'phrase_rows_retained': len(reviews) - len(overrides), 'source_hashes': frozen, 'overrides_sha256': sha(HERE / 'overrides.jsonl'), 'ruby_measurement': 'native fixed12 point size, raw preferredWidth expansion threshold; body spacing uses base size', 'defaults': native.DEFAULTS, 'runtime_tested': False})
    assert frozen == {name: sha(ROOT / name) for name in frozen}
    print(json.dumps({'phrase_reviews': len(reviews), 'overrides': len(overrides), 'retained': len(reviews) - len(overrides), 'all_manual_cuts_measured_within_native_width': True}, ensure_ascii=False))
if __name__ == '__main__':
    main()
