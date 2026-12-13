"""Garnet PSP's four-u32 STCM2, distinct from the legacy shifted scanner.

The former scanner starts on the size word and labels the following header as
the current opcode. It remains useful only to reproduce donor page ordering.
"""
from collections import Counter
from pathlib import Path
import json
import struct
W = Path(__file__).parent

def u(data, at):
    return struct.unpack_from('<I', data, at)[0]

def parse(data):
    assert data.startswith(b'STCM2 File Make By Minku 07.0\x00')
    export, count = struct.unpack_from('<2I', data, 32)
    assert not any(data[40:80])
    assert len(data) == export + count * 40
    assert data[export - 12:export] == b'EXPORT_DATA\x00'
    start = data.index(b'CODE_START_\x00') + 12
    commands = []
    at = start
    while at < export - 12:
        call, op, params, size = struct.unpack_from('<4I', data, at)
        assert call in (0, 1) and size >= 16 + params * 12 and (not size % 4)
        assert at + size <= export - 12
        args = [struct.unpack_from('<3I', data, p) for p in range(at + 16, at + 16 + params * 12, 12)]
        fields = []
        pos = at + 16 + params * 12
        while pos + 16 <= at + size:
            kind, words, one, length = struct.unpack_from('<4I', data, pos)
            if not (kind == 0 and one == 1 and (length == words * 4) and (length >= 4) and (pos + 16 + length <= at + size)):
                break
            raw = data[pos + 16:pos + 16 + length]
            fields.append(dict(offset=pos, length=length, raw=raw))
            pos += 16 + length
        commands.append(dict(offset=at, call=call, op=op, param_count=params, size=size, args=args, fields=fields, opaque_tail=data[pos:at + size]))
        at += size
    assert at == export - 12
    exports = []
    for at in range(export, len(data), 40):
        assert u(data, at) == 0
        name = data[at + 4:at + 36].split(b'\x00')[0].decode('ascii')
        assert name
        exports.append((name, u(data, at + 36)))
    starts = {c['offset'] for c in commands}
    assert {address for _, address in exports} <= starts
    return (commands, exports)

def report():
    shapes = Counter()
    types = Counter()
    japanese = {}
    branches = Counter()
    examples = {}
    field_shapes = Counter()
    for path in sorted((W / 'data0').glob('*.stcm2')):
        data = path.read_bytes()
        commands, exports = parse(data)
        starts = {c['offset'] for c in commands}
        for command in commands:
            op = command['op']
            if command['opaque_tail']:
                field_shapes['opaque_tails'] += 1
                field_shapes['opaque_tail_' + command['opaque_tail'][:16].hex()] += 1
            shapes[command['call'], op, command['param_count'], len(command['fields'])] += 1
            if command['call']:
                assert op in starts
            for arg in command['args']:
                a, b, c = arg
                types[a >> 24, b, c] += 1
                if a == 4294967105:
                    branches[b in starts, hex(c)] += 1
                if b < 1073741824 and b:
                    examples.setdefault(str((a >> 24, c)), []).append([path.stem, command['offset'], command['op'], list(arg)])
            for field in command['fields']:
                raw = field['raw']
                try:
                    text = raw.split(b'\x00')[0].decode('cp932')
                except UnicodeDecodeError:
                    field_shapes['invalid_cp932'] += 1
                    continue
                field_shapes['fields'] += 1
                if any(('\u3040' <= ch <= '鿿' for ch in text)):
                    key = (command['call'], op, command['param_count'])
                    japanese.setdefault(str(key), Counter())[text] += 1
    output = dict(command_shapes=[dict(call=k[0], op=hex(k[1]), params=k[2], fields=k[3], count=v) for k, v in shapes.most_common()], param_shapes=[dict(first_top_byte=hex(k[0]), b=hex(k[1]), c=hex(k[2]), count=v) for k, v in types.most_common()], field_shapes=dict(field_shapes), branch_shapes={str(k): v for k, v in branches.items()}, exceptional_arg_examples={k: v[:12] for k, v in examples.items()})
    (W / 'intake/native_structure.json').write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    visible = {k: dict(v.most_common()) for k, v in japanese.items()}
    (W / 'intake/native_japanese_fields.json').write_text(json.dumps(visible, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(dict(command_shapes=len(shapes), param_shapes=len(types), field_shapes=dict(field_shapes), branch_shapes=output['branch_shapes'], exceptional_arg_examples=output['exceptional_arg_examples']), ensure_ascii=False, indent=2))
    for key, values in visible.items():
        print(key, 'unique', len(values), 'total', sum(values.values()), list(values.items())[:12])
if __name__ == '__main__':
    report()
