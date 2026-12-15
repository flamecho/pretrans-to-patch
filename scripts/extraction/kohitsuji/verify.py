"""Check the PS2 Kohitsuji reading view and source offsets against SCRIPT.UNI in the disc image."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from struct import iter_unpack, unpack_from


SCRIPT_SHA256 = '8175b92c85116312012602a0fa5eca323e094f4bb25e638da3b18a78ab331794'


def check(valid, detail):
    if not valid:
        raise ValueError(detail)


def scripts(disc):
    with disc.open('rb') as stream:
        index = stream.read(1024 * 1024)
        name = b'SCRIPT.UNI;1'
        check(index.count(name) == 1, 'SCRIPT.UNI directory entry')
        record = index.index(name) - 33
        sector = unpack_from('<I', index, record + 2)[0]
        length = unpack_from('<I', index, record + 10)[0]
        check(sector == unpack_from('>I', index, record + 6)[0], 'sector')
        check(length == unpack_from('>I', index, record + 14)[0] == 5660672, 'length')
        stream.seek(sector * 2048)
        archive = stream.read(length)
    check(sha256(archive).hexdigest() == SCRIPT_SHA256, 'SCRIPT.UNI edition')
    check(unpack_from('<4s4I', archive) == (b'UNI2', 65536, 164, 1, 3), 'UNI2 header')
    expected = 0
    for member, relative, sectors, size in iter_unpack('<4I', archive[2048:2048 + 164 * 16]):
        check(relative == expected and sectors == (size + 2047) // 2048, member)
        start = (relative + 3) * 2048
        block = archive[start:start + size]
        check(len(block) == size and block.startswith(b'STCM2 File Make By Minku 07.0'), member)
        expected += sectors
        yield member, block
    check((expected + 3) * 2048 == length, 'UNI2 end')


def text_field(block, position, opcode, count, size):
    check(count == (1 if opcode == 280 else 2), (position, 'argument count'))
    pointer = unpack_from('<I', block, position + 16)[0]
    check(pointer == position + 16 + 12 * count, (position, 'argument pointer'))
    kind, words, tag, length = unpack_from('<4I', block, pointer)
    check(kind == 0 and tag == 1 and length == words * 4, (position, 'string type'))
    check(pointer + 16 + length <= position + size, (position, 'string bounds'))
    raw = block[pointer + 16:pointer + 16 + length]
    text, terminator, padding = raw.partition(b'\0')
    check(text and terminator and not any(padding), (position, 'string padding'))
    return text.decode('cp932')


def reconstruct(disc):
    rows = []
    counts = Counter()
    for member, block in scripts(disc):
        position = block.index(b'CODE_START') + 12
        end = block.index(b'EXPORT_DATA')
        check(end + 12 == unpack_from('<I', block, 32)[0], (member, 'export offset'))
        speaker = ''
        fragments = []
        offsets = []
        while position < end:
            kind, opcode, count, size = unpack_from('<4I', block, position)
            check(16 + 12 * count <= size <= end - position, (member, position, 'instruction'))
            if opcode != 280 and fragments:
                text = ''.join(fragments)
                for marker in ('#Pos[10,20]', '#Pos[0,20]'):
                    counts['position'] += text.count(marker)
                    text = text.replace(marker, '')
                check('#' not in text and bool(speaker) == text.startswith('「'), (member, position, 'name'))
                if text == '　':
                    check(not speaker and opcode == 281 and len(offsets) == 1, (member, position, 'spacer'))
                    counts['spacer'] += 1
                else:
                    rows.append((member, 'message', speaker + text, offsets, speaker))
                    counts['message'] += 1
                fragments = []
                offsets = []
                speaker = ''
            if opcode in (275, 280, 282):
                check(kind == 0, (member, position, 'call'))
                value = text_field(block, position, opcode, count, size)
                if opcode == 282:
                    check(not speaker, (member, position, 'overlapping speakers'))
                    speaker = value
                    counts['speaker'] += 1
                elif opcode == 280:
                    fragments.append(value)
                    offsets.append(position)
                    counts['fragment'] += 1
                else:
                    check(not speaker, (member, position, 'speaker on choice'))
                    rows.append((member, 'choice', value, [position], ''))
                    counts['choice'] += 1
            position += size
        check(position == end and not fragments and not speaker, (member, 'tail'))
    check(counts == Counter(message=13594, choice=382, speaker=8131, fragment=22137, position=21, spacer=45), counts)
    return rows, counts


def verify(disc, output, mapping):
    expected, counts = reconstruct(disc)
    raw = output.read_bytes()
    serialized = mapping.read_bytes()
    records = serialized.decode('utf-8-sig').splitlines()
    lines = raw.decode('utf-8-sig').splitlines()
    check(len(records) == len(expected) == len(lines), (len(records), len(expected), len(lines)))
    check(raw == ('\n'.join(lines) + '\n').encode('utf-8-sig'), 'TXT encoding or newlines')
    for number, (source, text, record) in enumerate(zip(expected, lines, records), 1):
        row = json.loads(record)
        check(text.strip() and text == source[2], (number, 'TXT', source[0], source[3]))
        offsets = [part['offset'] for part in row['parts']]
        actual = (row['member'], row['kind'], row['text'], offsets, row['speaker'])
        check(row['id'] == number and source == actual, (number, 'mapping', source[0], source[3]))
    return dict(lines=len(lines), counts=counts, txt_sha256=sha256(raw).hexdigest(),
                map_sha256=sha256(serialized).hexdigest(), script_sha256=SCRIPT_SHA256)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('disc', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('mapping', type=Path)
    arguments = parser.parse_args()
    print(json.dumps(verify(arguments.disc, arguments.output, arguments.mapping), ensure_ascii=False))
