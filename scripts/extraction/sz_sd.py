"""Inspect one SZ_GAME SD message or choice at an established command offset."""
import argparse
import json
import struct
from pathlib import Path


def field(data, start):
    end = data.index(0, start)
    raw = data[start:end]
    text = raw.decode('cp932')
    if text.encode('cp932') != raw or any(ord(char) < 32 for char in text):
        raise ValueError('Invalid CP932 field')
    return text, end + 1


def read_record(data, offset, labels=None):
    if not 0 <= offset < len(data) - 1:
        raise ValueError('Offset outside script')
    result = {'offset': offset}
    opcode = data[offset]
    if opcode == 0x27:
        if offset + 7 >= len(data):
            raise ValueError('Incomplete message header')
        result['id'] = int.from_bytes(data[offset+1:offset+5], 'little')
        result['name'], pos = field(data, offset+5)
        if pos >= len(data) or data[pos] not in (1, 2, 3, 6):
            raise ValueError('Unexpected fragment count')
        count = data[pos]
        pos += 1
        end_code = 0x29
    elif opcode == 0x32:
        count = data[offset+1]
        pos = offset + 2 + 4*count
        if not 2 <= count <= 5 or pos >= len(data):
            raise ValueError('Invalid choice header')
        indices = struct.unpack_from(f'<{count}I', data, offset+2)
        result['labels'] = indices
        if labels is not None:
            if len(labels) % 4 or max(indices) >= len(labels)//4:
                raise ValueError('Invalid LB index')
            targets = [struct.unpack_from('<I', labels, index*4)[0] for index in indices]
            if any(target >= len(data) for target in targets):
                raise ValueError('Target outside script')
            result['targets'] = targets
        end_code = 0x33
    else:
        raise ValueError('Expected a message or choice')
    parts = []
    for index in range(count):
        text, pos = field(data, pos)
        parts.append(text)
    if pos >= len(data) or data[pos] != end_code:
        raise ValueError('Wrong command terminator')
    result.update(parts=parts, end=pos+1)
    return result


def self_test():
    message = b'\x27'+struct.pack('<I', 5)+'仮\0\x06「あ\0い」\0\0次\0　行\0。\0'.encode('cp932')+b'\x29'
    plain = b'\x27'+bytes(5)+b'\x01A\0\x29'
    choice = b'\x32\x02'+struct.pack('<II', 1, 0)+b'A\0B\0\x33'
    labels = struct.pack('<II', 0, len(choice))
    row = read_record(message+plain, 0)
    if row != dict(offset=0, id=5, name='仮', parts=['「あ','い」','','次','　行','。'], end=len(message)):
        raise AssertionError(row)
    if read_record(message+plain, row['end'])['name'] != '':
        raise AssertionError('Name leak')
    result = read_record(choice+plain, 0, labels)
    if result['targets'] != [len(choice), 0] or result['parts'] != ['A','B']:
        raise AssertionError(result)
    for data, offset, table in [(plain, -1, None), (plain[:-1], 0, None), (message[:-1]+b'3', 0, None),
                                (choice, 0, labels), (choice, 0, b''), (choice[:-2], 0, None),
                                (plain.replace(b'A', b'\x81'), 0, None)]:
        try:
            read_record(data, offset, table)
        except ValueError:
            continue
        raise AssertionError('Malformed record accepted')
    print('SZ_GAME synthetic checks passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('script', type=Path, nargs='?')
    parser.add_argument('--offset', type=lambda value: int(value, 0))
    parser.add_argument('--lb', type=Path)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if args.script is None or args.offset is None:
        parser.error('script and --offset are required')
    record = read_record(args.script.read_bytes(), args.offset, args.lb.read_bytes() if args.lb else None)
    print(json.dumps(record, ensure_ascii=False))


if __name__ == '__main__':
    main()
