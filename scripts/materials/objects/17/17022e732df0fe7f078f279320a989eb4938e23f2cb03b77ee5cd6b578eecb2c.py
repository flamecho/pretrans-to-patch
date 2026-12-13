# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Under the Moon (PC-JP) story and choice text from its WSC Rio.arc."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import advhd
from udf import UDF
EXPECTED_ARC_SIZE = 3428833
EXPECTED_ARC_SHA256 = 'c2e9149c9bfc1215989b54e6e89e2dad4ad2d650af615231e2c7905cf7f622d2'
EXPECTED_SCRIPT_COUNT = 567
EXPECTED_STORY_SCRIPT_COUNT = 530
STORY_SCRIPT = re.compile('^T\\d{2}_')
GENERIC = dict(advhd.GENERIC)
GENERIC.update({0: 0, 1: 6, 20: 1, 24: 7, 30: 1, 31: 6, 32: 0, 35: 1, 44: 6, 50: 2, 58: 7, 64: 1, 74: 4, 76: 1, 88: 6, 90: 4, 92: 2, 94: 1, 100: 1, 104: 2, 120: 8, 121: 1, 129: 1, 144: 4, 150: 16, 151: 1, 171: 0, 200: 0, 206: 1, 225: 1, 232: 6, 236: 1, 244: 6, 246: 1, 250: 7, 252: 9, 253: 3, 254: 3})
STRING = dict(advhd.STRING)
STRING.update({33: 3, 65: 3, 83: 0, 95: 0, 113: 0})
STRING.pop(35, None)
DOUBLE_STRING = dict(advhd.DOUBLESTRING)
DOUBLE_STRING.update({66: 4})
DOUBLE_STRING.pop(65, None)
NARRATION = 65
NARRATION_EXTEND = 182
CHOICE = 2

def read_cstring(data, offset, source):
    end = data.find(b'\x00', offset)
    if end < 0:
        raise ValueError(f'{source}: unterminated string at 0x{offset:X}')
    return (data[offset:end], end + 1)

def decode_text(raw, source, offset):
    try:
        return raw.decode('cp932')
    except UnicodeDecodeError as error:
        raise ValueError(f'{source}: invalid CP932 at 0x{offset:X}: {error}') from error

def clean_text(text):
    return text.replace('\\n', '').replace('\r', '').replace('\n', '').strip()

def read_arc_from_iso(path):
    udf = UDF(str(path))
    try:
        matches = [location for name, is_dir, location in udf.walk() if not is_dir and name.casefold() == '/rio.arc']
        if len(matches) != 1:
            raise ValueError(f'Expected exactly one Rio.arc in UDF image, found {len(matches)}')
        return udf.read_file(matches[0])
    finally:
        udf.f.close()

def parse_arc(data):
    if len(data) != EXPECTED_ARC_SIZE:
        raise ValueError(f'Unexpected Rio.arc size: {len(data)}')
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED_ARC_SHA256:
        raise ValueError(f'Unexpected Rio.arc SHA-256: {digest}')
    if len(data) < 16 or struct.unpack_from('<I', data, 0)[0] != 1:
        raise ValueError('Expected a single-group WSC Rio.arc')
    extension, count, table_offset = struct.unpack_from('<4sII', data, 4)
    if extension != b'WSC\x00' or count != EXPECTED_SCRIPT_COUNT or table_offset != 16:
        raise ValueError(f'Unexpected WSC index: extension={extension!r}, count={count}, table=0x{table_offset:X}')
    table_end = table_offset + count * 17
    if table_end > len(data):
        raise ValueError('WSC member table exceeds Rio.arc')
    entries = []
    seen_names = set()
    expected_offset = table_end
    for entry_index in range(count):
        offset = table_offset + entry_index * 17
        raw_name = data[offset:offset + 9].split(b'\x00', 1)[0]
        try:
            name = raw_name.decode('ascii')
        except UnicodeDecodeError as error:
            raise ValueError(f'Non-ASCII WSC script name in entry {entry_index}') from error
        size, payload_offset = struct.unpack_from('<II', data, offset + 9)
        payload_end = payload_offset + size
        if not name or not re.fullmatch('[A-Z0-9_]+', name) or name in seen_names:
            raise ValueError(f'Invalid or duplicate WSC entry name: {name!r}')
        if payload_offset != expected_offset or payload_end > len(data):
            raise ValueError(f'Invalid WSC member range for {name}')
        entries.append((name, data[payload_offset:payload_end]))
        seen_names.add(name)
        expected_offset = payload_end
    if expected_offset != len(data):
        raise ValueError(f'Unconsumed Rio.arc bytes: 0x{expected_offset:X} / 0x{len(data):X}')
    return (entries, digest)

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
                ignored_label, index = read_cstring(data, index, script)
            else:
                index += 8
            if index > len(data):
                raise ValueError(f'{script}: truncated 0xFF command at 0x{command_offset:X}')
            continue
        if opcode == CHOICE:
            if index + 2 > len(data):
                raise ValueError(f'{script}: truncated choice count at 0x{command_offset:X}')
            choice_count = struct.unpack_from('<H', data, index)[0]
            index += 2
            if choice_count > (len(data) - index) // 6:
                raise ValueError(f'{script}: invalid choice count at 0x{command_offset:X}')
            counts['choice_groups'] += 1
            for choice_index in range(choice_count):
                if index + 2 > len(data):
                    raise ValueError(f'{script}: truncated choice ID at 0x{command_offset:X}')
                index += 2
                raw_choice, index = read_cstring(data, index, script)
                if index + 4 > len(data):
                    raise ValueError(f'{script}: truncated choice action at 0x{command_offset:X}')
                index += 3
                action = data[index]
                index += 1
                if action in DOUBLE_STRING:
                    index += DOUBLE_STRING[action]
                    ignored_name, index = read_cstring(data, index, script)
                    ignored_target, index = read_cstring(data, index, script)
                elif action in STRING:
                    index += STRING[action]
                    ignored_target, index = read_cstring(data, index, script)
                elif action in GENERIC:
                    index += GENERIC[action]
                else:
                    raise ValueError(f'{script}: unknown choice action 0x{action:02X} at 0x{command_offset:X}')
                if index > len(data):
                    raise ValueError(f'{script}: choice action exceeds script at 0x{command_offset:X}')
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
                message_ids.append((opcode, prefix[0] if prefix else 0))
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

def validate_message_ids(script, message_ids):
    expected = 0
    for command_index, (opcode, value) in enumerate(message_ids):
        mask = 4294967295 if opcode == 66 else 255
        if value != expected & mask:
            raise ValueError(f'{script}: message ID {value} at record {command_index}, expected {expected & mask}')
        expected += 1

def extract(arc_data, output_path):
    entries, arc_digest = parse_arc(arc_data)
    lines = []
    total_counts = Counter()
    story_count = 0
    story_bytes = 0
    message_ids_checked = 0
    for script, encrypted in entries:
        if not STORY_SCRIPT.match(script):
            continue
        decoded = advhd.decrypt(encrypted)
        rows, message_ids, counts, soft_breaks = parse_script(script, decoded)
        story_count += 1
        story_bytes += len(encrypted)
        validate_message_ids(script, message_ids)
        message_ids_checked += len(message_ids)
        total_counts.update(counts)
        total_counts['soft_breaks_merged'] += soft_breaks
        lines.extend(rows)
    if story_count != EXPECTED_STORY_SCRIPT_COUNT:
        raise ValueError(f'Expected {EXPECTED_STORY_SCRIPT_COUNT} story scripts, found {story_count}')
    if total_counts['dialogue_records'] != total_counts['dialogue_rows']:
        raise ValueError('Empty dialogue record requires source review')
    if total_counts['narration_records'] != total_counts['narration_rows']:
        raise ValueError('Empty narration record requires source review')
    if total_counts['choices'] != 254 or len(lines) != 27753:
        raise ValueError(f"Unexpected story coverage: choices={total_counts['choices']}, rows={len(lines)}")
    payload = b'\xef\xbb\xbf' + ('\n'.join(lines) + '\n').encode('utf-8')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        if output_path.read_bytes() != payload:
            raise FileExistsError(f'Refusing to overwrite a different file: {output_path}')
    else:
        output_path.write_bytes(payload)
    report = {'rio_arc_bytes': len(arc_data), 'rio_arc_sha256': arc_digest, 'script_count': len(entries), 'story_scripts': story_count, 'story_bytes': story_bytes, 'dialogue_rows': total_counts['dialogue_rows'], 'narration_rows': total_counts['narration_rows'], 'choice_rows': total_counts['choices'], 'choice_groups': total_counts['choice_groups'], 'soft_breaks_merged': total_counts['soft_breaks_merged'], 'message_ids_checked': message_ids_checked, 'output_rows': len(lines), 'output_bytes': len(payload), 'output_sha256': hashlib.sha256(payload).hexdigest(), 'output': str(output_path)}
    print(json.dumps(report, ensure_ascii=False))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--iso', type=Path, help='UDF image containing Rio.arc')
    source.add_argument('--arc', type=Path, help='extracted Rio.arc')
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    arc_data = read_arc_from_iso(args.iso) if args.iso else args.arc.read_bytes()
    extract(arc_data, args.out)
if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, struct.error) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        raise SystemExit(1)
