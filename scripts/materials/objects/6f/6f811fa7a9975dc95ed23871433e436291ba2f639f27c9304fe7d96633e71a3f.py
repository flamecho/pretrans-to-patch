"""Inventory Japanese C strings embedded in Yamiiro's native NSO."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import struct
import zipfile
from a64_refs import refs

def has_japanese(text):
    return any(('\u3040' <= char <= 'ヿ' or '一' <= char <= '鿿' for char in text))

def inventory(work):
    native = (work / 'main.flat').read_bytes()
    nso = (work / 'main').read_bytes()
    text_size = struct.unpack_from('<I', nso, 24)[0]
    _, rodata_start, rodata_size = struct.unpack_from('<III', nso, 32)
    rodata_end = rodata_start + rodata_size
    refs_by_target = {}
    for instruction, target in refs(native, text_size).items():
        refs_by_target.setdefault(target, []).append(instruction)
    records = []
    position = rodata_start
    while position < rodata_end:
        end = native.find(b'\x00', position, rodata_end)
        if end < 0:
            break
        try:
            source = native[position:end].decode('utf-8')
        except UnicodeDecodeError:
            source = ''
        if source and has_japanese(source):
            uses = sorted({instruction for target, instructions in refs_by_target.items() if position <= target <= end for instruction in instructions})
            records.append({'offset': position, 'end': end, 'source': source, 'utf8_bytes': end - position, 'direct_refs': uses})
        position = end + 1
    return records

def load_translations(database):
    exact = {}
    normalized = {}
    invalid = 0
    with zipfile.ZipFile(database) as archive, sqlite3.connect(':memory:') as connection:
        member = next((name for name in archive.namelist() if name.endswith('.sqlite')))
        connection.deserialize(archive.read(member))
        for source, origin, body in connection.execute('select source, origin, machineTrans from artificialtrans'):
            try:
                translation = json.loads(body or '{}').get('rengong')
            except (TypeError, json.JSONDecodeError):
                invalid += 1
                continue
            if not isinstance(translation, str) or not translation.strip():
                continue
            for key in {source, origin} - {None, ''}:
                exact.setdefault(key, set()).add(translation)
                canonical = re.sub('\\s+', '', key)
                normalized.setdefault(canonical, set()).add(translation)
    return (exact, normalized, invalid)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--database', type=Path)
    args = parser.parse_args()
    rows = inventory(args.work)
    summary = {'native_japanese_c_strings': len(rows), 'directly_referenced_strings': sum((bool(row['direct_refs']) for row in rows)), 'strings': rows}
    if args.database:
        exact, normalized, invalid = load_translations(args.database)
        matches = []
        for row in rows:
            values = exact.get(row['source'], set())
            values = values or normalized.get(re.sub('\\s+', '', row['source']), set())
            if len(values) == 1:
                matches.append({'offset': row['offset'], 'source': row['source'], 'translation': next(iter(values)), 'refs': row['direct_refs']})
        summary['sqlite_matches'] = matches
        summary['invalid_translation_rows'] = invalid
    output = args.work / 'native_ui_inventory.json'
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Native UI inventory written', output, 'strings', len(rows), 'direct refs', summary['directly_referenced_strings'], flush=True)
if __name__ == '__main__':
    main()
