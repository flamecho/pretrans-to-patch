import argparse
import hashlib
import io
import json
import subprocess
import zipfile
from collections import defaultdict
from pathlib import Path

SOURCE = '8eb7fa519399ecf83bdd6a617fc6ee8556dcac25b08b6f10b67a7047cac69a45'
EXE = 'efde56c1f2722beae7fa81b5cbef78b8fe8323dda06bbab96ce4b72f71735eaa'
RESULT = '41cfb336e10fbc96e547678f46b0a64c84f09ed1188598f69f0bd36db2a23949'
ORDER = ('scene1 scene2 scene3 scene4 mati mori bousi bousi02 bousib san san02 sanb '
         'nemuri nemuri02 siro siro02 siro025 sirob tyesya tyesya02 tyesya03 tyesyab j jb all sad omake').split()


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def quoted(text, file, line):
    if text.startswith('―'):
        text = '「' + text + ('' if text.count('」') > text.count('「') else '」')
    if (file, line) == ('scene1.ks', 705) and text.endswith(']'):
        text = text[:-1] + '」'
    depth = 0
    for char in text:
        depth += (char == '「') - (char == '」')
        if depth < 0:
            raise ValueError((file, line))
    if depth or not text.startswith('「') or not text.endswith('」'):
        raise ValueError((file, line))
    return text


def project(file, rows, aliases, excluded):
    speaker, declaration, body, parts, script = '', None, '', [], False
    for row in rows:
        tag, params, value = row['name'], row['pm'], row['val']
        if tag in ('iscript', 'endscript'):
            script = tag == 'iscript'
        elif tag == 'text':
            if script or file == 'config.ks' or value in ('10', '②朝ご飯作り★'):
                reason = 'script' if script else 'demo' if file == 'config.ks' else 'label fragment'
                excluded.append([reason, row])
                continue
            body += value.replace('&sf.name', 'ユメ')
            parts.append(row)
        elif tag == 'emb':
            if params['exp'] == 'sf.name':
                body += 'ユメ'
                parts.append(row)
            else:
                excluded.append(['test' if params['exp'] == 'f.sirok' else 'UI', row])
        elif tag == 'r' and body:
            parts.append(row)
        elif tag == 'free' and params.get('name') == 'chara_name_area':
            speaker, declaration = '', None
        elif tag == 'chara_ptext':
            if body:
                raise ValueError(row)
            key = params['name']
            speaker, declaration = aliases.get(key, key), row
            if key.endswith('[p]'):
                speaker, content = key[:-3].split('「', 1)
                yield speaker + quoted('「' + content, file, row['line0'] + 1), [row], row, row
        elif tag in ('p', 'l', 's', 'glink', 'jump', 'cm', 'er'):
            if body:
                if (file, parts[0]['line0'] + 1) == ('siro02.ks', 4586):
                    speaker, declaration, body = 'アリス', parts[0], body.removeprefix('アリス')
                named = speaker and body.startswith(('「', '―'))
                text = speaker + quoted(body, file, parts[0]['line0'] + 1) if named else body
                yield text, parts, row, declaration if named else None
                parts, body = [], ''
            elif tag in ('p', 'l'):
                excluded.append(['empty wait', row])
            if tag == 'glink':
                yield params['text'], [row], row, None
    if body or script:
        raise ValueError(file)


def extract(args):
    if digest(args.source.read_bytes()) != SOURCE:
        raise ValueError('unrecognized source')
    data = subprocess.check_output([args.seven, 'e', '-so', args.source.resolve(), '-ir!arijyu.exe'])
    if digest(data) != EXE:
        raise ValueError('arijyu.exe mismatch')
    output = args.output
    output.mkdir()
    scenarios = output / 'scenario'
    scenarios.mkdir()
    parser = output / 'kag.parser.js'
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        parser.write_bytes(package.read('tyrano/plugins/kag/kag.parser.js'))
        for name in package.namelist():
            if name.startswith('data/scenario/') and name.endswith('.ks'):
                path = scenarios / Path(name).name
                codec = 'cp932' if path.name == 'tyep.ks' else 'utf-8-sig'
                with path.open('xb') as stream:
                    stream.write(package.read(name).decode(codec).encode('utf8'))
    tokens = output / 'tokens.jsonl'
    subprocess.run([args.node, Path(__file__).with_name('parse_tyrano.js'), scenarios, parser, tokens], check=True)
    scripts, aliases = defaultdict(list), {'&sf.name': 'ユメ'}
    for line in tokens.read_text(encoding='utf8').splitlines():
        row = json.loads(line)
        scripts[row['member']].append(row)
        if row['name'] == 'chara_new':
            params = row['pm']
            if aliases.setdefault(params['name'], params['jname']) != params['jname']:
                raise ValueError(params)
    files = [name + '.ks' for name in ORDER]
    files.extend(sorted(set(scripts) - set(files)))
    mapped, excluded = [], []
    for file in files:
        for text, parts, boundary, declaration in project(file, scripts[file], aliases, excluded):
            mapped.append(dict(line=len(mapped) + 1, text=text, sources=parts, boundary=boundary, speaker_source=declaration))
    result = ''.join(item['text'] + '\n' for item in mapped).encode('utf-8-sig')
    if len(scripts) != 51 or len(mapped) != 12631 or digest(result) != RESULT:
        raise ValueError('coverage or accepted output mismatch')
    for name, items in [('mapping', mapped), ('excluded', excluded)]:
        (output / (name + '.jsonl')).write_bytes(''.join(json.dumps(item, ensure_ascii=False) + '\n' for item in items).encode('utf8'))
    (output / (args.source.stem + '.txt')).write_bytes(result)


def self_test():
    samples = [('chara_ptext', '', {'name': 'key'}), ('text', '―　例', {}), ('p', '', {}),
               ('text', '「前', {}), ('r', '', {}), ('text', '後」', {}), ('l', '', {}),
               ('glink', '', {'text': '選択'}), ('chara_ptext', '', {'name': ''}), ('text', '場面', {}), ('p', '', {})]
    rows = [dict(name=tag, val=value, pm=params, line0=index) for index, (tag, value, params) in enumerate(samples)]
    actual = [item[0] for item in project('test.ks', rows, {'key': '甲'}, [])]
    if actual != ['甲「―　例」', '甲「前後」', '選択', '場面']:
        raise ValueError(actual)
    for text, expected in [('―　「例」', '「―　「例」」'), ('―　例」', '「―　例」'), ('「例]', '「例」')]:
        if quoted(text, 'scene1.ks', 705) != expected:
            raise ValueError(text)
    print('PASS: name state, soft break, p/l, choice, nested quotes, closing marks')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description='Arijyu PC verified 7z to new staging directory. Requires Python 3.10+, Node.js and 7-Zip.')
    cli.add_argument('source', nargs='?', type=Path)
    cli.add_argument('output', nargs='?', type=Path)
    cli.add_argument('--seven', default='7z')
    cli.add_argument('--node', default='node')
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument('--describe', action='store_true')
    modes.add_argument('--self-test', action='store_true')
    args = cli.parse_args()
    if args.describe:
        print(json.dumps(dict(source='INPUT.7z', output='NEW_DIR', seven='7z', node='node', source_sha256=SOURCE, result_sha256=RESULT)))
    elif args.self_test:
        self_test()
    elif args.source and args.output:
        extract(args)
    else:
        cli.error('provide source and output')
