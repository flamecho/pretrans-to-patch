"""Inspect selected Dialogic settings and script lines in the verified 1.0.1 PCK."""
import argparse
from pathlib import Path
from struct import unpack_from
from collections import defaultdict
import hashlib
def unpack_script(data):
    if data[:4] != b'GDSC' or len(data) < 12:
        raise ValueError('GDSC header')
    width = unpack_from('<I', data, 8)[0]
    if not width:
        return data[12:]
    import zstandard
    decoded = zstandard.ZstdDecompressor().decompress(data[12:], max_output_size=width)
    if len(decoded) != width:
        raise ValueError('GDSC length')
    return decoded

def fetch(source):
    with source.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != 'b4d75371c2ae3c8b39d5f0c0d590a0e8abe315ec035f4a5d9c1ea2492f96affc':
            raise ValueError('Unexpected PCK edition')
        stream.seek(0)
        header = stream.read(100)
        base = unpack_from('<Q', header, 24)[0]
        count = unpack_from('<I', header, 96)[0]
        entries = {}
        for index in range(count):
            length = int.from_bytes(stream.read(4), 'little')
            name = stream.read(length).rstrip(b'\0').decode()
            offset, size, digest, flags = unpack_from('<QQ16sI', stream.read(36))
            entries[name] = (base + offset, size)
        for name, (offset, size) in entries.items():
            if name.endswith(('/main_ui.gdc', '/event_text.gdc', '/project.binary', '.dtl')):
                stream.seek(offset)
                data = stream.read(size)
                if name.endswith(('/main_ui.gdc', '/event_text.gdc', '/project.binary')) and __name__ == '__main__':
                    print(name, offset, size, hashlib.sha256(data).hexdigest())
                if name.endswith('.gdc'):
                    data = unpack_script(data)
                yield name, data

def decode(data):
    name_count, value_count, line_count, reserved, token_count = unpack_from('<5I', data)
    pos = 20
    names = []
    values = []
    for index in range(name_count):
        size = unpack_from('<I', data, pos)[0] * 4
        pos += 4
        names.append(bytes(value ^ 0xb6 for value in data[pos:pos+size]).decode('utf-32-le'))
        pos += size
    for index in range(value_count):
        code = unpack_from('<I', data, pos)[0]
        pos += 4
        kind = code & 0xffff
        if kind == 0:
            value = None
        elif kind in (1, 2, 3):
            size = 8 if code & 65536 else 4
            mode = {1: '<I', 2: '<q' if size == 8 else '<i', 3: '<d' if size == 8 else '<f'}[kind]
            value = unpack_from(mode, data, pos)[0]
            pos += size
        elif kind in (4, 21):
            width = unpack_from('<I', data, pos)[0]
            pos += 4
            value = data[pos:pos+width].decode('utf8')
            pos += ((width + 3) // 4) * 4
        else:
            raise ValueError((kind, pos, index, data[pos:pos+20]))
        values.append(value)
    lines = dict(unpack_from('<II', data, pos + index * 8) for index in range(line_count))
    pos += line_count * 16
    tokens = []
    for index in range(token_count):
        width = 4 if data[pos] & 128 else 1
        word = int.from_bytes(data[pos:pos+width], 'little')
        number = unpack_from('<I', data, pos + width)[0]
        tokens.append((number, word & 127, word >> 8))
        pos += width + 4
    assert pos == len(data), (pos, len(data))
    return names, values, lines, tokens

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pck', type=Path)
    for name, data in fetch(parser.parse_args().pck):
        if name.endswith(('/main_ui.gdc', '/event_text.gdc')):
            names, values, lines, tokens = decode(data)
            spans = ((142, 157), (166, 168), (522, 555)) if name.endswith('/main_ui.gdc') else ((42, 43), (117, 129), (135, 135), (143, 155), (171, 184), (205, 210), (259, 273))
            grouped = defaultdict(list)
            for number, kind, index in tokens:
                if any(low <= number <= high for low, high in spans):
                    word = names[index] if kind == 2 else repr(values[index]) if kind == 3 else f'<{kind}>'
                    grouped[number].append(word)
            for number, words in grouped.items():
                print(number, ' '.join(words))
        if name.endswith('/project.binary'):
            position = 8
            settings = {}
            for index in range(unpack_from('<I', data, 4)[0]):
                width = unpack_from('<I', data, position)[0]
                position += 4
                key = data[position:position+width].decode('utf8')
                position += width
                width = unpack_from('<I', data, position)[0]
                position += 4
                settings[key] = data[position:position+width]
                position += width
            assert position == len(data)
            for key in ('_custom_features', 'dialogic/text/split_at_new_lines', 'dialogic/text/split_at_new_lines_as'):
                print(key, settings.get(key))
            start = data.index(b'is_pro_edition')
            print(start, data[start:start+24])
        if name.endswith('.dtl') and b'is_pro_edition' in data:
            for number, line in enumerate(data.decode('utf8').splitlines(), 1):
                if 'is_pro_edition' in line and not line.lstrip().startswith('#'):
                    print(name, number, line)
