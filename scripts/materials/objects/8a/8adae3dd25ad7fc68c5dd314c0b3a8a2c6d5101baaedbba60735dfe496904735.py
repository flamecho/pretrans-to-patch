"""Review real Br/Next page groups and explicit message-window transitions."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from layout_story import Metrics, ATOM, wrap
from copy import deepcopy
import re

def native_lines(text, metrics, width):
    expanded = ''.join((metrics.expand(a) if a != '\n' else '\n' for a in re.findall('<[^>]*>|[^\\r]', text)))
    lines = []
    for part in expanded.split('\n'):
        current = ''
        for char in part:
            if current and metrics.width(list(current + char)) > width:
                lines.append(current)
                current = ''
            current += char
        lines.append(current)
    return lines

def main():
    rows = load(ANALYSIS / 'story-cells.layout.json')
    previous = deepcopy(rows)
    backup = ANALYSIS / 'story-cells.layout.v2-before-page-review.json'
    if not backup.exists():
        write(backup, previous)
    by = {r['selector']: r for r in rows}
    original = {r['selector']: r for r in previous}
    metrics = Metrics()
    ending = Metrics()
    supplementary = load(ANALYSIS / 'supplementary-cells.prepared.json')
    endroll = {r['key']: r['target_wording'] for r in supplementary if r['sheet'] == 'EndrollTbl{}'}
    ending.macros.update({'tempString': '彬彬有礼', 'tempString2': '彬彬有礼', 'tempString3': '彬彬有礼', 'tempString4': endroll['result_1'] + '雷哈特名字。', 'tempString5': endroll['result_3'], 'tempString6': endroll['result_6']})
    windows = {}
    for g in load(ANALYSIS / 'utage/object_796.json')['importGridList']:
        sheet = g['name'].split(':')[-1]
        h = g['rows'][0]['strings']
        current = 'MessageWindow'
        for raw in g['rows'][1:]:
            if raw['isEmpty'] or raw['isCommentOut']:
                continue
            cells = dict(zip(h, raw['strings']))
            if cells.get('WindowType'):
                current = cells['WindowType']
            sel = f"{sheet}:{raw['rowIndex']}"
            if sel in by:
                windows[sel] = current
    cuts = []
    for row in rows:
        if row['kind'] == 'input_question':
            continue
        full = windows[row['selector']] == 'MessageWindowFull'
        width, maximum = (970, 14) if full else (935, 4)
        if row['layout'] != ('full' if full else 'normal'):
            target, _, phrase = wrap(row['target_wording'], metrics, width, maximum)
            row.update(target=target, layout='full' if full else 'normal', available_width=width, available_height=590 if full else 160, max_lines=maximum)
            cuts.extend(({'selector': row['selector'], **c} for c in phrase))
    assert not cuts, ('New phrase cuts need review', cuts)
    groups = load(ANALYSIS / 'layout-page-groups-candidates.json')
    report = []
    issues = []
    for group in groups:
        items = [by[sel] for sel in group]
        full = all((windows[sel] == 'MessageWindowFull' for sel in group))
        width, maximum = (970, 14) if full else (935, 4)
        active_metrics = ending if group[0] == 'ED:2449' else metrics

        def assemble():
            return ''.join((r['target'] + ('\n' if r['page_control'] == 'Br' else '') for r in items))
        text = assemble()
        rendered = native_lines(text, active_metrics, width)
        if len(rendered) > maximum:
            flat = []
            ownership = []
            for index, item in enumerate(items):
                for atom in ATOM.findall(item['target_wording']):
                    flat.append(atom)
                    ownership.append(index)
                if item['page_control'] == 'Br':
                    flat.append('\n')
                    ownership.append(None)
            pending = []
            segments = []
            start = 0
            for index, atom in enumerate(flat + ['\n']):
                if atom == '\n':
                    segments.append((start, index))
                    start = index + 1
            outputs = [''] * len(items)
            for start, end in segments:
                segment = ''.join(flat[start:end])
                if any((active_metrics.width([a]) > width for a in flat[start:end])):
                    output, phrase = (segment, [])
                else:
                    output, _, phrase = wrap(segment, active_metrics, width, 1)
                pending.extend(phrase)
                cursor = start
                for atom in re.findall('<[^>]*>|[^\\r]', output):
                    if atom == '\n':
                        assert cursor > start
                        outputs[ownership[cursor - 1]] += '\n'
                    else:
                        assert flat[cursor] == atom
                        outputs[ownership[cursor]] += atom
                        cursor += 1
                assert cursor == end
            for item, target in zip(items, outputs):
                item['target'] = target
            text = assemble()
            rendered = native_lines(text, active_metrics, width)
            if pending:
                issues.append({'group': group, 'phrase_cuts': pending})
        if len(rendered) > maximum:
            issues.append({'group': group, 'line_count': len(rendered), 'maximum': maximum, 'rendered': rendered})
        report.append({'selectors': group, 'window': 'full' if full else 'normal', 'line_count': len(rendered), 'maximum': maximum, 'native_auto_wrap': True, 'rendered_stress_lines': rendered})
    alternatives = [endroll['result_2'], endroll['result_3'], endroll['result_4'] + '闲养终生' + endroll['result_5']]
    assert max(alternatives, key=len) == endroll['result_3']
    for row in rows:
        assert row['target'].replace('\r', '').replace('\n', '') == row['target_wording'].replace('\r', '').replace('\n', '')
        if row['kind'] != 'input_question':
            m = ending if row['selector'].startswith('ED:245') else metrics
            row['line_widths'] = [m.width(ATOM.findall(part)) for part in row['target'].split('\n')]
            row['native_stress_line_count'] = len(native_lines(row['target'], m, row['available_width']))
            if row['native_stress_line_count'] > row['max_lines']:
                issues.append({'selector': row['selector'], 'native_lines': row['native_stress_line_count'], 'maximum': row['max_lines']})
    write(ANALYSIS / 'story-cells.layout.json', rows)
    write(ANALYSIS / 'layout-page-review.json', {'groups': report, 'issues': issues, 'new_phrase_cuts': cuts, 'changed_fields': [{'selector': r['selector'], 'before': original[r['selector']]['target'], 'after': r['target']} for r in rows if r['target'] != original[r['selector']]['target']], 'window_metadata_corrections': sum((r.get('layout') != original[r['selector']].get('layout') for r in rows)), 'methods': [2986, 2987, 3027, 2477, 2487, 2509, 2511, 2604], 'limit': 'CPU static proof; conditional body inclusion conservatively accumulated; no target code executed', 'runtime_tested': False})
    print('Page groups', len(report), 'window metadata corrections', sum((r.get('layout') != original[r['selector']].get('layout') for r in rows)), 'target changes', sum((r['target'] != original[r['selector']]['target'] for r in rows)), 'issues', len(issues))
    for issue in issues:
        print(issue)
if __name__ == '__main__':
    main()
