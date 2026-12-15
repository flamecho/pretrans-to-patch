"""Group verified Tyrano events. Run --self-test or pass a JSON event array."""
import argparse
import json
from pathlib import Path
from dual_reading import interleave


def render(events):
    groups = []
    previous = None
    for event in events:
        if event['boundary'] not in ('p', 'l', 'glink', 'question'):
            raise ValueError('Fold soft breaks before grouping')
        if previous and previous['boundary'] == 'l':
            if type(event['reset_before']) is not bool:
                raise ValueError('Explicit reset evidence required')
            join = (not event['reset_before'] and event['boundary'] in ('l', 'p')
                    and all(previous[key] == event[key] for key in ('source', 'label', 'visible')))
        else:
            join = False
        if not join:
            groups.append([])
        groups[-1].append(event['output'])
        previous = event
    return interleave(groups)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument('--events', type=Path)
    options.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        sample = [dict(source='demo', label='start', visible='甲', output=text,
                       boundary=boundary, reset_before=text == '丁')
                  for text, boundary in zip('甲乙丙丁戊己庚辛', ['l','p','l','l','p','l','glink','p'])]
        sample[4]['visible'] = '乙'
        lines, layout = render(sample)
        if lines != ['甲','乙','甲乙','丙','丁','戊','己','庚','辛'] or layout['pages'] != [{'segments':[1,2],'merged':3}]:
            raise ValueError('Unexpected projection')
        print('PASS')
    else:
        print(json.dumps(render(json.loads(args.events.read_text(encoding='utf-8-sig'))), ensure_ascii=False))
