# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Trouble Magia Switch story text from its XCI."""
import argparse
import collections
import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path
import nca_stream_romfs
import switch_nca
import xci_romfs
from _lib import matsurika_extract
VARIANT = re.compile('#T(F1|F2|L1|L2|0)')
SPEAKER_TAG = re.compile('^【(?:CH|C)\\d+】')
CHOICE_TAG = re.compile('^【C\\d+】')
STYLE_TAGS = tuple((re.compile(pattern) for pattern in ('#C\\([^)]*\\)', '#R\\([^)]*\\)', '#P\\([^)]*\\)')))
NAME_MACROS = {'${FirstName}': 'ルチア', '${LastName}': 'ユエン'}
INDEX_NAME = 'Luci_01_robi_hf/Ale_01_night_lng/script.memfs'
BODY_NAME = 'Luci_01_robi_hf/Ale_01_night_lng/script.membody'

def parse_memfs(index, body_length):
    if index[:4] != b'RSON' or struct.unpack_from('<I', index, 4)[0] != len(index):
        raise ValueError('unexpected MEMFS RSON header')
    pos = 18
    while pos < len(index) and index[pos] == 0:
        pos += 1
    pairs = []
    while index[pos:pos + 2] == b'\xc8\x02':
        kind = index[pos + 2]
        fmt = '<II' if kind == 32 else '<HH' if kind == 48 else None
        if fmt is None:
            raise ValueError(f'unknown MEMFS pair type {kind:#x} at {pos:#x}')
        pairs.append(struct.unpack_from(fmt, index, pos + 3))
        pos += 3 + struct.calcsize(fmt)
        while pos < len(index) and index[pos] == 0:
            pos += 1
    names = []
    while pos + 2 <= len(index):
        marker = index.find(b'\x88', pos)
        if marker < 0 or marker + 2 > len(index):
            break
        length = index[marker + 1]
        pos = marker + 2 + length
        try:
            name = index[marker + 2:pos].decode('utf-16-le')
        except UnicodeDecodeError:
            continue
        if name.startswith('/'):
            names.append(name.lstrip('/'))
    if len(pairs) != len(names) or len(names) != len(set(names)):
        raise ValueError(f'MEMFS member mismatch: {len(pairs)} pairs, {len(names)} names')
    spans = sorted(((offset, offset + size) for offset, size in pairs))
    if not spans or spans[0][0] != 0 or spans[-1][1] != body_length:
        raise ValueError('invalid MEMFS member intervals')
    if any((left[1] != right[0] for left, right in zip(spans, spans[1:]))):
        raise ValueError('MEMFS member intervals contain a gap or overlap')
    return list(zip(names, pairs))

def clean_body(text):
    pieces = VARIANT.split(text)
    if len(pieces) > 1:
        selected = [pieces[0]]
        for index in range(1, len(pieces), 2):
            marker, value = (pieces[index], pieces[index + 1])
            if marker in ('F1', 'L1', '0'):
                selected.append(value)
        text = ''.join(selected)
    for pattern in STYLE_TAGS:
        text = pattern.sub('', text)
    text = text.replace('#KW', '')
    for macro, value in NAME_MACROS.items():
        text = text.replace(macro, value)
    text = re.sub('\\r?\\n\\u3000?', '', text)
    return text.replace('\r', '').replace('\n', '').strip(' \t')

def resolve_speaker(value):
    value = SPEAKER_TAG.sub('', value)
    for macro, replacement in NAME_MACROS.items():
        value = value.replace(macro, replacement)
    return value

def extract(source, output, keyset, audit_dir=None):
    keys = switch_nca.load_keys(str(keyset))
    entries = nca_stream_romfs.parse_xci(str(source))
    program_name, program_offset, program_size = max(entries, key=lambda item: item[2])
    program = xci_romfs.Nca(str(source), program_offset, program_size, keys)
    file_data_offset = struct.unpack('<10Q', program.read(0, 80))[9]
    files = {name: (offset, size) for name, offset, size in program.files()}
    if INDEX_NAME not in files or BODY_NAME not in files:
        raise ValueError('main story MEMFS archive is missing')
    index_offset, index_size = files[INDEX_NAME]
    body_offset, body_size = files[BODY_NAME]
    index = program.read_file(index_offset + file_data_offset, index_size)
    body = program.read_file(body_offset + file_data_offset, body_size)
    if len(index) != index_size or len(body) != body_size:
        raise ValueError('short RomFS member read')
    members = parse_memfs(index, len(body))
    scripts = {}
    failures = []
    for name, (offset, size) in members:
        if not re.fullmatch('_bytecode/R0[0-5]/EV.*\\.tatc', name):
            continue
        packed = body[offset:offset + size]
        try:
            if len(packed) != size or packed[:2] != b'RZ':
                raise ValueError('invalid RZ member')
            decoded = zlib.decompress(packed[6:])
            if not decoded.startswith(b'\xc1\xab\xde\xc0KUV '):
                raise ValueError('invalid KUV/TATC header')
            scripts[name] = decoded
        except (ValueError, zlib.error) as error:
            failures.append({'source': name, 'error': str(error)})
    if failures or len(scripts) != 168:
        raise ValueError(f'story script check failed: {len(scripts)} decoded, {len(failures)} failures')
    rows = []
    mapping = []
    pages = []
    commands = collections.Counter()
    empty = 0
    dictionary_references = 0
    choice_prefixes = collections.Counter()
    unresolved = collections.Counter()
    for name in sorted(scripts):
        pool, operations = matsurika_extract.parse_script(scripts[name])
        pending = []
        for operation_index, (command, args) in enumerate(operations):
            commands[command] += 1
            if command == 'KW':
                if len(pending) > 1:
                    merged_text = ''.join((segment['text'] for segment in pending))
                    merged = {'line': len(rows) + 1, 'source': name, 'operation': operation_index, 'kind': 'merged_page', 'segments': [segment['line'] for segment in pending], 'text': merged_text}
                    rows.append(merged)
                    pages.append({'segments': merged['segments'], 'merged': merged['line'], 'merged_text': merged_text})
                pending = []
                continue
            if command in ('WinClear', 'SltRun', 'Return', 'TitleReturn'):
                pending = []
                continue
            if command == 'GuideMess' and len(args) == 1:
                text = clean_body(pool[args[0]])
                kind = 'narration'
                speaker = None
            elif command == 'NameMess' and len(args) == 2:
                speaker = resolve_speaker(pool[args[0]])
                text = speaker + clean_body(pool[args[1]])
                kind = 'named_message'
            elif command == 'SltAdd' and len(args) == 3:
                speaker = None
                text = pool[args[2]]
                marker = CHOICE_TAG.match(text)
                if marker:
                    choice_prefixes[marker.group(0)] += 1
                    text = text[marker.end():]
                text = clean_body(text)
                kind = 'option'
            elif command == 'Mov' and len(args) == 2 and (pool[args[0]] == 'GAMESTR_DictWords'):
                dictionary_references += 1
                continue
            else:
                continue
            if not text:
                empty += 1
                continue
            unresolved.update(re.findall('\\$\\{[^}]+\\}', text))
            row = {'line': len(rows) + 1, 'source': name, 'operation': operation_index, 'kind': kind, 'text': text}
            if speaker is not None:
                row['speaker'] = speaker
            rows.append(row)
            if kind in ('narration', 'named_message'):
                pending.append(row)
    if unresolved:
        raise ValueError(f'unresolved dynamic text: {unresolved}')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as stream:
        stream.write('\n'.join((row['text'] for row in rows)) + '\n')
    summary = {'source': source.name, 'program_nca': program_name, 'scripts': len(scripts), 'rows': len(rows), 'narration': sum((row['kind'] == 'narration' for row in rows)), 'named_messages': sum((row['kind'] == 'named_message' for row in rows)), 'options': sum((row['kind'] == 'option' for row in rows)), 'multi_segment_pages': len(pages), 'dictionary_references': dictionary_references, 'empty_display_calls': empty, 'choice_prefixes_removed': dict(choice_prefixes), 'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'commands': dict(sorted(commands.items()))}
    if audit_dir:
        audit_dir.mkdir(parents=True, exist_ok=True)
        with (audit_dir / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        (audit_dir / 'layout.json').write_text(json.dumps({'pages': pages}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (audit_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return summary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--keyset', type=Path, required=True)
    parser.add_argument('--audit-dir', type=Path)
    args = parser.parse_args()
    print(json.dumps(extract(args.source, args.output, args.keyset, args.audit_dir), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
