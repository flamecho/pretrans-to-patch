"""Extract LoveDrops PS2 story messages from its mirrored ROM catalog."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
import re
import struct
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
SECTOR_SIZE = 2048
ROM_LBA = 280000
ROM_MAGIC = b'ROM '
ROM_VERSION = 65538
ROM_CATALOG_SECTORS = 131
ROM_GROUPS = set(range(10)) | {65535}
HALFWIDTH_MAP = {161: '。', 162: '「', 163: '」', 164: '、', 165: '…', 176: 'ー'}
for _value in range(166, 222):
    _halfwidth = bytes([_value]).decode('cp932')
    _fullwidth = unicodedata.normalize('NFKC', _halfwidth)
    HALFWIDTH_MAP[_value] = chr(ord(_fullwidth) - 96) if len(_fullwidth) == 1 and 12449 <= ord(_fullwidth) <= 12534 else _fullwidth
HALFWIDTH_MAP[222] = '！'
HALFWIDTH_MAP[223] = '？'
OPAQUE_MARKERS = set(';{}|^#<>%_')
SYMBOL_ONLY_TEXT = re.compile('^[○△×%#¥*~?！]+$')
VOICE_ID = re.compile(b'(?=[A-Z0-9_]{2,24}\\.)[A-Z][A-Z0-9_]*[0-9][A-Z0-9_]*\\.')

@dataclass(frozen=True)
class RootEntry:
    name: str
    flags: int
    offset: int
    size: int

    @property
    def is_directory(self) -> bool:
        return bool(self.flags & 2147483648)

@dataclass(frozen=True)
class Message:
    offset: int
    record_id: int
    group_id: int
    body: bytes

def crc16_ccitt_false(data: bytes) -> int:
    checksum = 65535
    for value in data:
        checksum ^= value << 8
        for _ in range(8):
            checksum = (checksum << 1 ^ (4129 if checksum & 32768 else 0)) & 65535
    return checksum

def read_rom_catalog(iso_path: Path) -> tuple[bytes, int]:
    with iso_path.open('rb') as source:
        source.seek(ROM_LBA * SECTOR_SIZE)
        header = source.read(16)
        if len(header) != 16 or header[:4] != ROM_MAGIC:
            raise ValueError('ROM catalog header not found at LBA 280000')
        version, sectors, checksum_word = struct.unpack_from('<III', header, 4)
        if version != ROM_VERSION:
            raise ValueError(f'unexpected ROM version: {version:#010x}')
        if sectors != ROM_CATALOG_SECTORS:
            raise ValueError(f'unexpected ROM catalog size: {sectors} sectors')
        if checksum_word >> 16:
            raise ValueError(f'unexpected CRC16 header value: {checksum_word:#010x}')
        block_size = sectors * SECTOR_SIZE
        source.seek(ROM_LBA * SECTOR_SIZE)
        mirrored = source.read(block_size * 2)
    if len(mirrored) != block_size * 2:
        raise ValueError('truncated mirrored ROM catalog')
    decoded = bytearray(mirrored[:block_size])
    mirror = mirrored[block_size:]
    for index in range(16, block_size):
        decoded[index] ^= mirror[index]
    checksum = crc16_ccitt_false(decoded[16:])
    if checksum != checksum_word & 65535:
        raise ValueError(f'ROM catalog CRC16 mismatch: expected {checksum_word & 65535:#06x}, got {checksum:#06x}')
    return (bytes(decoded), sectors)

def read_directory(index: bytes, table_offset: int) -> list[RootEntry]:
    if table_offset < 0 or table_offset + 4 > len(index):
        raise ValueError(f'directory table header out of range: {table_offset:#x}')
    count = struct.unpack_from('<I', index, table_offset)[0]
    table_end = table_offset + 4 + count * 12
    if table_end > len(index):
        raise ValueError(f'directory table exceeds catalog: {table_offset:#x} count={count}')
    entries = []
    for item_index in range(count):
        record_offset = table_offset + 4 + item_index * 12
        name_ref, offset, size = struct.unpack_from('<III', index, record_offset)
        name_offset = table_offset + (name_ref & 16777215)
        name_end = index.find(b'\x00', name_offset)
        if name_offset < table_offset or name_end < 0:
            raise ValueError(f'invalid name reference at {record_offset:#x}')
        name = index[name_offset:name_end].decode('ascii', 'strict')
        entries.append(RootEntry(name, name_ref, offset, size))
    return entries

def walk_catalog(index: bytes) -> tuple[list[RootEntry], list[RootEntry], int]:
    root = read_directory(index, 16)
    files: list[RootEntry] = []
    directories: list[RootEntry] = []
    table_offsets = {16}

    def visit(entries: list[RootEntry]) -> None:
        for entry in entries:
            if entry.name in ('.', '..'):
                continue
            if not entry.is_directory:
                files.append(entry)
                continue
            directories.append(entry)
            child_offset = entry.offset * 16
            if child_offset in table_offsets:
                raise ValueError(f'duplicate or cyclic directory table: {entry.name}')
            table_offsets.add(child_offset)
            visit(read_directory(index, child_offset))
    visit(root)
    return (files, directories, len(table_offsets))

def find_main_snr(files: list[RootEntry]) -> RootEntry:
    matches = [entry for entry in files if entry.name.lower() == 'main.snr']
    if len(matches) != 1:
        raise ValueError(f'expected one main.snr entry, found {len(matches)}')
    return matches[0]

def extract_file(iso_path: Path, entry: RootEntry) -> bytes:
    with iso_path.open('rb') as source:
        source.seek((ROM_LBA + entry.offset) * SECTOR_SIZE)
        data = source.read(entry.size)
    if len(data) != entry.size:
        raise ValueError(f'truncated {entry.name}: expected {entry.size}, got {len(data)}')
    return data

def parse_messages(snr_data: bytes) -> list[Message]:
    messages = []
    previous_id = 0
    for offset, value in enumerate(snr_data[:-8]):
        if value != 134 or offset + 8 > len(snr_data):
            continue
        record_id = struct.unpack_from('<H', snr_data, offset + 1)[0]
        flags = snr_data[offset + 3]
        record_type = snr_data[offset + 4]
        group_id = struct.unpack_from('<H', snr_data, offset + 5)[0]
        body_size = snr_data[offset + 7]
        body_start = offset + 8
        body_end = offset + 7 + body_size
        if flags != 0 or record_type != 1 or group_id not in ROM_GROUPS or (body_size < 2) or (body_end >= len(snr_data)) or (snr_data[body_end] != 0) or (record_id <= previous_id):
            continue
        body = snr_data[body_start:body_end]
        if len(body) + 1 != body_size:
            continue
        try:
            body.decode('cp932', 'strict')
        except UnicodeDecodeError:
            continue
        messages.append(Message(offset, record_id, group_id, body))
        previous_id = record_id
    if not messages:
        raise ValueError('no valid message records found in main.snr')
    return messages

def find_single_byte(raw: bytes, target: int, start: int=0) -> int:
    offset = start
    while offset < len(raw):
        value = raw[offset]
        if (129 <= value <= 159 or 224 <= value <= 252) and offset + 1 < len(raw):
            offset += 2
            continue
        if value == target:
            return offset
        offset += 1
    return -1

def find_voice_end(raw: bytes, start: int, prefix_length: int) -> int:
    match = VOICE_ID.match(raw, start + prefix_length)
    return match.end() if match else -1

def strip_name_and_voice(raw: bytes) -> bytes:
    if raw.startswith(b'['):
        name_end = find_single_byte(raw, ord(']'), 1)
        if name_end >= 0:
            raw = raw[name_end + 1:]
    if raw.startswith(b'rv'):
        voice_end = find_voice_end(raw, 0, 2)
        if voice_end >= 0:
            raw = raw[voice_end:]
    return raw

def decode_message(raw: bytes) -> tuple[str, Counter[str], set[str]]:
    raw = strip_name_and_voice(raw)
    output = []
    counts: Counter[str] = Counter()
    problems: set[str] = set()
    offset = 0
    while offset < len(raw):
        value = raw[offset]
        if value == ord('r'):
            if output:
                output.append('\n')
                counts['inline_r_breaks'] += 1
            else:
                counts['leading_r_markers'] += 1
            offset += 1
            continue
        if value == ord('v'):
            voice_end = find_voice_end(raw, offset, 1)
            if voice_end >= 0:
                counts['removed_inline_voice_ids'] += 1
                offset = voice_end
                continue
        if (129 <= value <= 159 or 224 <= value <= 252) and offset + 1 < len(raw):
            chunk = raw[offset:offset + 2]
            offset += 2
        else:
            chunk = raw[offset:offset + 1]
            offset += 1
        if len(chunk) == 1 and chunk[0] == 160:
            output.append('\n')
            counts['line_break_markers'] += 1
            continue
        if len(chunk) == 1 and chunk[0] in HALFWIDTH_MAP:
            character = HALFWIDTH_MAP[chunk[0]]
            counts['mapped_halfwidth'] += 1
        elif len(chunk) == 1 and chunk[0] in (253, 254, 255):
            character = f'〔外字:{chunk[0]:02X}〕'
            problems.add('unmapped_single_byte_glyph')
        else:
            character = chunk.decode('cp932', 'replace')
        if not character:
            continue
        if any((ord(char) < 32 or ord(char) == 127 for char in character)):
            problems.add('embedded_control_byte')
            output.append(f'〔控制码:{chunk[0]:02X}〕')
            continue
        if '�' in character:
            problems.add('invalid_cp932_sequence')
        if any((57344 <= ord(char) <= 63743 for char in character)):
            problems.add('double_byte_private_use_glyph')
            character = '〔外字〕'
        output.append(character)
    text = ''.join(output).strip()
    text = text.replace('$1.', '$1')
    return (text, counts, problems)

def opaque_reasons(text: str, problems: set[str]) -> list[str]:
    reasons = sorted(problems)
    markers = sorted(set(text) & OPAQUE_MARKERS)
    if markers and (not SYMBOL_ONLY_TEXT.fullmatch(text.replace('\n', '').strip())):
        reasons.append('suspicious_inline_markers:' + ''.join(markers))
    return reasons

def write_outputs(messages: list[Message], output_path: Path, offsets_path: Path | None, opaque_path: Path | None) -> tuple[int, int, Counter[str], int]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    offsets_file = None
    if offsets_path is not None:
        offsets_path.parent.mkdir(parents=True, exist_ok=True)
        offsets_file = offsets_path.open('w', encoding='utf-8', newline='\n')
    opaque_file = None
    if opaque_path is not None:
        opaque_path.parent.mkdir(parents=True, exist_ok=True)
        opaque_file = opaque_path.open('w', encoding='utf-8', newline='\n')
    lines = []
    counts: Counter[str] = Counter()
    opaque_records = 0
    try:
        for message in messages:
            text, message_counts, problems = decode_message(message.body)
            counts.update(message_counts)
            reasons = opaque_reasons(text, problems)
            if reasons:
                opaque_records += 1
                counts['opaque_records'] += 1
                if opaque_file is not None:
                    opaque_file.write(json.dumps({'record_id': message.record_id, 'group_id': message.group_id, 'snr_offset': message.offset, 'reasons': reasons, 'raw_hex': message.body.hex(' ')}, ensure_ascii=False) + '\n')
                text = '【未解析】'
            if not text:
                continue
            parts = [part.strip() for part in text.splitlines() if part.strip()]
            for part_index, part in enumerate(parts):
                lines.append(part)
                if offsets_file is not None:
                    offsets_file.write(json.dumps({'line': len(lines), 'record_id': message.record_id, 'group_id': message.group_id, 'snr_offset': message.offset, 'part_index': part_index, 'status': 'unparsed' if reasons else 'decoded'}, ensure_ascii=False) + '\n')
    finally:
        if offsets_file is not None:
            offsets_file.close()
        if opaque_file is not None:
            opaque_file.close()
    with output_path.open('w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(lines) + '\n')
    return (len(messages), len(lines), counts, opaque_records)

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iso', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--dump-main', type=Path)
    parser.add_argument('--offsets', type=Path)
    parser.add_argument('--opaque', type=Path)
    args = parser.parse_args()
    index, catalog_sectors = read_rom_catalog(args.iso)
    root = read_directory(index, 16)
    files, directories, table_count = walk_catalog(index)
    main_entry = find_main_snr(files)
    main_snr = extract_file(args.iso, main_entry)
    messages = parse_messages(main_snr)
    if args.dump_main is not None:
        args.dump_main.parent.mkdir(parents=True, exist_ok=True)
        args.dump_main.write_bytes(main_snr)
    record_count, line_count, counts, opaque_records = write_outputs(messages, args.output, args.offsets, args.opaque)
    print(f"catalog_sectors={catalog_sectors} root_entries={len(root)} root_directories={sum((entry.is_directory and entry.name not in ('.', '..') for entry in root))} root_files={sum((not entry.is_directory for entry in root))} directory_tables={table_count} directories={len(directories)} files={len(files)} main_snr_lba={ROM_LBA + main_entry.offset} main_snr_size={main_entry.size} records={record_count} lines={line_count} opaque_records={opaque_records} mapped_halfwidth={counts['mapped_halfwidth']} line_break_markers={counts['line_break_markers']} inline_r_breaks={counts['inline_r_breaks']} leading_r_markers={counts['leading_r_markers']} removed_inline_voice_ids={counts['removed_inline_voice_ids']}")
if __name__ == '__main__':
    main()
