"""Inspect one decoded BEAST-style Story/Talk JSON table, emitting indexed JSON lines."""
import argparse
import json
import re
from pathlib import Path


PROFILE = dict(first='かずは', last='香月', senders=['九条 獅子央', '熊谷 千歳', '鷹宮 京介', '五月女 史狼', '九条 佑兎'])


def project(text, profile, empty=False):
    if empty:
        text, count = re.subn(r'"(Story|Talk)"\s*:\s*\](?=\s*}\s*$)', r'"\1":[]', text)
        if count != 1:
            raise ValueError('Expected one confirmed empty placeholder')
    data = json.loads(text)
    table, = set(data).intersection(('Story', 'Talk'))
    rows = data[table]
    if not isinstance(rows, list):
        raise ValueError('Array required')
    targets = {row['story_id'] for row in rows} if table == 'Story' else set()
    for index, row in enumerate(rows):
        if table == 'Story' and row['method'] == 'SELECT':
            if row['message']:
                raise ValueError('Unexpected SELECT message')
            fields = ['select_1', 'select_2']
            if any(row[key + '_next'] not in targets for key in fields):
                raise ValueError('Unresolved choice')
            speaker = ''
        elif table == 'Story':
            if row['method'] not in ('NORMAL', 'W-NORMAL', 'W-LEFT', 'W-RIGHT'):
                raise ValueError(row['method'])
            speaker = row['name'].replace('私', profile['first'])
            fields = ['message']
        else:
            if re.fullmatch(r'called|\[(stamp|image):[^\]]+\]', row['message']):
                yield dict(index=index, control=row)
                continue
            sender = int(row['chara_id'])
            if not 0 <= sender <= len(profile['senders']):
                raise ValueError(sender)
            speaker = profile['senders'][sender - 1] if sender else ''
            fields = ['message']
        for field in fields:
            value = row[field]
            if not value.strip():
                raise ValueError(index)
            for token in ('やよい', '名前', '緒方', '苗字', '名字'):
                value = value.replace('【' + token + '】', profile['first' if token in ('やよい', '名前') else 'last'])
            yield dict(index=index, field=field, raw=row, speaker=speaker, text=speaker + value)


def test():
    profile = dict(first='名', last='姓', senders=['甲'])
    rows = [dict(method='W-LEFT', story_id='1', name='私', message='私と【名字】【名前】', select_2='undefined'),
            dict(method='SELECT', story_id='2', message='', select_1='右', select_2='左', select_1_next='1', select_2_next='1')]
    assert [item['text'] for item in project(json.dumps(dict(Story=rows)), profile)] == ['名私と姓名', '右', '左']
    talk = [dict(chara_id='0', message='【2章】'), dict(chara_id='1', message='例'), dict(message='called')]
    assert [item.get('text') for item in project(json.dumps(dict(Talk=talk)), profile)] == ['【2章】', '甲例', None]
    assert not list(project('{"Talk":]}', profile, True))
    print('PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--input', type=Path, help='UTF-8 JSON from a single TextAsset')
    action.add_argument('--template', action='store_true', help='Print the profile JSON')
    action.add_argument('--self-test', action='store_true', help='Run synthetic fixtures')
    parser.add_argument('--config', type=Path, help='Override the built-in profile')
    parser.add_argument('--empty', action='store_true', help='Only for a verified missing opening bracket on an empty array')
    args = parser.parse_args()
    if args.self_test:
        test()
    elif args.template:
        print(json.dumps(PROFILE, ensure_ascii=False))
    else:
        config = json.loads(args.config.read_text(encoding='utf-8-sig')) if args.config else PROFILE
        for record in project(args.input.read_text(encoding='utf-8-sig'), config, args.empty):
            print(json.dumps(record, ensure_ascii=False))
