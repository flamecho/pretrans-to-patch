import argparse
import hashlib
import json
import re
import struct
from pathlib import Path
ROOT = Path(__file__).parent
SOURCE_ELF = ROOT / 'EBOOT.ELF'
TRANSLATIONS = ROOT / 'eboot_translations.json'
GLYPH_MAP = ROOT / 'glyph_map_eboot_ready.json'
OUTPUT_ELF = ROOT / 'EBOOT.patched_20261201.ELF'
AUDIT_JSON = ROOT / 'eboot_patch_audit_20261201.json'

def encode_target(text, glyph_map):
    out = bytearray()
    for char in text:
        code = ord(char)
        if char == '\x00' or char == '\r':
            raise ValueError(f'Unsupported control character U+{code:04X}')
        if code < 128:
            out.append(code)
            continue
        item = glyph_map.get(char)
        if item is None:
            raise ValueError(f'Missing glyph mapping for U+{code:04X}')
        pair = bytes(item[:2])
        index = item[2]
        if not 0 <= index < 8836:
            raise ValueError(f'Glyph index out of range: {index}')
        out.extend(pair)
    return bytes(out)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--translations', type=Path, default=TRANSLATIONS)
    parser.add_argument('--glyph-map', type=Path, default=GLYPH_MAP)
    parser.add_argument('--output', type=Path, default=OUTPUT_ELF)
    parser.add_argument('--audit', type=Path, default=AUDIT_JSON)
    args = parser.parse_args()
    original = SOURCE_ELF.read_bytes()
    image = bytearray(original)
    rows = json.loads(args.translations.read_text(encoding='utf-8'))
    glyph_map = json.loads(args.glyph_map.read_text(encoding='utf-8'))
    translated = [row for row in rows if row.get('target') is not None]
    intervals = []
    patches = []
    for row in translated:
        offset = row['offset']
        capacity = row['slot_capacity_bytes']
        if int(row['file_offset_hex'], 16) != offset:
            raise AssertionError((row['file_offset_hex'], offset))
        source = row['source'].encode('cp932')
        if len(source) != row['size']:
            raise AssertionError((row['file_offset_hex'], 'source length mismatch'))
        if not 0 <= offset < len(original) or offset + capacity + 1 > len(original):
            raise AssertionError((row['file_offset_hex'], 'slot outside ELF'))
        if original[offset:offset + len(source)] != source or original[offset + len(source)] != 0:
            raise AssertionError((row['file_offset_hex'], 'source bytes changed'))
        if len(source) > capacity:
            raise AssertionError((row['file_offset_hex'], 'source exceeds owned capacity'))
        if original[offset + len(source) + 1:offset + capacity + 1] != bytes(capacity - len(source)):
            raise AssertionError((row['file_offset_hex'], 'nonzero bytes after string'))
        encoded = encode_target(row['target'], glyph_map)
        if len(encoded) > capacity:
            raise AssertionError((row['file_offset_hex'], 'target exceeds owned capacity', len(encoded), capacity))
        if re.findall(b'%[a-zA-Z]', encoded) != re.findall(b'%[a-zA-Z]', source):
            raise AssertionError((row['file_offset_hex'], 'format tokens changed'))
        if encoded.count(b'\n') != source.count(b'\n'):
            raise AssertionError((row['file_offset_hex'], 'line breaks changed'))
        owned_end = offset + capacity + 1
        intervals.append((offset, owned_end, row['file_offset_hex']))
        image[offset:owned_end] = encoded + b'\x00' + bytes(capacity - len(encoded))
        patches.append({'file_offset': offset, 'file_offset_hex': row['file_offset_hex'], 'virtual_address': offset - 256, 'kind': row['kind'], 'source': row['source'], 'target': row['target'], 'owned_capacity_bytes': capacity, 'source_bytes_hex': source.hex(), 'target_bytes_hex': encoded.hex(), 'slot_bytes_including_nul': capacity + 1})
    intervals.sort()
    for left, right in zip(intervals, intervals[1:]):
        if left[1] > right[0]:
            raise AssertionError(('overlapping slots', left, right))
    patched = bytes(image)
    if len(patched) != len(original):
        raise AssertionError('ELF length changed')
    expected_owned = bytearray(len(original))
    for start, end, _ in intervals:
        expected_owned[start:end] = b'\x01' * (end - start)
    changed = [i for i, (a, b) in enumerate(zip(original, patched)) if a != b]
    if any((not expected_owned[i] for i in changed)):
        raise AssertionError('Changed bytes outside translated string slots')
    for row, patch in zip(translated, patches):
        offset = patch['file_offset']
        capacity = patch['owned_capacity_bytes']
        end = image.find(0, offset, offset + capacity + 1)
        if end < 0 or bytes(image[offset:end]) != bytes.fromhex(patch['target_bytes_hex']):
            raise AssertionError((row['file_offset_hex'], 'readback mismatch'))
        if any(image[end + 1:offset + capacity + 1]):
            raise AssertionError((row['file_offset_hex'], 'nonzero tail after readback'))
    args.output.write_bytes(patched)
    audit = {'title': 'クロノスタシア', 'title_id': 'ULJM06359', 'version': '1.01', 'source_elf': SOURCE_ELF.name, 'source_elf_size': len(original), 'source_elf_sha256': hashlib.sha256(original).hexdigest(), 'patched_elf': args.output.name, 'patched_elf_size': len(patched), 'patched_elf_sha256': hashlib.sha256(patched).hexdigest(), 'translation_rows': len(translated), 'changed_byte_count': len(changed), 'change_spans': len([i for i, p in enumerate(changed) if i == 0 or p != changed[i - 1] + 1]), 'patches': patches}
    args.audit.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'patched_elf': str(args.output), 'sha256': audit['patched_elf_sha256'], 'translated_rows': len(translated), 'changed_bytes': len(changed), 'change_spans': audit['change_spans']}, ensure_ascii=False))
if __name__ == '__main__':
    main()
