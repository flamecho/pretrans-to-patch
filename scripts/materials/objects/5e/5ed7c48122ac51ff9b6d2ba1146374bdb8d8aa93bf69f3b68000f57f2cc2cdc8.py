"""Translate the actual XMB title field, retaining every identity/version key."""
from pathlib import Path
import hashlib
import json
import struct
WORK = Path(__file__).resolve().parents[1]
SOURCE = WORK / 'source/PSP_GAME/PARAM.SFO'
ROOT = WORK / 'production_title_metadata_20261204_r1'
TARGET = '雅恋 ～MIYAKO～ 淡雪之宴'

def parse(data):
    magic, version, keys, values, count = struct.unpack_from('<5I', data)
    if magic != 1179865088:
        raise ValueError("Not the title's native SFO")
    result = {}
    for i in range(count):
        offset = 20 + i * 16
        key_offset, kind, length, capacity, value_offset = struct.unpack_from('<HHIII', data, offset)
        key_start = keys + key_offset
        key = data[key_start:data.index(0, key_start)].decode('ascii')
        start = values + value_offset
        if start + capacity > len(data) or length > capacity:
            raise ValueError('Invalid SFO value extent')
        result[key] = {'entry': offset, 'kind': kind, 'length': length, 'capacity': capacity, 'start': start, 'bytes': data[start:start + capacity]}
    return result

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    if ROOT.exists():
        raise FileExistsError(ROOT)
    before = SOURCE.read_bytes()
    source = parse(before)
    title = source['TITLE']
    if title['kind'] != 516 or title['bytes'][:title['length']].decode('utf-8').rstrip('\x00') != '雅恋 ～MIYAKO～ あわゆきのうたげ':
        raise ValueError('Exact original XMB title differs')
    encoded = TARGET.encode('utf-8') + b'\x00'
    if len(encoded) > title['capacity']:
        raise ValueError('Translated title exceeds original reserved storage')
    after = bytearray(before)
    struct.pack_into('<I', after, title['entry'] + 4, len(encoded))
    start = title['start']
    after[start:start + title['capacity']] = encoded.ljust(title['capacity'], b'\x00')
    output = parse(after)
    for key, item in source.items():
        if key != 'TITLE' and output[key] != item:
            raise ValueError('A source identity/version/metadata field changed')
    allowed = set(range(title['entry'] + 4, title['entry'] + 8)) | set(range(start, start + title['capacity']))
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
    if set(changed) - allowed or len(before) != len(after):
        raise ValueError('Bytes outside exact title storage changed')
    ROOT.mkdir()
    (ROOT / 'PARAM.SFO').write_bytes(after)
    if parse((ROOT / 'PARAM.SFO').read_bytes()) != output:
        raise ValueError('SFO readback differs')
    report = {'date': '2026-12-04', 'status': 'PASS', 'surface': 'PSP XMB text title', 'source': str(SOURCE), 'source_sha256': digest(before), 'target': str(ROOT / 'PARAM.SFO'), 'target_sha256': digest(after), 'source_title': '雅恋 ～MIYAKO～ あわゆきのうたげ', 'target_title': TARGET, 'bytes': len(after), 'changed_byte_count': len(changed), 'changed_offsets': changed, 'disc_id_version_and_other_keys_preserved': True, 'source_modified': False, 'game_runtime_tested': False}
    (ROOT / 'metadata_validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
if __name__ == '__main__':
    main()
