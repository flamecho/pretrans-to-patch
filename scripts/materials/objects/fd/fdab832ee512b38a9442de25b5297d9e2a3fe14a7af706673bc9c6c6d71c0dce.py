"""Read-only inventory for the user's five screenshot regressions."""
import json
import re
from collections import Counter
from pathlib import Path
W = Path(__file__).resolve().parents[1]
A = W / 'audit'

def read(p):
    return json.loads(p.read_text('utf-8-sig'))

def main():
    plan = read(A / 'story_soft_wrap_plan_20261204_r6.json')
    donors = {x['location']: x for x in read(A / 'story_translation_match_audit_20261204.json')['proposals']}
    scenes = {}
    prefixes, dashes, shortlines = ([], [], [])
    for x in plan['items']:
        m = re.fullmatch('(.+?):(.*):texts\\[(\\d+)\\]', x['location'])
        if not m:
            continue
        f, lab, i = (m[1], m[2], int(m[3]))
        if f not in scenes:
            scenes[f] = {s['label']: s for s in read(W / 'plain/scenario_psb' / f'{f}.json')['scenes']}
        row = scenes[f][lab]['texts'][i]
        target = x['target'].replace('\n', '')
        q = re.match('^([^「『“\\n]{1,18})([「『“])', target)
        if q and row[2].lstrip().startswith(('「', '『', '“')):
            prefixes.append({'location': x['location'], 'speaker': row[0], 'nameplate': row[1], 'source': row[2], 'target': target, 'prefix': q[1], 'donor': donors.get(x['location'])})
        runs = list(re.finditer('[―—─]+', target))
        if any((len(z[0]) != 2 or z[0][0] == '─' for z in runs)):
            dashes.append({'location': x['location'], 'source': row[2], 'target': target, 'runs': [z[0] for z in runs]})
        lines = x['target'].split('\n')
        if len(lines) > 1 and any((len(re.sub('\\$[A-Za-z_.]+;', '名', ln).strip('「」『』“”。，！？…—― ')) <= 2 for ln in lines)):
            shortlines.append({'location': x['location'], 'source': row[2], 'target': x['target'], 'width': x.get('line_widths'), 'reason': x.get('semantic_review_reason')})
    out = {'status': 'READ_ONLY_INVENTORY', 'prefix_count': len(prefixes), 'prefix_counts': dict(Counter((p['prefix'] for p in prefixes))), 'prefixes': prefixes, 'unusual_dash_records': dashes, 'shortline_records': shortlines}
    p = A / 'user_feedback_text_inventory_20261204_r1.json'
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in out.items() if k not in ('prefixes', 'unusual_dash_records', 'shortline_records')}, ensure_ascii=False))
    print('DASHES', len(dashes), 'SHORTLINES', len(shortlines))
    for x in prefixes[:12]:
        print('PREFIX', json.dumps(x, ensure_ascii=False))
    for x in dashes:
        print('DASH', json.dumps(x, ensure_ascii=False))
if __name__ == '__main__':
    main()
