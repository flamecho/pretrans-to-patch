"""Inspect the Fuyuzono UMA dialect from a Unity Data directory, without writing files."""
import argparse
import json
from pathlib import Path
import struct


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integers(data, origin=0):
    start = origin
    value = 0
    for offset, byte in enumerate(data, origin):
        value = value * 128 + (byte & 127)
        if byte < 128:
            yield start, value
            start = offset + 1
            value = 0
    require(start == origin + len(data), 'truncated integer')


def records(data):
    magic, version, signature, start = struct.unpack_from('<4sIII', data)
    require(magic == b'UTXT' and version == 1 and 21 <= start <= len(data)
            and data[start-4:start] == b'TEND', 'UTXT header')
    count, *sizes = [value for offset, value in integers(data[16:start-4])]
    require(count == len(sizes) and start + sum(sizes) == len(data), 'UTXT lengths')
    for size in sizes:
        yield start, data[start:start+size]
        start += size


def decode(raw, table):
    result = []
    stream = iter(raw)
    for lead in stream:
        if lead == 0:
            result.append('\n')
            continue
        index = lead - 1
        if lead >= 128:
            trail = next(stream, 128)
            require(lead > 128 and trail < 128, 'bad character pair')
            index = 127 + (lead - 129) * 128 + trail
        require(index < len(table), 'chartable index')
        result.append(table[index])
    return ''.join(result)


def project(name, body):
    if name == '？？？' and body and not body.startswith(('「', '『', '（')) and '」' not in body:
        body = '「' + body + '」'
    return name + body


def object_rows(data, start, layout):
    def number():
        nonlocal start
        value = struct.unpack_from('<i', data, start)[0]
        start += 4
        return value
    count = number()
    require(count >= 0, 'negative row count')
    for index in range(count):
        offset = start
        fields = []
        for kind in layout:
            value = number()
            if kind == 's':
                require(0 <= value <= len(data) - start, 'string length')
                fields.append(data[start:start+value].decode())
                start = (start + value + 3) & ~3
            else:
                fields.append(value)
        yield offset, fields
    require(start == len(data), 'object tail')


def messages(script, ranges):
    count, *sizes = [value for offset, value in integers(script[16:452])]
    require(count == len(sizes) == len(ranges) and sum(sizes)+456 == len(script), 'block table')
    start = 456
    serial = 0
    for event, size in enumerate(sizes, 1):
        offsets, values = zip(*integers(script[start:start+size], start))
        require(values[:2] == (193, event) and values[-1] == 124, 'event boundary')
        previous = None
        for index in range(len(values)-6):
            if values[index:index+2] not in ((99, 6), (100, 5)):
                continue
            row = values[index:index+7]
            serial += 1
            require(row[-1] == serial, 'message sequence')
            if row[0] == 100:
                require(previous == (index-7, 99, row[2], row[5]), 'unpaired variant')
            previous = index, row[0], row[2], row[5]
            yield offsets[index], row
        require(serial == ranges[event-1], 'event range')
        start += size


def inspect(root):
    import UnityPy
    assets = UnityPy.load(str(root / 'sharedassets0.assets'))
    objects = {obj.path_id: obj for obj in assets.objects}
    chart = objects[43].read()
    require(chart.m_Name == 'chartable', 'wrong table')
    folder = root / 'StreamingAssets'
    def load(key):
        return (folder / f'uma_{key}_2.bytes').read_bytes()
    talk, text, script = map(load, ('talk', 'text', 'script'))
    require(talk[8:12] == text[8:12] == script[8:12], 'different source signatures')
    raw = [blob for offset, blob in records(talk)]
    visible = [blob for offset, blob in records(text) if not decode(blob, chart.m_Script).isascii()]
    require(raw == visible, 'talk/text mismatch')
    ranges = (folder / 'uma_event_range_2.txt').read_text('utf-8-sig').split('========')[0]
    calls = list(messages(script, [int(line.split('/')[1]) for line in ranges.splitlines()]))
    require(len(calls) == len(raw), 'message count')
    result = dict(messages=len(raw), variants=sum(row[0] == 100 for offset, row in calls))
    for identity, name, start, layout in [(99,'ChoiceData',60,'i'+'s'*8+'i'+'s'*7),
            (102,'DictData',60,'issssisss'), (104,'EvData',56,'siss'+'i'*10+'ssssii'), (112,'TextData',52,'isss')]:
        data = objects[identity].get_raw_data()
        require(data[32:32+len(name)] == name.encode(), 'object name')
        result[name] = len(list(object_rows(data, start, layout)))
    return result


def self_test():
    sample = struct.pack('<4sIII', b'UTXT', 1, 0, 22) + b'\x01\x04TEND\x01\0\x81\0'
    require(list(records(sample)) == [(22, sample[22:])], 'sample record')
    require(decode(sample[22:], 'A'*127+'B') == 'A\nB', 'sample text')
    require(project('？？？', '声') == project('？？？', '「声」') == '？？？「声」', 'name')
    block = bytes([129,65,1,99,6,2,1,5,1,1,100,5,2,1,6,1,2,124])
    sample = bytes(16) + bytes([128])*434 + bytes([1,len(block)]) + bytes(4) + block
    require(len(list(messages(sample, [2]))) == 2, 'variants')
    require(list(object_rows(struct.pack('<ii4s',1,1,b'x'),0,'s')) == [(4,['x'])], 'object')
    print('OK')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--data', type=Path, help='Unity Data directory, requires UnityPy')
    mode.add_argument('--self-test', action='store_true', help='synthetic fixtures only')
    mode.add_argument('--describe', action='store_true')
    args = parser.parse_args()
    if args.describe:
        parser.print_help()
    elif args.self_test:
        self_test()
    else:
        print(json.dumps(inspect(args.data)))
