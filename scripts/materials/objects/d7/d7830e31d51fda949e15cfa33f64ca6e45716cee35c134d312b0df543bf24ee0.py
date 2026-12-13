"""Inventory typed fields, non-scenario tables and native literals without edits."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'adapters'))
from stcm_layout import layout
import enbu_extract as enbu

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def typed_text(blob, at, end):
    if at < 0 or at + 16 > end:
        return None
    kind, words, active, size = struct.unpack_from('<4I', blob, at)
    if kind or active != 1 or words * 4 != size or (not 4 <= size < 131072) or (at + 16 + size > end):
        return None
    data = blob[at + 16:at + 16 + size]
    zero = data.find(0)
    if zero < 0 or any(data[zero:]) or size != zero + 4 & ~3:
        return None
    try:
        return data[:zero].decode('cp932')
    except UnicodeError:
        return None

def main():
    assigned = set()
    for name in ('aligned_rows.jsonl', 'name_rows.jsonl'):
        for line in (HERE / name).read_text('utf-8').splitlines():
            row = json.loads(line)
            for command, opcode, n, end, _ in row['records']:
                assigned.add((Path(row['file']).name, command + 12 + 12 * n))
    counts = Counter()
    uncovered = defaultdict(lambda: {'count': 0, 'locations': []})
    signatures = []
    source_hashes = {}
    nodes_out = HERE / 'reports/all_typed_fields.jsonl'
    with nodes_out.open('x', encoding='utf-8') as output:
        for path in sorted((HERE / 'original_members/GAME/script').iterdir(), key=lambda p: int(p.name)):
            blob = path.read_bytes()
            source_hashes['script/' + path.name] = {'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest()}
            if not blob.startswith(b'STCM2L'):
                signatures.append({'file': path.name, 'bytes': len(blob), 'head': blob[:64].hex(), 'tail': blob[-64:].hex(), 'magic': blob[:8].decode('ascii', errors='replace'), 'footer_magic': blob[-64:-60].decode('ascii', errors='replace')})
                continue
            commands, refs = layout(blob, 1)
            counts['scripts'] += 1
            counts['commands'] += len(commands)
            counts['typed_references'] += len(refs)
            for offset, (opcode, n, size) in commands.items():
                fields = set()
                for pointer in range(offset + 12, offset + 12 + n * 12, 12):
                    at, = struct.unpack_from('<I', blob, pointer)
                    if offset + 12 + n * 12 <= at < offset + size:
                        fields.add(at)
                for at in range(offset + 12 + n * 12, offset + size - 15, 4):
                    if blob[at:at + 4] == b'\x00\x00\x00\x00' and blob[at + 8:at + 12] == b'\x01\x00\x00\x00':
                        fields.add(at)
                for at in sorted(fields):
                    text = typed_text(blob, at, offset + size)
                    if text is None:
                        continue
                    row = {'file': 'script/' + path.name, 'command': offset, 'opcode': opcode, 'nparams': n, 'header': at, 'text': text, 'already_planned': (path.name, at) in assigned}
                    output.write(json.dumps(row, ensure_ascii=False) + '\n')
                    counts['typed_string_fields'] += 1
                    if not row['already_planned'] and re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', text):
                        key = (opcode, text)
                        entry = uncovered[key]
                        entry['count'] += 1
                        if len(entry['locations']) < 5:
                            entry['locations'].append({k: row[k] for k in ('file', 'command', 'header', 'nparams')})
    leads = [dict(opcode=opcode, text=text, **value) for (opcode, text), value in uncovered.items()]
    dump(HERE / 'reports/unplanned_script_text.json', leads)
    dump(HERE / 'reports/non_stcm_tables.json', signatures)
    dump(HERE / 'reports/original_member_hashes.json', source_hashes)
    native = (HERE / 'main.flat').read_bytes()
    literal_results = {}
    for encoding in ('cp932', 'utf-8'):
        rows = []
        for match in re.finditer(b'[^\\x00]{2,10000}\\x00', native):
            raw = match[0][:-1]
            try:
                text = raw.decode(encoding)
            except UnicodeError:
                continue
            if re.search('[\\u3040-\\u30ff]', text) and (not re.search('[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', text)):
                rows.append({'offset': match.start(), 'bytes': len(raw), 'text': text})
        literal_results[encoding] = rows
    dump(HERE / 'reports/native_literal_leads.json', literal_results)
    dump(HERE / 'reports/additional_surface_summary.json', {'counts': dict(counts), 'unplanned_japanese_groups': len(leads), 'non_stcm_members': len(signatures), 'native_candidates': {key: len(value) for key, value in literal_results.items()}, 'runtime_tested': False})
    print(json.dumps({'counts': dict(counts), 'unplanned_groups': len(leads), 'non_stcm': signatures, 'native_candidates': {key: len(value) for key, value in literal_results.items()}}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
