"""Apply manually reviewed phrase boundaries, proving exact flattened wording."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from layout_story import Metrics, ATOM, wrap

def main():
    rows = load(ANALYSIS / 'story-cells.layout.json')
    overrides = load(ROOT / 'layout_manual_cuts.json')
    metrics = Metrics()
    audit = []
    left = []
    errors = []
    for row in rows:
        if row['selector'] not in overrides:
            continue
        original = row['target_wording'].replace('\n', '').replace('\r', '')
        ends = []
        cursor = 0
        for marker in overrides[row['selector']]:
            index = original.find(marker, cursor)
            assert index >= 0, (row['selector'], marker)
            end = index + len(marker)
            if end < len(original):
                ends.append(end)
            cursor = end
        boundaries = [0] + ends + [len(original)]
        parts = [original[a:b] for a, b in zip(boundaries, boundaries[1:])]
        lines = []
        for part in parts:
            if not part:
                continue
            target, widths, remaining = wrap(part, metrics, row['available_width'], 1)
            lines.extend(target.split('\n'))
            left.extend(({'selector': row['selector'], **cut} for cut in remaining))
        target = '\n'.join(lines)
        assert target.replace('\n', '') == original
        row['target'] = target
        row['line_widths'] = [metrics.width(ATOM.findall(line)) for line in lines]
        audit.append({'selector': row['selector'], 'markers': overrides[row['selector']], 'target': target, 'wording_sha256': sha(original.encode('utf8')), 'line_widths': row['line_widths'], 'review': 'Manual source-context/punctuation/phrase review; no line balancing'})
    for row in rows:
        if row.get('line_widths') and (max(row['line_widths']) > row['available_width'] or len(row['line_widths']) > row['max_lines']):
            errors.append({'selector': row['selector'], 'widths': row['line_widths'], 'maximum_rows': row['max_lines']})
    write(ANALYSIS / 'story-cells.layout.json', rows)
    write(ANALYSIS / 'layout-manual-review.json', audit)
    write(ANALYSIS / 'layout-remaining-phrase-cuts.json', left)
    write(ANALYSIS / 'layout-errors.json', errors)
    report = load(ANALYSIS / 'layout-report.json')
    report.update(manually_reviewed_rows=len(audit), phrase_boundaries_to_review=len(left), errors=len(errors))
    write(ANALYSIS / 'layout-report.json', report)
    print('Reviewed rows', len(audit), 'remaining cuts', left, 'errors', errors)
if __name__ == '__main__':
    main()
