import argparse
import hashlib
import json
import re
import struct
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def render(first, second, name=''):
    require(first.replace('\r', '') == second.replace('\\nn', '').replace('\r', ''), 'copy mismatch')
    require(not name or (name.endswith('\r') and first.startswith('「')), 'invalid name boundary')
    return name.removesuffix('\r') + re.sub('\r　*', '', first)


def extract(folder):
    binary = (folder / 'Code.ssb').read_bytes()
    encrypted = (folder / 'Data.ssb').read_bytes()
    require(hashlib.sha256(binary).hexdigest() == 'f8b0d6e080490206e22db580df14a3c1bb8f54acf37de884c95e2eb941824fce', 'unknown Code')
    require(hashlib.sha256(encrypted).hexdigest() == 'd9c8be3775c4ca386a0ec30e21a8b8ade689d52c15e69926674dfe7143121749', 'unknown Data')
    code = struct.unpack('<68033I', binary)
    data = encrypted.translate(bytes(value ^ 170 for value in range(256)))
    records = list(re.finditer(b'[^\0]+', data))
    pool = [record.group().decode('cp932') for record in records]
    index = {record.start() // 4: num for num, record in enumerate(records)}
    rows, choices = [], []
    scene = None
    for pos, word in enumerate(code):
        if word == 0x80070007 and code[pos-1] in index:
            scene = pool[index[code[pos-1]]]
        if not 26526 <= pos <= 57929 or word not in (0x4da9, 0x1d71):
            continue
        message = word == 0x4da9
        first = index[code[pos-2 if message else pos-1]]
        ids = [first]
        name = face = ''
        raw = display = pool[first]
        if message:
            require(index[code[pos-1]] == first+1 and code[pos+1] == 0x8000000c, 'bad pair')
            ids.append(first+1)
            prefix = code[pos-3]
            if prefix == 0:
                require(code[pos-5] == 0x78c, 'bad face')
                ids.insert(0, index[code[pos-6]])
                face = pool[ids[0]]
            elif prefix in index:
                ids.insert(0, index[prefix])
                name = pool[ids[0]]
            else:
                require(prefix == 0x8000000c, 'unknown prefix')
            display = render(raw, pool[first+1], name)
        else:
            choices.append(pos)
        rows.append(dict(line=len(rows)+1, scene=scene, kind='message' if message else 'choice',
                         code_word=pos, pool_ids=ids, offsets=[records[num].start() for num in ids],
                         body_id=first, speaker=name.removesuffix('\r'), face=face, raw=raw, display_text=display))
    require(len(rows) == 2405 and len(choices) == 84, 'coverage mismatch')
    for left, right in zip(choices[::2], choices[1::2]):
        require(right-left == 6 and code[right+2] == 0x4e34, 'bad choices')
    return rows


def main():
    parser = argparse.ArgumentParser(description='Verified Koishigure SSB pair. No output paths means count only.')
    parser.add_argument('script', nargs='?', type=Path, help='Folder containing Code.ssb and Data.ssb')
    parser.add_argument('--out', type=Path, help='New UTF-8 BOM TXT')
    parser.add_argument('--map', type=Path, help='New UTF-8 JSONL')
    parser.add_argument('--self-test', action='store_true', help='Synthetic tests without game data')
    args = parser.parse_args()
    if args.self_test:
        require(render('「甲\r　乙」', '「甲\\nn　乙」', '名\r') == '名「甲乙」', 'name')
        require(render('続き」', '続き」') == '続き」', 'continuation')
        for fields in [('甲', '乙'), ('続き」', '続き」', '名\r')]:
            try:
                render(*fields)
            except ValueError:
                continue
            raise ValueError('negative test failed')
        print('PASS')
        return
    if not args.script or bool(args.out) != bool(args.map):
        parser.error('Supply SCRIPT and optionally both --out and --map')
    rows = extract(args.script)
    text = ''.join(row['display_text']+'\n' for row in rows).encode('utf-8-sig')
    mapping = ''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in rows).encode()
    require(hashlib.sha256(text).hexdigest() == 'ec58c2c2ced36b05bc70592ca787a8cd422891db73fc16aa8ef4135266b9be6e', 'TXT mismatch')
    require(hashlib.sha256(mapping).hexdigest() == '4ea1de0e76775904e07cfc584263045bd83c71a8c2c9b24d369002dd31d8d1b3', 'map mismatch')
    if args.out:
        if args.out.resolve() == args.map.resolve() or any(path.exists() or not path.parent.is_dir() for path in (args.out, args.map)):
            parser.error('Use two distinct new paths in existing folders')
        with args.out.open('xb') as output, args.map.open('xb') as ledger:
            output.write(text)
            ledger.write(mapping)
    print(len(rows))


if __name__ == '__main__':
    main()
