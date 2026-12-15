"""Project Haruka 7 actor labels or ETB mapping rows to JSON lines."""
import argparse
import json
import struct
from pathlib import Path

TEMPLATE = {'hero': 1201, 'npc20': 1347, 'quote': True}


def actor_name(data, strings, number, event, config):
    if number == 0 or (number == 40 and event.startswith('イベント・戦闘_主人公_')):
        return strings[config['hero']]
    if not 1 <= number <= 207:
        return ''
    start = 44040 + 112 * (number - 1) if number < 20 else 47880 + 20 * (number - 20)
    ident, full, reading, short = struct.unpack_from('<4I', data, start)
    if ident != number:
        raise ValueError('Unexpected actor layout')
    slot = short if number < 20 else full
    if number == 20:
        slot = config['npc20']
        if slot not in (short, full):
            raise ValueError('Unexpected actor 20 slot')
    name = strings[slot]
    return '' if name in ('ダミー', '予備') else name


def project(row, config):
    text = row['text']
    if (config['quote'] and row.get('line') and row['prefix'] and text
            and row['calls'][0]['kind'] == '正文' and text[0] not in '（('
            and not (text.startswith('「') and text.endswith('」'))):
        return dict(row, text='「' + text + '」', added_quotes=True)
    return row


def test():
    data = bytearray(47900)
    struct.pack_into('<4I', data, 47880, 20, 1345, 7092, 1347)
    assert actor_name(data, {1347: '別名'}, 20, '', TEMPLATE) == '別名'
    assert actor_name(data, {1201: '主人公'}, 40, 'イベント・戦闘_主人公_攻撃', TEMPLATE) == '主人公'
    row = dict(line=1, prefix='甲', calls=[dict(kind='正文')], text='「例」だ。')
    quoted = project(row, TEMPLATE)
    assert quoted['text'] == '「「例」だ。」' and project(quoted, TEMPLATE) == quoted
    for text in ('（心声)', '(心声）', '「例」'):
        assert project(dict(row, text=text), TEMPLATE)['text'] == text
    assert project(dict(row, prefix=''), TEMPLATE)['text'] == row['text']
    assert project(dict(row, calls=[dict(kind='选项')]), TEMPLATE)['text'] == row['text']
    print('OK')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--describe', action='store_true')
    mode.add_argument('--self-test', action='store_true')
    mode.add_argument('--mapping', type=Path, help='UTF-8 JSONL with line, prefix, text and calls; output to stdout')
    mode.add_argument('--actors', nargs=2, type=Path, metavar=('CONSTDATA', 'CONSTSTRING_JA'))
    parser.add_argument('--config', type=Path, help='UTF-8 JSON matching --describe')
    options = parser.parse_args()
    if options.describe:
        print(json.dumps(TEMPLATE))
    elif options.self_test:
        test()
    else:
        config = json.loads(options.config.read_text(encoding='utf8')) if options.config else TEMPLATE
        if options.mapping:
            with options.mapping.open(encoding='utf-8-sig') as stream:
                for raw in stream:
                    print(json.dumps(project(json.loads(raw), config), ensure_ascii=False))
        else:
            data, table = (path.read_bytes() for path in options.actors)
            strings = [item.decode('cp932') for item in table.split(b'\0')]
            for number in range(208):
                print(json.dumps([number, actor_name(data, strings, number, '', config)], ensure_ascii=False))
