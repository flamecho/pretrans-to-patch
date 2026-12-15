import argparse
import json
import re
from pathlib import Path


def decode(blob):
    value = msgpack.unpackb(blob, raw=False, strict_map_key=False)
    if not isinstance(value, msgpack.ExtType):
        return value
    if value.code != 99 or value.data[:1] != b'\xd2':
        raise ValueError('Unsupported MessagePack extension')
    size = int.from_bytes(value.data[1:5], 'big')
    if not 0 < size <= 256 * 1024**2:
        raise ValueError(size)
    plain = block.decompress(value.data[5:], uncompressed_size=size)
    if len(plain) != size:
        raise ValueError('LZ4 length mismatch')
    return msgpack.unpackb(plain, raw=False, strict_map_key=False)


def tables(blob):
    reader = msgpack.Unpacker(raw=False, strict_map_key=False)
    reader.feed(blob)
    index = reader.unpack()
    start = reader.tell()
    result = {}
    for key, (offset, size) in index.items():
        if offset < 0 or size <= 0 or start + offset + size > len(blob):
            raise ValueError(key)
        result[key] = decode(blob[start+offset:start+offset+size])
    return result


def clean(text, config):
    for key in ('heroine_first_name', 'heroine_last_name'):
        text = text.replace(f'<param={key}>', config[key])
    text = re.sub(r'[\r\n\t]', '', text).strip()
    if '<param=' in text or '\ufffd' in text:
        raise ValueError(text)
    return text


def render(stem, data, config, names):
    rows, start = data[:2]
    nodes = {row[0]: row for row in rows}
    seen, pending = set(), [start]
    while pending:
        current = pending.pop()
        if current in seen or current == -1:
            continue
        seen.add(current)
        pending.extend(nodes[current][1])
    if len(seen) != len(rows):
        raise ValueError((stem, 'duplicate or unreachable nodes'))
    for idx, links, category, action, fields in rows:
        if (category, action) == ('Chat', 'Show'):
            if fields['pageCtrl']:
                raise ValueError((stem, idx, 'review pageCtrl'))
            name = clean(fields['chatTitle'], config)
            text = clean(fields['chat'], config)
            if not text:
                raise ValueError((stem, idx))
            yield [stem, idx, fields['uniqueId'], 'chat', links, name, name+text]
        elif category == 'Selection':
            condition = nodes[links[0]]
            if action != 'Show' or condition[2:4] != ['Condition','Param'] or condition[4]['paramName'] != fields['paramName']:
                raise ValueError((stem, idx, 'condition'))
            route = (stem, idx) == (config['route_script'], config['route_id'])
            values = [fields[f'message{slot}'] for slot in range(1, 7)]
            if route and values != config['codes']:
                raise ValueError('route codes')
            for slot, (value, target) in enumerate(zip(values, condition[1], strict=True), 1):
                if not value:
                    continue
                if target not in nodes and not (route and target == -1):
                    raise ValueError((stem, idx, slot))
                text = names[value] if route else clean(value, config)
                yield [stem, idx, fields['uniqueId'], f'message{slot}', [target], '', text]


def export(root, out, config):
    master = tables((root/'MasterData.coly').read_bytes())
    names = {row[5]:row[3]+row[4] for row in master['mst_character']}
    order = {}
    for row in master['mst_scenario']:
        for episode in range(1, row[-1]+1):
            order.setdefault(f'{row[5]}_{episode}', []).append(row[2])
    for row in master['mst_extra_scenario']:
        if row[4]:
            order.setdefault(row[4]+'_1', []).append(row[2])
    files = {path.stem:path for path in (root/'Scripts').glob('*.s1script')}
    if not files or files.keys() != order.keys():
        raise ValueError(files.keys() ^ order.keys())
    records, coverage = [], []
    for stem, ids in order.items():
        first = len(records)+1
        records.extend(render(stem, decode(files[stem].read_bytes()), config, names))
        coverage.append([stem, ids, first, len(records)])
    out.mkdir(exist_ok=False)
    with (out/'lines.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False)+'\n')
    (out/'coverage.json').write_text(json.dumps(coverage), encoding='utf-8')


def self_test():
    config = dict(heroine_first_name='甲', heroine_last_name='乙', route_script='test', route_id=2, codes=list('abcdef'))
    chat = dict(uniqueId='A', pageCtrl='', chatTitle='<param=heroine_last_name>', chat=' 「上\n下」')
    choice = dict(uniqueId='B', paramName='test', **{f'message{slot}':code for slot, code in enumerate(config['codes'],1)})
    rows = [[1,[2],'Chat','Show',chat],[2,[3],'Selection','Show',choice],[3,[-1]*6,'Condition','Param',{'paramName':'test'}]]
    plain = msgpack.packb([rows,1], use_bin_type=True)
    payload = b'\xd2'+len(plain).to_bytes(4,'big')+block.compress(plain,store_size=False)
    packed = msgpack.packb(msgpack.ExtType(99,payload))
    data = tables(msgpack.packb({'test':[0,len(packed)]},use_bin_type=True)+packed)['test']
    result = list(render('test',data,config,{code:code.upper() for code in config['codes']}))
    if [record[-1] for record in result] != ['乙「上下」',*'ABCDEF']:
        raise ValueError('synthetic fixture failed')
    print('OK')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='coly s1script to JSONL: stem, node, uid, field, targets, name, rendered. Requires lz4 and msgpack.')
    parser.add_argument('root', type=Path, nargs='?', help='StreamingAssets directory')
    parser.add_argument('--out', type=Path, help='new output directory')
    parser.add_argument('--config', type=Path, default=Path(__file__).with_suffix('.json'))
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    from lz4 import block
    try:
        import msgpack
    except ImportError:
        from pip._vendor import msgpack
    if args.self_test:
        self_test()
    elif args.root and args.out:
        export(args.root, args.out, json.loads(args.config.read_text(encoding='utf-8-sig')))
    else:
        parser.error('provide root and --out or --self-test')
