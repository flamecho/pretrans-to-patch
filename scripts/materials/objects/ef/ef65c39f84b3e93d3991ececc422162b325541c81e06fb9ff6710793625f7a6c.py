# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[PSP-JP]クロノスタシア: PSP MES.DAT scenario and choice text extractor."""
import argparse
import json
import os
import re
import struct
DEFAULT_NAMES = {'$f': 'ルシア', '$n': 'ルーシー', '$a': 'ほりックマ'}
STORY_FILE = re.compile('^(?:0_PRO_|1_KYO_|2_TIO_|3_CLI_|4_EVA_|5_HOL_).+\\.MES$')
RUBY = re.compile('｛[^／｝]*／([^｝]*)｝')
SCENE_METADATA = {'◆シナリオタイトル◆', '回想'}
PADDING = b'\x00' * 64

def parse_commands(segment, start):
    commands = []
    pos = start
    while pos + 2 < len(segment):
        if segment[pos:pos + 64] == PADDING:
            return (commands, pos, 'zero-padding')
        opcode = segment[pos]
        if opcode <= 42:
            end = pos + 3
            if end > len(segment):
                raise ValueError(f'truncated 3-byte opcode at {pos:#x}')
            arg = segment[pos + 1:end]
        elif opcode <= 81:
            end = segment.find(b'\x00', pos + 1)
            if end < 0:
                raise ValueError(f'unterminated string opcode at {pos:#x}')
            raw = segment[pos + 1:end]
            arg = bytes((value + 32 & 255 for value in raw)).decode('cp932', 'replace') if opcode >= 78 else raw.decode('latin1')
            end += 1
        else:
            end = pos + 9
            if end > len(segment):
                raise ValueError(f'truncated 9-byte opcode at {pos:#x}')
            arg = segment[pos + 1:end]
        commands.append((pos, opcode, arg))
        pos = end
    return (commands, pos, 'segment-end')

def clean_text(text):
    text = text.replace('@l', '')
    text = RUBY.sub('\\1', text)
    text = text.replace('\n', '')
    text = text.replace('`', ' ')
    for macro, value in DEFAULT_NAMES.items():
        text = text.replace(macro, value)
    return text.strip(' \t')

def read_files(data):
    count = struct.unpack_from('<I', data, 0)[0]
    names_start = 4 + count * 8
    entries = []
    for index in range(count):
        offset, size = struct.unpack_from('<II', data, 4 + index * 8)
        name_start = names_start + index * 64
        name = data[name_start:name_start + 48].split(b'\x00', 1)[0]
        try:
            name = name.decode('ascii')
        except UnicodeDecodeError as exc:
            raise ValueError(f'non-ASCII filename at entry {index}') from exc
        if not name or offset + size > len(data):
            raise ValueError(f'invalid MES entry {index}: {name!r}')
        entries.append((name, offset, size))
    if len({name for name, _, _ in entries}) != count:
        raise ValueError('duplicate MES filenames')
    if any((entries[index][1] >= entries[index + 1][1] for index in range(count - 1))):
        raise ValueError('MES blocks are not in ascending file order')
    return entries

def extract(mes_path, output_path):
    data = open(mes_path, 'rb').read()
    entries = read_files(data)
    story_entries = [entry for entry in entries if STORY_FILE.match(entry[0])]
    if len(entries) != 172 or len(story_entries) != 137:
        raise ValueError(f'unexpected file counts: {len(entries)} total, {len(story_entries)} story')
    output = []
    stats = {'files': len(entries), 'story_files': len(story_entries), 'commands': 0, 'speaker_tags': 0, 'speaker_prefixes': 0, 'body_commands': 0, 'choice_commands': 0, 'metadata_commands': 0, 'tail_modes': {}, 'macros': {macro: 0 for macro in DEFAULT_NAMES}}
    for name, offset, size in story_entries:
        segment = data[offset:offset + size]
        if len(segment) < 8:
            raise ValueError(f'short script block: {name}')
        item_count, version = struct.unpack_from('<II', segment, 0)
        start = 8 + 6 * item_count - 2
        if version != 3 or not 0 < start < len(segment):
            raise ValueError(f'unexpected script header in {name}: count={item_count}, version={version}, start={start:#x}')
        commands, end_pos, tail_mode = parse_commands(segment, start)
        stats['commands'] += len(commands)
        stats['tail_modes'][tail_mode] = stats['tail_modes'].get(tail_mode, 0) + 1
        remainder = segment[end_pos:]
        if remainder and any(remainder):
            raise ValueError(f'nonzero unparsed tail in {name} at {end_pos:#x}')
        speaker = ''
        for _, opcode, arg in commands:
            if opcode == 78:
                stats['speaker_tags'] += 1
                for macro in DEFAULT_NAMES:
                    stats['macros'][macro] += arg.count(macro)
                speaker = clean_text(arg)
            elif opcode == 79:
                text = clean_text(arg)
                if not text:
                    continue
                if not speaker and text in SCENE_METADATA:
                    stats['metadata_commands'] += 1
                    continue
                for macro in DEFAULT_NAMES:
                    stats['macros'][macro] += arg.count(macro)
                name_prefix = speaker if text.lstrip(' \t\u3000').startswith(('「', '（', '『')) else ''
                stats['speaker_prefixes'] += bool(name_prefix)
                output.append(f'{name_prefix}{text}')
                stats['body_commands'] += 1
            elif opcode == 80:
                text = clean_text(arg)
                if text:
                    for macro in DEFAULT_NAMES:
                        stats['macros'][macro] += arg.count(macro)
                    output.append(text)
                    stats['choice_commands'] += 1
    if not output or stats['body_commands'] == 0:
        raise ValueError('no story text extracted')
    unresolved = [macro for macro in DEFAULT_NAMES if any((macro in line for line in output))]
    if unresolved:
        raise ValueError(f'unresolved name macros: {unresolved}')
    output_path = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8-sig', newline='\n') as out:
        out.write('\n'.join(output) + '\n')
    stats['rows'] = len(output)
    stats['output'] = output_path
    print(json.dumps(stats, ensure_ascii=False))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mes')
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    extract(args.mes, args.out)
if __name__ == '__main__':
    main()
