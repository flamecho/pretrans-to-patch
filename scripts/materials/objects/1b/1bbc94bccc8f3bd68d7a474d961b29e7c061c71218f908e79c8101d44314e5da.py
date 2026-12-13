"""Extract KAG scenario text from Bocchi Produce's XP3 archive."""
from __future__ import annotations
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
import re
import struct
import zlib
from pathlib import Path
XP3_SIGNATURE = b'XP3\r\n \n\x1a\x8bg\x01'
TAG_RE = re.compile('\\[([^\\]\\r\\n]*)\\]')
ATTRIBUTE_RE = re.compile('([A-Za-z][A-Za-z0-9_]*)\\s*=\\s*"((?:\\\\.|[^"])*)"')
SCENARIO_RE = re.compile('([^\\t]+\\.txt)\\s*$', re.IGNORECASE)
MACRO_TEXT = _ptp_config.value('macro_text_3f9dcb74e9')

def read_index(data: bytes) -> bytes:
    if not data.startswith(XP3_SIGNATURE):
        raise ValueError('not a KiriKiri XP3 archive')
    index_offset = struct.unpack_from('<Q', data, 11)[0]
    if index_offset + 17 > len(data):
        raise ValueError('invalid XP3 index offset')
    if struct.unpack_from('<I', data, index_offset)[0] == 128:
        index_offset = struct.unpack_from('<Q', data, index_offset + 9)[0]
    block_type = data[index_offset]
    packed_size = struct.unpack_from('<Q', data, index_offset + 1)[0]
    unpacked_size = struct.unpack_from('<Q', data, index_offset + 9)[0]
    start = index_offset + (17 if block_type == 1 else 9)
    end = start + packed_size
    if end > len(data):
        raise ValueError('truncated XP3 index')
    contents = data[start:end]
    if block_type == 1:
        contents = zlib.decompress(contents)
    elif block_type != 0:
        raise ValueError(f'unsupported XP3 index type: {block_type}')
    if len(contents) != unpacked_size:
        raise ValueError('XP3 index size mismatch')
    return contents

def parse_entries(index: bytes) -> dict[str, dict[str, object]]:
    entries: dict[str, dict[str, object]] = {}
    offset = 0
    while offset + 12 <= len(index):
        tag = index[offset:offset + 4]
        size = struct.unpack_from('<Q', index, offset + 4)[0]
        end = offset + 12 + size
        if end > len(index):
            raise ValueError('truncated XP3 entry')
        if tag != b'File':
            break
        payload = index[offset + 12:end]
        entry: dict[str, object] = {'segments': []}
        cursor = 0
        while cursor + 12 <= len(payload):
            section = payload[cursor:cursor + 4]
            section_size = struct.unpack_from('<Q', payload, cursor + 4)[0]
            section_end = cursor + 12 + section_size
            if section_end > len(payload):
                raise ValueError('truncated XP3 entry section')
            contents = payload[cursor + 12:section_end]
            if section == b'info':
                if len(contents) < 22:
                    raise ValueError('short XP3 info section')
                name_length = struct.unpack_from('<H', contents, 20)[0]
                name_end = 22 + name_length * 2
                if name_end > len(contents):
                    raise ValueError('invalid XP3 filename length')
                entry['encrypted'] = bool(struct.unpack_from('<I', contents, 0)[0])
                entry['unpacked_size'] = struct.unpack_from('<Q', contents, 4)[0]
                entry['packed_size'] = struct.unpack_from('<Q', contents, 12)[0]
                entry['name'] = contents[22:name_end].decode('utf-16-le', 'strict')
            elif section == b'segm':
                if section_size % 28:
                    raise ValueError('invalid XP3 segment table size')
                segments = entry['segments']
                assert isinstance(segments, list)
                for segment_offset in range(0, section_size, 28):
                    segments.append(struct.unpack_from('<IQQQ', contents, segment_offset))
            cursor = section_end
        name = entry.get('name')
        if isinstance(name, str):
            entries[name] = entry
        offset = end
    return entries

def read_entry(data: bytes, entry: dict[str, object]) -> bytes:
    segments = entry['segments']
    assert isinstance(segments, list)
    contents = bytearray()
    for compressed, offset, unpacked_size, packed_size in segments:
        end = offset + packed_size
        if end > len(data):
            raise ValueError('XP3 segment points outside archive')
        segment = data[offset:end]
        if compressed & 1:
            segment = zlib.decompress(segment)
        if len(segment) != unpacked_size:
            raise ValueError(f"XP3 segment size mismatch in {entry.get('name')}")
        contents.extend(segment)
    if len(contents) != entry['unpacked_size']:
        raise ValueError(f"XP3 file size mismatch in {entry.get('name')}")
    return bytes(contents)

def scenario_order(listing: str) -> list[str]:
    names = []
    for line in listing.splitlines():
        match = SCENARIO_RE.search(line)
        if match:
            names.append(match.group(1).strip())
    if not names:
        raise ValueError('scenario list contains no .txt entries')
    if len(names) != len(set(names)):
        raise ValueError('duplicate scenario filename in scenario list')
    return names

def extract_text(archive_path: Path) -> tuple[list[str], dict[str, object]]:
    data = archive_path.read_bytes()
    index = read_index(data)
    entries = parse_entries(index)
    list_entry = entries.get('scenario/!scnlist.txt')
    if list_entry is None:
        raise FileNotFoundError('scenario/!scnlist.txt not found')
    listing = read_entry(data, list_entry).decode('cp932', 'strict')
    names = scenario_order(listing)
    output: list[str] = []
    file_stats = []
    message_count = 0
    choice_count = 0
    speaker_counts: dict[str, int] = {}
    macro_counts_all: dict[str, int] = {}
    for name in names:
        entry_name = f'scenario/{name}'
        entry = entries.get(entry_name)
        if entry is None:
            raise FileNotFoundError(f'scenario file missing from XP3: {entry_name}')
        source = read_entry(data, entry).decode('cp932', 'strict')
        story_lines = []
        pending_text: list[str] = []
        choices = 0
        macro_counts: dict[str, int] = {}

        def flush_text() -> None:
            text = ''.join(pending_text).strip()
            pending_text.clear()
            if text:
                story_lines.append(text)
        for raw_line in source.splitlines():
            line = expand_macros(raw_line.strip(), macro_counts)
            if not line or line.startswith((';', '*')):
                flush_text()
                continue
            for match in TAG_RE.finditer(line):
                tag = match.group(1)
                if not tag.lower().startswith('seladd'):
                    continue
                attrs = {key.lower(): value for key, value in ATTRIBUTE_RE.findall(tag)}
                choice = attrs.get('text', '').replace('\\"', '"').strip()
                if choice:
                    flush_text()
                    story_lines.append(choice)
                    choices += 1
            text = TAG_RE.sub('', line).strip()
            if text:
                if text.startswith('【') and text.endswith('】'):
                    speaker = text[1:-1]
                    speaker_counts[speaker] = speaker_counts.get(speaker, 0) + 1
                pending_text.append(text)
            elif TAG_RE.search(line):
                flush_text()
        flush_text()
        if not story_lines:
            continue
        output.append(f'◆ {Path(name).stem}')
        output.extend(story_lines)
        message_count += len(story_lines) - choices
        choice_count += choices
        for macro, count in macro_counts.items():
            macro_counts_all[macro] = macro_counts_all.get(macro, 0) + count
        file_stats.append({'file': name, 'lines': len(story_lines), 'choices': choices})
    stats = {'xp3_entries': len(entries), 'encrypted_flagged_entries': sum((bool(item.get('encrypted')) for item in entries.values())), 'scenario_files_listed': len(names), 'scenario_files_extracted': len(file_stats), 'messages_and_narration': message_count, 'choices': choice_count, 'output_lines': len(output), 'default_surname': '橘花', 'default_name': '絵磨', 'expanded_name_macros': macro_counts_all, 'speakers': speaker_counts, 'files': file_stats}
    return (output, stats)

def expand_macros(text: str, counts: dict[str, int]) -> str:
    for macro, value in MACRO_TEXT.items():
        count = text.count(f'[{macro}]')
        if count:
            counts[macro] = counts.get(macro, 0) + count
            text = text.replace(f'[{macro}]', value)
    return text

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xp3', type=Path, help='KiriKiri data.xp3 archive')
    parser.add_argument('output', type=Path)
    parser.add_argument('--stats', type=Path)
    args = parser.parse_args()
    lines, stats = extract_text(args.xp3)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig', newline='\n')
    if args.stats:
        args.stats.parent.mkdir(parents=True, exist_ok=True)
        args.stats.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in stats.items() if key not in {'speakers', 'files'}}, ensure_ascii=True))
if __name__ == '__main__':
    main()
