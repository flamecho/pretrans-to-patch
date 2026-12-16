"""Group one decoded STCM2 member. Each JSON record needs op and, for inline fields, value."""
import argparse
import json
from pathlib import Path

PROFILE = dict(message=210, wait=211, name=212, choice=231, title=216)


def group(rows, profile):
    index = 0
    while index < len(rows):
        row = rows[index]
        opcode = row['op']
        start = index
        index += 1
        if opcode == profile['name']:
            if index == len(rows) or rows[index]['op'] != profile['message'] or 'value' not in rows[index]:
                raise ValueError(f'Unresolved speaker at {start}')
        elif opcode == profile['message']:
            if 'value' not in row:
                yield dict(kind='reference', index=start)
                continue
            while index < len(rows) and rows[index]['op'] == opcode and 'value' in rows[index]:
                index += 1
            text = ''.join(item['value'] for item in rows[start:index])
            speaker = rows[start-1]['value'] if start and rows[start-1]['op'] == profile['name'] else ''
            following = rows[index]['op'] if index < len(rows) else None
            yield dict(kind='message' if text else 'empty', indices=list(range(start, index)),
                       speaker=speaker, text=text, next_op=following, review=following != profile['wait'])
        elif opcode in (profile['choice'], profile['title']):
            yield dict(kind='choice' if opcode == profile['choice'] else 'title', index=start, text=row['value'])


def test():
    rows = [dict(op=212, value='甲'), dict(op=210, value='前'), dict(op=210, value='後'),
            dict(op=1), dict(op=210, value='別'), dict(op=211), dict(op=231, value='選択'),
            dict(op=210), dict(op=210, value=''), dict(op=211)]
    result = list(group(rows, PROFILE))
    assert [item['kind'] for item in result] == ['message', 'message', 'choice', 'reference', 'empty']
    assert result[0]['text'] == '前後' and result[0]['speaker'] == '甲' and result[0]['review']
    assert not result[1]['speaker'] and not result[1]['review']
    print('PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--input', type=Path, help='Single JSON array of decoded instructions')
    actions.add_argument('--template', action='store_true', help='Print SLPM_550.53 opcode profile')
    actions.add_argument('--self-test', action='store_true', help='Run synthetic fixtures')
    parser.add_argument('--config', type=Path, help='JSON opcode profile')
    args = parser.parse_args()
    if args.self_test:
        test()
    elif args.template:
        print(json.dumps(PROFILE))
    else:
        config = json.loads(args.config.read_text(encoding='utf-8-sig')) if args.config else PROFILE
        for record in group(json.loads(args.input.read_text(encoding='utf-8-sig')), config):
            print(json.dumps(record, ensure_ascii=False))
