# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract the verified 2014 アメトカゲ PC ZIP without unpacking media.

Usage: python -B -X utf8 ametokage_extract.py SOURCE.zip --out OUTPUT.txt
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import struct
import zipfile
import ns_extract
SCRIPT_SHA256 = '0bc2c0a5b986b2e5105c0411186baa5679a7c3eeaca9bfddd865e007fe0599ef'
COMMANDS = {'bg', 'bgm', 'bgmstop', 'cl', 'click', 'dwave', 'dwaveload', 'dwaveloop', 'dwaveplay', 'dwaveplayloop', 'dwavestop', 'gosub', 'goto', 'ld', 'lsph', 'mov', 'textoff', 'wait'}

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def unique_member(archive, basename):
    matches = [info for info in archive.infolist() if not info.is_dir() and PureWindowsPath(info.filename).name.lower() == basename]
    if len(matches) != 1:
        raise ValueError(f'Expected one {basename}, found {len(matches)}')
    return matches[0]

def inspect_ns2(archive, info):
    with archive.open(info) as stream:
        first = stream.read(4)
        if len(first) != 4:
            raise ValueError('Truncated NS2 header')
        base, = struct.unpack('<I', first)
        if not 5 <= base <= min(info.file_size, 1 << 20):
            raise ValueError('Unexpected NS2 directory size')
        header = stream.read(base - 4)
    pos, physical = (0, base)
    members = []
    while pos < len(header) and header[pos:pos + 1] == b'"':
        end = header.index(b'"', pos + 1)
        name = header[pos + 1:end].decode('ascii', errors='strict')
        size, = struct.unpack_from('<I', header, end + 1)
        if physical + size > info.file_size:
            raise ValueError('NS2 member outside archive')
        members.append({'name': name, 'offset': physical, 'bytes': size})
        physical += size
        pos = end + 5
    if header[pos:] != b'e' or physical != info.file_size:
        raise ValueError('NS2 directory/tail does not match this build')
    kinds = Counter((PureWindowsPath(row['name']).suffix.lower() for row in members))
    if len(members) != 170 or set(kinds) != {'.png', '.jpg', '.ogg', '.db'}:
        raise ValueError('Unexpected additional NS2 resource type; inspect before extraction')
    databases = [row for row in members if row['name'].lower().endswith('.db')]
    if len(databases) != 1 or databases[0]['name'].lower() != 'system\\thumbs.db':
        raise ValueError('Unexpected database resource')
    return {'entries': len(members), 'directory_bytes': base, 'types': dict(kinds), 'whole_member_extent_coverage': True, 'media_payloads_extracted': False}

def extract(source, output):
    if output.resolve().is_relative_to(Path(__import__('os').environ.get('PRETRANS_PATH_6119D28487A2', 'input/提取结果')).resolve()):
        raise ValueError('The existing 提取结果 directory is protected read-only')
    with zipfile.ZipFile(source) as archive:
        script_info = unique_member(archive, 'nscript.dat')
        raw = archive.read(script_info)
        if hashlib.sha256(raw).hexdigest() != SCRIPT_SHA256:
            raise ValueError('Script build differs; inspect its text consumers before reusing this adapter')
        text = bytes((value ^ 132 for value in raw)).decode('cp932', errors='strict')
        ns2 = inspect_ns2(archive, unique_member(archive, '00.ns2'))
        outer_members = len(archive.infolist())
    lines = text.splitlines()
    start = lines.index('*game_start')
    stop = lines.index('*define')
    if not start < stop or lines[stop - 5].strip() != 'goto *start':
        raise ValueError('Unexpected main-story boundary')
    if not re.search('goto\\s+\\*game_start', text):
        raise ValueError('Main story is not called by the title menu')
    if 'setwindow 50,450,28,4,30,30,0,5,35,1,1' not in text:
        raise ValueError('Unexpected text-window dimensions')
    if not re.search('textgosub\\s+\\*text_btn', text) or not re.search('if %bwait=\\s*0 texec', text):
        raise ValueError('Unexpected text-wait callback')
    expected, commands, source_lines = ([], Counter(), [])
    for number, line in enumerate(lines[start:stop], start + 1):
        stripped = line.strip()
        if not stripped or stripped.startswith((';', '*')):
            continue
        command = re.match('[A-Za-z_]+', stripped)
        if command:
            name = command.group().lower()
            if name not in COMMANDS:
                raise ValueError(f'Unknown story command at line {number}: {name}')
            commands[name] += 1
            continue
        if not line.endswith('\\') or line.count('\\') != 1:
            raise ValueError(f'Unsupported text boundary at line {number}')
        payload = line[:-1]
        if any((ord(char) < 32 for char in payload)) or re.search('[@$%#!/_]', payload):
            raise ValueError(f'Unexpected control or dynamic text at line {number}')
        expected.append(payload)
        source_lines.append(number)
    if len(expected) != 1201 or max(map(len, expected)) > 28 * 4:
        raise ValueError('Unexpected page count or native window-capacity pressure')
    owner = ''
    excluded = []
    for number, line in enumerate(lines[stop:], stop + 1):
        if line.startswith('*'):
            owner = line[1:].strip()
        if line and (not re.match('[A-Za-z_;*\\s]', line)) and line.endswith('\\'):
            excluded.append((number, owner))
    if len(excluded) != 3 or any((owner != 'kaihatu' for _, owner in excluded)):
        raise ValueError('Unaccounted narrative text outside main story')
    if len(re.findall('\\*kaihatu(?![\\w])', text)) != 1:
        raise ValueError('Development-room text now has an inbound reference')
    prior = next((line.strip() for line in reversed(lines[:lines.index('*kaihatu')]) if line.strip() and (not line.lstrip().startswith(';'))))
    if prior != 'return':
        raise ValueError('Possible fallthrough into development-room sample')
    parsed = ns_extract.parse('\n'.join(lines[start:stop]), keep_names=True, mode='dual', clk='')
    rows = ns_extract.render(parsed)
    if rows != expected or parsed.stats['adv_at'] or parsed.stats['names'] or parsed.opts:
        raise ValueError('Engine-parser readback differs from exact source messages')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8-sig', newline='\n') as stream:
        stream.write('\n'.join(rows) + '\n')
    data = output.read_bytes()
    if data != b'\xef\xbb\xbf' + ('\n'.join(expected) + '\n').encode('utf-8'):
        raise ValueError('Final output readback mismatch')
    return {'source': str(source), 'source_sha256': digest(source), 'zip_members': outer_members, 'script_member': script_info.filename, 'script_sha256': SCRIPT_SHA256, 'script_bytes': len(raw), 'source_lines': len(lines), 'decode': 'XOR 0x84 / strict CP932', 'story_start_line': start + 1, 'story_end_before_line': stop + 1, 'text_first_source_line': source_lines[0], 'text_last_source_line': source_lines[-1], 'rows': len(rows), 'click_segments': len(rows), 'pages': len(rows), 'multi_segment_pages': 0, 'choices': 0, 'nameplates': 0, 'dynamic_name_macros': 0, 'longest_chars': max(map(len, rows)), 'native_window': '28 columns x 4 rows; maximum message 77 fullwidth characters', 'excluded_development_sample_rows': len(excluded), 'ns2': ns2, 'story_command_counts': dict(commands), 'exact_source_message_equality': True, 'output': str(output), 'output_bytes': len(data), 'output_sha256': digest(output), 'runtime_tested': False, 'unresolved': []}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--summary', type=Path)
    args = parser.parse_args()
    result = extract(args.source, args.out)
    encoded = json.dumps(result, ensure_ascii=False, indent=2)
    if args.summary:
        with args.summary.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(encoded + '\n')
    print(encoded)
if __name__ == '__main__':
    main()
