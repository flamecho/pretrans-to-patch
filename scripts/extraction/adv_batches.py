"""Inspect one decoded Studio51 AdvScripts JSON or binary TextAsset."""
import argparse
import io
import json
from pathlib import Path


def unpack(blob):
    import msgpack
    import lz4.block
    value = msgpack.unpackb(blob, strict_map_key=False)
    if isinstance(value, list) and value and isinstance(value[0], msgpack.ExtType) and value[0].code == 98:
        stream = msgpack.Unpacker(io.BytesIO(value[0].data))
        chunks = []
        for block in value[1:]:
            size = next(stream, None)
            if type(size) is not int or not 0 < size <= 67108864:
                raise ValueError('Missing or invalid block size')
            chunk = lz4.block.decompress(block, uncompressed_size=size)
            if len(chunk) != size:
                raise ValueError('Block size mismatch')
            chunks.append(chunk)
        if stream.tell() != len(value[0].data):
            raise ValueError('Extra block sizes')
        value = msgpack.unpackb(b''.join(chunks), strict_map_key=False)
    return value


def groups(nodes, config, path=()):
    parts = []
    speaker = None
    kind = None
    for node in nodes:
        name, args, number = node['Name'], node['Contents'], node['Id']
        children = node.get('Elements')
        if children:
            if parts:
                raise ValueError('Unsubmitted text before branch')
            yield from groups(children, config, path+(number,))
            speaker = None
        elif name == 'change_speaker':
            speaker = args[0]
        elif name == 'hide_speaker':
            speaker = ''
        elif name in ('message', 'novel_text'):
            if parts and kind != name:
                raise ValueError('Mixed text modes')
            kind = name
            parts.append([number, args])
        elif name == 'batch' and parts:
            yield dict(path=path, batch=number, kind=kind, parts=parts, speaker=speaker,
                       text=''.join(args[0] for number, args in parts))
            parts = []
            speaker = None if speaker else speaker
        elif name in ('choices', 'choices_brainmeeting', 'clear_message'):
            if parts:
                raise ValueError('Unsubmitted text before options or clear')
            if name != 'clear_message':
                for index, key in enumerate(args):
                    text = config['brain'][key] if name == 'choices_brainmeeting' else key
                    yield dict(path=path, node=number, kind=name, index=index, key=key, text=text)
    if parts:
        raise ValueError('Unsubmitted text at end of branch')


def test(codec):
    commands = [('change_speaker', ['甲']), ('message', ['あ', '130']), ('clear_reader', []),
                ('message', ['い']), ('batch', []), ('choices_brainmeeting', ['key'])]
    nodes = [dict(Id=index, Name=name, Contents=args) for index, (name, args) in enumerate(commands)]
    sample = {'Functions': [dict(Id=9, Name='sure1', Contents=None, Elements=nodes)]}
    if codec:
        import msgpack
        import lz4.block
        raw = msgpack.packb(sample)
        blocks = [raw[:12], raw[12:]]
        sizes = b''.join(msgpack.packb(len(chunk)) for chunk in blocks)
        encoded = [msgpack.ExtType(98, sizes)] + [lz4.block.compress(chunk, store_size=False) for chunk in blocks]
        if unpack(msgpack.packb(encoded)) != sample:
            raise ValueError('Codec mismatch')
    result = list(groups(sample['Functions'], {'brain': {'key': '選択'}}))
    if [item['text'] for item in result] != ['あい', '選択'] or result[0]['speaker'] != '甲':
        raise ValueError('Grouping mismatch')
    try:
        list(groups(nodes[:2], {}))
    except ValueError:
        print('PASS')
        return
    raise ValueError('Accepted missing batch')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--input', type=Path, help='One .json or binary .bytes file')
    mode.add_argument('--template', action='store_true')
    mode.add_argument('--self-test', action='store_true')
    mode.add_argument('--test-codec', action='store_true', help='Also test msgpack and lz4')
    parser.add_argument('--config', type=Path, help='JSON brain choice key to text mapping under brain')
    options = parser.parse_args()
    if options.template:
        print(json.dumps({'brain': {'choice_01a': '選択肢'}}, ensure_ascii=False))
    elif options.input:
        source = options.input.read_bytes()
        document = json.loads(source) if options.input.suffix.lower() == '.json' else unpack(source)
        config = json.loads(options.config.read_bytes()) if options.config else {'brain': {}}
        print(json.dumps(list(groups(document['Functions'], config)), ensure_ascii=False))
    else:
        test(options.test_codec)
