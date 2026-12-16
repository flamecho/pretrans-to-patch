import argparse
import hashlib
import json
import struct
import subprocess
from collections import defaultdict
from pathlib import Path

SOURCE = '31d165c5123c8497c5da89a099083643a8558e9e2376af6c9d1b6e0384fb1c0c'
ASAR = '3db0f6125bb6dbab6262c4af07e170947650b7242a47fcb9a9415307957ac81c'
RESULT = '55d98102b9a49af575be1f09de0721310991e358da0e76ab22eb4281fa2ecd21'
ORDER = ('name plo mae4 mae4_1 mae5 mae6 mae7 mae8 ten4 ten5 ten6 ten7 ten8 aku4 aku4_1 '
         'aku5 aku6 aku7 aku8 taketaku4 taketaku5 take5 taku5 taketaku6 take6 taku6 take7 '
         'take8 takuto7 takuto8 kyoutuu9').split()
ORDER += [route + suffix for route in ('mae', 'ten', 'aku', 'take', 'taku')
          for suffix in ('9_1', '9_2', 'bad', 'ed', 'oma1', 'oma2')]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def members(tree, prefix=''):
    for name, info in tree['files'].items():
        if 'files' in info:
            yield from members(info, prefix + name + '/')
        else:
            yield int(info['offset']), info['size'], prefix + name


def prepare(args):
    if digest(args.source.read_bytes()) != SOURCE:
        raise ValueError('unrecognized RAR')
    data = subprocess.check_output([args.seven, 'e', '-so', args.source.resolve(), '-ir!app.asar'])
    if digest(data) != ASAR:
        raise ValueError('ASAR mismatch')
    _, head, _, length = struct.unpack_from('<4I', data)
    tree = json.loads(data[16:16 + length])
    args.output.mkdir()
    cursor = head + 8
    for offset, size, name in sorted(members(tree)):
        if offset + head + 8 != cursor:
            raise ValueError(name)
        if (name.startswith('data/scenario/') and name.endswith('.ks')) or name == 'tyrano/plugins/kag/kag.parser.js':
            path = args.output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(data[cursor:cursor + size])
        cursor += size
    if cursor != len(data):
        raise ValueError('trailing data')


def project(file, rows, aliases):
    aliases = aliases.copy()
    macro = script = False
    speaker, body, parts, prompt = None, '', [], []
    labels = {row['pm']['label_name'] for row in rows if row['name'] == 'label'}
    for row in rows:
        tag, params, line = row['name'], row['pm'], row['line0'] + 1
        if file == 'taku5.ks' and line > 44:
            break
        if tag in ('macro', 'endmacro'):
            macro = tag == 'macro'
        if tag in ('iscript', 'endscript'):
            script = tag == 'iscript'
        if macro or script:
            continue
        if tag == 'chara_new' and 'jname' in params:
            aliases[params['name']] = params['jname']
        elif tag in aliases:
            speaker = dict(name=aliases[tag], source=row)
        elif tag == 'ptext' and file == 'name.ks':
            prompt.append(row)
            if len(prompt) <= 2:
                yield params['text'], [row], row, None, None
            if len(prompt) == 5:
                yield ''.join(item['pm']['text'].replace('&sf.name', '柚巴') for item in prompt[2:]), prompt[2:], row, None, None
        elif tag == 'text' and not (line == 1 and row['val'] == 'start'):
            body += row['val']
            parts.append(row)
        elif tag == 'emb' and params['exp'] == 'sf.name':
            body += '柚巴'
            parts.append(row)
        elif tag == 'r' and body:
            parts.append(row)
        elif tag in ('p', 'l', 'pcm'):
            if body:
                text = body.strip()
                if (file, line) in [('maeed.ks', 97), ('ten8.ks', 1298)]:
                    text += '」'
                if (file, line) == ('ten5.ks', 140):
                    text = text.replace('王」』」', '王』」')
                if (file, line) == ('taketaku6.ks', 1583):
                    text = text.removesuffix('」')
                yield (speaker['name'] if speaker else '') + text, parts, row, speaker, None
                body, parts = '', []
            if tag == 'pcm':
                speaker = None
        elif tag in ('sel', 'sel2'):
            for suffix in (['', '2', '3'] if tag == 'sel2' else ['', '2']):
                target = params['tar' + suffix]
                if target.lstrip('*') not in labels:
                    raise ValueError(target)
                yield params['text' + suffix], [row], row, None, target
    if body:
        raise ValueError(file)


def extract(args):
    prepare(args)
    output = args.output
    tokens = output / 'tokens.jsonl'
    subprocess.run([args.node, Path(__file__).with_name('parse_tyrano.js'), output / 'data/scenario',
                    output / 'tyrano/plugins/kag/kag.parser.js', tokens], check=True)
    scripts, names = defaultdict(list), defaultdict(set)
    for line in tokens.read_text(encoding='utf8').splitlines():
        row = json.loads(line)
        file = row['member']
        if '/' in file or 'コピー' in file:
            continue
        scripts[file].append(row)
        if row['name'] == 'chara_new' and 'jname' in row['pm']:
            names[row['pm']['name']].add(row['pm']['jname'])
    aliases = {key: next(iter(values)) for key, values in names.items() if len(values) == 1}
    mapped = []
    for stem in ORDER:
        file = stem + '.ks'
        for text, parts, boundary, speaker, target in project(file, scripts[file], aliases):
            mapped.append(dict(line=len(mapped) + 1, text=text, parts=parts, boundary=boundary, speaker=speaker, target=target))
    result = ''.join(item['text'] + '\n' for item in mapped).encode('utf-8-sig')
    if digest(result) != RESULT:
        raise ValueError('accepted output mismatch')
    (output / 'mapping.jsonl').write_bytes(''.join(json.dumps(item, ensure_ascii=False) + '\n' for item in mapped).encode())
    (output / (args.source.stem + '.txt')).write_bytes(result)


def self_test():
    cases = [('chara_new', '', dict(name='ten', jname='乙')), ('ten', '', {}), ('text', '甲', {}),
             ('r', '', {}), ('text', '丙', {}), ('l', '', {}), ('text', '丁', {}), ('pcm', '', {}),
             ('text', '戊', {}), ('pcm', '', {}), ('sel', '', dict(text='左', tar='*a', text2='右', tar2='b')),
             ('label', '', dict(label_name='a')), ('label', '', dict(label_name='b'))]
    rows = [dict(name=tag, val=text, pm=params, line0=index) for index, (tag, text, params) in enumerate(cases)]
    aliases = {'ten': '旧'}
    if [entry[0] for entry in project('test.ks', rows, aliases)] != ['乙甲丙', '乙丁', '戊', '左', '右'] or aliases['ten'] != '旧':
        raise ValueError('projection')
    print('PASS: local names, r, l, pcm reset, selection targets')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Kimikawa verified PC RAR to a new staging folder. Python 3.10+, Node.js, 7-Zip.')
    parser.add_argument('source', type=Path, nargs='?')
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--seven', default='7z')
    parser.add_argument('--node', default='node')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--describe', action='store_true')
    mode.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.describe:
        print(json.dumps(dict(source='INPUT.rar', output='NEW_DIR', seven='7z', node='node', rar=SOURCE, asar=ASAR, result=RESULT)))
    elif args.self_test:
        self_test()
    elif args.source and args.output:
        extract(args)
    else:
        parser.error('source and output required')
