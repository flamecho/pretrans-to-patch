# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract story text and choices from Under the Moon ～つきいろ絵本～ Rio.arc."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import advhd
EXPECTED_ARC_SIZE = 1307339
EXPECTED_ARC_SHA256 = 'a45d382d30e33081e14d7b38ff4db90d6ae22dd0706ef8749c151f9084fab960'
EXPECTED_SCRIPT_COUNT = 241
EXPECTED_STORY_SCRIPT_COUNT = 204
EXPECTED_OUTPUT_LINES = 11317
STORY_SCRIPT = re.compile('^FD\\d+_')
GENERIC_OVERRIDES = {0: 0, 1: 10, 20: 1, 30: 1, 32: 0, 44: 6, 50: 2, 74: 4, 76: 1, 90: 4, 92: 2, 94: 1, 100: 1, 104: 2, 120: 8, 121: 1, 129: 1, 144: 4, 150: 16, 160: 4, 171: 0, 200: 0, 206: 1, 232: 6, 236: 1, 244: 0, 250: 7, 252: 9, 253: 3, 254: 3}
STRING_OVERRIDES = {33: 3, 65: 3, 72: 10, 83: 0, 113: 0}
DOUBLE_STRING_OVERRIDES = {66: 4}
NARRATION = 65
NARRATION_EXTEND = 182
CHOICE = 2
GENERIC = dict(advhd.GENERIC)
GENERIC.update(GENERIC_OVERRIDES)
GENERIC[35] = 1
STRING = dict(advhd.STRING)
STRING.update(STRING_OVERRIDES)
STRING.pop(35, None)
DOUBLE_STRING = dict(advhd.DOUBLESTRING)
DOUBLE_STRING.update(DOUBLE_STRING_OVERRIDES)
DOUBLE_STRING.pop(65, None)

def read_cstring(data, offset, script):
    end = data.find(b'\x00', offset)
    if end < 0:
        raise ValueError(f'{script}: unterminated string at 0x{offset:X}')
    return (data[offset:end], end + 1)

def decode_text(raw, script, offset):
    try:
        return raw.decode('cp932')
    except UnicodeDecodeError as error:
        raise ValueError(f'{script}: invalid CP932 at 0x{offset:X}: {error}') from error

def clean_text(text):
    return text.replace('\\n', '').replace('\r', '').replace('\n', '').strip()

def parse_script(script, data):
    index = 0
    output = []
    message_ids = []
    counts = Counter()
    soft_breaks = 0
    ended = False
    while index < len(data):
        command_offset = index
        opcode = data[index]
        index += 1
        if opcode == 255:
            if index == len(data):
                ended = True
                break
            if data[index] == 255:
                index += 5
                _, index = read_cstring(data, index, script)
            else:
                index += 8
            continue
        if opcode == CHOICE:
            if index + 2 > len(data):
                raise ValueError(f'{script}: truncated choice count at 0x{command_offset:X}')
            choice_count = struct.unpack_from('<H', data, index)[0]
            index += 2
            for _ in range(choice_count):
                index += 2
                raw_choice, index = read_cstring(data, index, script)
                index += 3
                if index >= len(data):
                    raise ValueError(f'{script}: truncated choice action at 0x{command_offset:X}')
                action = data[index]
                index += 1
                if action in DOUBLE_STRING:
                    index += DOUBLE_STRING[action]
                    _, index = read_cstring(data, index, script)
                    _, index = read_cstring(data, index, script)
                elif action in STRING:
                    index += STRING[action]
                    _, index = read_cstring(data, index, script)
                elif action in GENERIC:
                    index += GENERIC[action]
                else:
                    raise ValueError(f'{script}: unknown choice action 0x{action:02X} at 0x{command_offset:X}')
                text = clean_text(decode_text(raw_choice, script, command_offset))
                if text:
                    output.append(text)
                    counts['choices'] += 1
            continue
        if opcode in DOUBLE_STRING:
            width = DOUBLE_STRING[opcode]
            if index + width > len(data):
                raise ValueError(f'{script}: truncated dialogue prefix at 0x{command_offset:X}')
            prefix = data[index:index + width]
            index += width
            raw_name, index = read_cstring(data, index, script)
            raw_text, index = read_cstring(data, index, script)
            speaker = decode_text(raw_name, script, command_offset)
            text = clean_text(decode_text(raw_text, script, command_offset))
            message_ids.append((opcode, struct.unpack('<I', prefix)[0]))
            counts['dialogue_records'] += 1
            counts['speakers'] += bool(speaker)
            soft_breaks += raw_text.count(b'\\n')
            if text:
                output.append(speaker + text if speaker else text)
                counts['dialogue_rows'] += 1
            continue
        if opcode in STRING:
            width = STRING[opcode]
            if index + width > len(data):
                raise ValueError(f'{script}: truncated string prefix at 0x{command_offset:X}')
            prefix = data[index:index + width]
            index += width
            raw_text, index = read_cstring(data, index, script)
            if opcode in (NARRATION, NARRATION_EXTEND):
                text = clean_text(decode_text(raw_text, script, command_offset))
                message_id = prefix[0] if prefix else 0
                message_ids.append((opcode, message_id))
                counts['narration_records'] += 1
                soft_breaks += raw_text.count(b'\\n')
                if text:
                    output.append(text)
                    counts['narration_rows'] += 1
            continue
        if opcode in GENERIC:
            index += GENERIC[opcode]
            if index > len(data):
                raise ValueError(f'{script}: opcode 0x{opcode:02X} exceeds script at 0x{command_offset:X}')
            continue
        raise ValueError(f'{script}: unknown opcode 0x{opcode:02X} at 0x{command_offset:X}')
    if not ended:
        raise ValueError(f'{script}: did not reach terminal 0xFF')
    if index != len(data):
        raise ValueError(f'{script}: parser ended at 0x{index:X}, length 0x{len(data):X}')
    return (output, message_ids, counts, soft_breaks)

def load_arc(path):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if len(data) != EXPECTED_ARC_SIZE or digest != EXPECTED_ARC_SHA256:
        raise ValueError(f'Unexpected Rio.arc build: size={len(data)}, sha256={digest}')
    if len(data) < 16 or struct.unpack_from('<I', data, 0)[0] != 1:
        raise ValueError('Expected a single-group Rio.arc')
    tag, count, table_offset = struct.unpack_from('<4sII', data, 4)
    if tag != b'WSC\x00' or count != EXPECTED_SCRIPT_COUNT or table_offset != 16:
        raise ValueError(f'Unexpected WSC index: tag={tag!r}, count={count}, offset=0x{table_offset:X}')
    table_end = table_offset + count * 17
    if table_end > len(data):
        raise ValueError('WSC index exceeds Rio.arc')
    entries = []
    seen_names = set()
    expected_offset = table_end
    for entry_index in range(count):
        offset = table_offset + entry_index * 17
        raw_name = data[offset:offset + 9].split(b'\x00', 1)[0]
        name = raw_name.decode('ascii')
        size, payload_offset = struct.unpack_from('<II', data, offset + 9)
        if not name or name in seen_names:
            raise ValueError(f'Invalid or duplicate WSC entry name: {name!r}')
        if payload_offset != expected_offset:
            raise ValueError(f'Non-contiguous WSC member {name}: 0x{payload_offset:X} != 0x{expected_offset:X}')
        payload_end = payload_offset + size
        if payload_end > len(data):
            raise ValueError(f'WSC member exceeds Rio.arc: {name}')
        entries.append((name, advhd.decrypt(data[payload_offset:payload_end])))
        seen_names.add(name)
        expected_offset = payload_end
    if expected_offset != len(data):
        raise ValueError(f'Unconsumed Rio.arc bytes: 0x{expected_offset:X} / 0x{len(data):X}')
    return (entries, digest)

def build(arc_path, output_path):
    entries, digest = load_arc(arc_path)
    lines = []
    total_counts = Counter()
    story_count = 0
    excluded_visible = []
    message_id_discontinuities = []
    for script, data in entries:
        rows, message_ids, counts, soft_breaks = parse_script(script, data)
        total_counts.update(counts)
        total_counts['soft_breaks'] += soft_breaks
        is_story = bool(STORY_SCRIPT.match(script))
        if is_story:
            story_count += 1
            expected_id = 0
            previous_delta = 0
            for command_index, (opcode, message_id) in enumerate(message_ids):
                mask = 4294967295 if opcode == 66 else 255
                delta = message_id - (expected_id & mask) & mask
                if delta != previous_delta:
                    if delta:
                        message_id_discontinuities.append((script, command_index, message_id, expected_id & mask))
                    previous_delta = delta
                expected_id += 1
            lines.extend(rows)
        elif rows:
            excluded_visible.append((script, len(rows)))
    if story_count != EXPECTED_STORY_SCRIPT_COUNT:
        raise ValueError(f'Expected {EXPECTED_STORY_SCRIPT_COUNT} story scripts, found {story_count}')
    if excluded_visible:
        raise ValueError(f'Non-story scripts contain visible text requiring classification: {excluded_visible[:8]}')
    if total_counts['narration_rows'] != 5434 or total_counts['dialogue_rows'] != 5785:
        raise ValueError(f'Unexpected story message counts: {dict(total_counts)}')
    if total_counts['choices'] != 98 or len(lines) != EXPECTED_OUTPUT_LINES:
        raise ValueError(f"Unexpected output coverage: choices={total_counts['choices']}, lines={len(lines)}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open('w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(lines) + '\n')
    output_digest = hashlib.sha256(output_path.read_bytes()).hexdigest()
    report = {'scripts': len(entries), 'story_scripts': story_count, 'narration_rows': total_counts['narration_rows'], 'dialogue_rows': total_counts['dialogue_rows'], 'choice_rows': total_counts['choices'], 'output_lines': len(lines), 'speaker_tags': total_counts['speakers'], 'soft_breaks_merged': total_counts['soft_breaks'], 'message_id_discontinuities': message_id_discontinuities, 'rio_arc_sha256': digest, 'output_sha256': output_digest}
    print(json.dumps(report, ensure_ascii=False))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arc', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    build(args.arc, args.out)
if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, struct.error) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        raise SystemExit(1)
