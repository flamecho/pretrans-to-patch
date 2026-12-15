import argparse
import json
from pathlib import Path


def commands(tree):
    rows = tree['references']['RefIds']
    refs = {row['rid']: row for row in rows}
    if len(refs) != len(rows):
        raise ValueError('Duplicate RID')
    pending = {rid for rid, row in refs.items()
               if row['type']['class'] in ('PrintText', 'AddChoice')}
    for pointer in tree['lines']:
        line = refs[pointer['rid']]['data']
        pointers = line.get('inlinedCommands') or [line.get('command')]
        if line.get('inlinedCommands') and line.get('command'):
            raise ValueError('Mixed command layouts require explicit ordering')
        for command in pointers:
            if not command:
                continue
            rid = command['rid']
            row = refs[rid]
            pending.discard(rid)
            args = {key: (field.get('dynamicValue') or {}).get('ValueText') or field['value']
                    for key, field in row['data'].items()
                    if isinstance(field, dict) and field.get('hasValue')}
            yield [line['lineIndex'], rid, row['type']['class'], args]
    if pending:
        raise ValueError(f'Unreferenced messages: {sorted(pending)}')


def self_test():
    rows = [dict(rid=1, type={'class': 'Line'}, data={'lineIndex': 0, 'command': {'rid': 2}}),
            dict(rid=2, type={'class': 'PrintText'}, data={'Text': {'hasValue': True,
                 'dynamicValue': {'ValueText': '{name}'}, 'value': 'fallback'}}),
            dict(rid=3, type={'class': 'Line'}, data={'lineIndex': 1, 'inlinedCommands': [{'rid': 4}]}),
            dict(rid=4, type={'class': 'AddChoice'}, data={'ChoiceSummary': {'hasValue': True, 'value': 'A'}})]
    tree = {'references': {'RefIds': rows}, 'lines': [{'rid': 1}, {'rid': 3}]}
    if list(commands(tree)) != [[0, 2, 'PrintText', {'Text': '{name}'}], [1, 4, 'AddChoice', {'ChoiceSummary': 'A'}]]:
        raise ValueError('Unexpected command order or values')
    tree['lines'].pop()
    try:
        list(commands(tree))
    except ValueError as error:
        if str(error) == 'Unreferenced messages: [4]':
            return
        raise
    raise ValueError('Missing orphan check')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Naninovel type trees to JSON [stem,lineIndex,rid,class,args] rows on stdout')
    parser.add_argument('trees', type=Path, nargs='*', help='Unity type tree JSON files with unique stems')
    parser.add_argument('--self-test', action='store_true', help='Check synthetic direct, inline and orphan commands')
    options = parser.parse_args()
    if options.self_test:
        self_test()
        print('OK')
    elif not options.trees or len({path.stem for path in options.trees}) != len(options.trees):
        parser.error('Supply one or more trees with unique stems')
    else:
        print(json.dumps([[path.stem, *record] for path in options.trees
                          for record in commands(json.loads(path.read_bytes()))]))
