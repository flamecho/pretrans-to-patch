"""DistortedCode Switch: inspect the verified native SJIS glyph lookup tables."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

class FontMapping:
    def __init__(self, native):
        if len(native) < 0x8530A or len(native) % 2:
            raise ValueError('Expected the flat, address-zero native image for this title revision')
        self.ranges = [struct.unpack_from('<HHH', native, 0x85278+i*6) for i in range(23)]
        if any(a > b or first+b-a >= 7168 for a, b, first in self.ranges):
            raise ValueError('Unsupported font range table')
        self.second = []
        for offset in range(0x85308, min(len(native), 0x85308+65536), 2):
            value = struct.unpack_from('<H', native, offset)[0]
            if not value:
                break
            self.second.append(value)
        else:
            raise ValueError('Unterminated second-level font table')
        if len(set(self.second)) != len(self.second) or 0xEC0+len(self.second) > 7168:
            raise ValueError('Unsupported second-level font table')
        self.second_map = {code: 0xEC0+i for i, code in enumerate(self.second)}

    def glyph_index(self, code):
        if not 0 <= code <= 65535:
            raise ValueError('SJIS code out of range')
        if code < 0x100:
            if code < 0x80:
                return max(0, code-0x20)
            return code-0x40 if code <= 0xDF else None
        if code >= 0x9874:
            return self.second_map.get(code)
        if code >> 8 > 0x88:
            adjusted = code - (1 if code & 0x80 else 0)
            high = (0xFF7700 + (adjusted & 0xFFFF)) >> 8
            return (high*0xBC + (adjusted & 0xFF) + 0x349) & 0xFFFF
        for start, end, index in self.ranges[:20]:
            if start <= code <= end:
                return code-start+index
        return None

    @staticmethod
    def glyph_box(index):
        if not 0 <= index < 7168:
            raise ValueError('Index outside 5600x3200 atlas')
        x = ((index & 15) + (index >> 10)*16)*50
        y = ((index >> 4) & 63)*50
        return [x, y, x+50, y+50]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('flat_native', type=Path)
    parser.add_argument('--source-sha256', required=True, help='Digest of the exact independently reviewed flat native image')
    parser.add_argument('--chars', required=True)
    parser.add_argument('--output', required=True, type=Path, help='New JSON file')
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve() == args.flat_native.resolve():
        parser.error('output must be a new file')
    native = args.flat_native.read_bytes()
    digest = hashlib.sha256(native).hexdigest()
    if digest != args.source_sha256.lower():
        parser.error('native source digest differs')
    mapping = FontMapping(native)
    rows = []
    for char in args.chars:
        try:
            encoded = char.encode('cp932')
        except UnicodeEncodeError:
            rows.append({'character': char, 'supported': False, 'reason': 'not native CP932'})
            continue
        code = int.from_bytes(encoded, 'big')
        index = mapping.glyph_index(code)
        rows.append({'character': char, 'sjis': code, 'index': index,
                     'box': mapping.glyph_box(index) if index is not None else None})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump({'source_sha256': digest, 'atlas_size': [5600, 3200], 'cell_size': 50,
                   'characters': rows, 'runtime_tested': False}, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

if __name__ == '__main__':
    main()
