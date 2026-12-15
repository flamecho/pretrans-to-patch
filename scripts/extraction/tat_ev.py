"""Inspect the mixed-width EV TAT index and tokenize wait boundaries without writing files."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib


def members(index, body):
    names = [match[1].decode('utf-16le') for match in re.finditer(
        rb'\x88.(/\x00(?:.\x00)+?)\x00\x00', index, re.S)]
    pairs = [struct.unpack_from('<II' if match[1] == b' ' else '<HH', index, match.end())
             for match in re.finditer(rb'\xc8\x02([ 0])', index)]
    if not names or len(set(names)) != len(names) or len(names) != len(pairs):
        raise ValueError('unsupported or ambiguous member table')
    cursor = 0
    for offset, length in sorted(pairs):
        if offset != cursor or not length:
            raise ValueError('non-contiguous table')
        cursor += length
    if cursor != len(body):
        raise ValueError('body size mismatch')
    for name, (offset, length) in zip(names, pairs):
        block = body[offset:offset + length]
        payload = block
        if block.startswith(b'RZ'):
            reader = zlib.decompressobj()
            payload = reader.decompress(block[6:])
            if not reader.eof or reader.unused_data or reader.unconsumed_tail or len(payload) != int.from_bytes(block[2:6], 'big'):
                raise ValueError(name)
        yield dict(name=name, offset=offset, length=length, size=len(payload),
                   sha256=hashlib.sha256(payload).hexdigest()), payload


def events(text):
    text = re.sub(r'\r+\n|\r', '\n', text)
    text = re.sub(r'/\*.*?\*/', lambda match: '\n' * match[0].count('\n'),
                  re.sub('//[^\n]*', '', text), flags=re.S)
    for number, line in enumerate(text.split('\n'), 1):
        if line.lstrip().startswith(('SsChangeImage=', '[', '<If ')):
            continue
        for token in re.split(r'(<[^>]*>?|#KW|#P\([^)]*\)|｛[^｝]*｝)', line):
            if not token.strip():
                continue
            if token in ('#KW', '<KW>'):
                kind = 'wait'
            elif token.startswith('｛'):
                kind = 'speaker'
            elif token.startswith('<SltAdd '):
                kind = 'choice'
            elif token.startswith(('<', '#P(')):
                kind = 'control'
            else:
                kind = 'text'
            yield number, kind, token


def self_test():
    packed = b'RZ' + struct.pack('>I', 3) + zlib.compress(b'abc')
    index = b''.join(b'\x88\x04' + name.encode('utf-16le') + b'\0\0' for name in ('/a', '/b'))
    index += b'\xc8\x02 ' + struct.pack('<II', 0, len(packed)) + b'\xc8\x020' + struct.pack('<HH', len(packed), 1)
    assert [data for meta, data in members(index, packed + b'x')] == [b'abc', b'x']
    sample = '｛甲｝\r\r\n前<KW><WinClear ON>後#KW//注\n<WinClear ON\n乙'
    assert [(number, token) for number, kind, token in events(sample) if kind != 'control'] == [
        (1, '｛甲｝'), (2, '前'), (2, '<KW>'), (2, '後'), (2, '#KW'), (4, '乙')]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, nargs='?', help='directory containing script.memfs and script.membody')
    parser.add_argument('--self-test', action='store_true', help='use synthetic data only')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        print('PASS')
    elif args.folder:
        for metadata, data in members((args.folder / 'script.memfs').read_bytes(), (args.folder / 'script.membody').read_bytes()):
            print(json.dumps(metadata, ensure_ascii=False))
    else:
        parser.error('supply folder or --self-test')
