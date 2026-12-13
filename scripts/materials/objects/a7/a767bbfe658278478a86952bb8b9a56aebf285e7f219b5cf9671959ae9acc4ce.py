"""Revisit only nominated mandatory phrase cuts with exact frozen wording."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from layout_story import Metrics, ATOM, wrap

def main():
    rows = load(ANALYSIS / 'story-cells.layout.json')
    nominated = {r['selector'] for r in load(ANALYSIS / 'layout-phrase-review.json')}
    metrics = Metrics()
    cuts = []
    errors = []
    for r in rows:
        if r['selector'] in nominated:
            target, widths, phrase = wrap(r['target_wording'], metrics, r['available_width'], r['max_lines'])
            r['target'] = target
            r['line_widths'] = widths
            cuts.extend(({'selector': r['selector'], **c} for c in phrase))
        if r.get('line_widths') and (max(r['line_widths']) > r['available_width'] or len(r['line_widths']) > r['max_lines']):
            errors.append({'selector': r['selector'], 'widths': r['line_widths']})
    write(ANALYSIS / 'story-cells.layout.json', rows)
    write(ANALYSIS / 'layout-phrase-review.json', cuts)
    write(ANALYSIS / 'layout-errors.json', errors)
    print('Remaining phrase cuts', len(cuts), 'hard', sum((c['rank'] == 4 for c in cuts)), 'errors', len(errors))
    by = {r['selector']: r for r in rows}
    for sel in dict.fromkeys((c['selector'] for c in cuts)):
        print(sel, by[sel]['target_wording'])
if __name__ == '__main__':
    main()
