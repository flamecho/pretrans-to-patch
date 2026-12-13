"""Extract Under the Moon ~Crescent~ PS2 message records from its ROM image."""
from __future__ import annotations
import argparse
import json
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
SECTOR_SIZE = 2048
ROM_LBA = 280000
ROM_MAGIC = b'ROM '
LCG_MULTIPLIER = 214013
LCG_INCREMENT = 2531011
RECORD_MAGIC = 134

@dataclass(frozen=True)
class RootEntry:
    name: str
    flags: int
    offset: int
    size: int

@dataclass(frozen=True)
class Message:
    offset: int
    record_id: int
    group_id: int
    body: bytes

def read_rom_index(iso_path: Path) -> tuple[bytes, int]:
    with iso_path.open('rb') as source:
        source.seek(ROM_LBA * SECTOR_SIZE)
        header = source.read(16)
        if len(header) != 16 or header[:4] != ROM_MAGIC:
            raise ValueError('ROM catalog header not found at LBA 280000')
        sectors = struct.unpack_from('<I', header, 8)[0]
        checksum = struct.unpack_from('<I', header, 12)[0]
        if sectors < 1:
            raise ValueError(f'invalid ROM catalog sector count: {sectors}')
        encrypted = source.read(sectors * SECTOR_SIZE - len(header))
    if len(encrypted) != sectors * SECTOR_SIZE - len(header):
        raise ValueError('truncated ROM catalog')
    state = checksum
    decoded = bytearray(len(encrypted))
    for index, value in enumerate(encrypted):
        state = state * LCG_MULTIPLIER + LCG_INCREMENT & 4294967295
        decoded[index] = value ^ (state ^ state >> 16) & 255
    if zlib.crc32(decoded) & 4294967295 != checksum:
        raise ValueError('ROM catalog CRC mismatch after LCG decode')
    return (header + decoded, sectors)

def read_root_entries(index: bytes) -> list[RootEntry]:
    table_offset = 16
    if len(index) < table_offset + 4:
        raise ValueError('truncated root directory table')
    count = struct.unpack_from('<I', index, table_offset)[0]
    table_end = table_offset + 4 + count * 12
    if table_end > len(index):
        raise ValueError(f'root directory table exceeds catalog: {count} entries')
    entries = []
    for item_index in range(count):
        record_offset = table_offset + 4 + item_index * 12
        name_ref, offset, size = struct.unpack_from('<III', index, record_offset)
        name_offset = table_offset + (name_ref & 16777215)
        name_end = index.find(b'\x00', name_offset)
        if name_offset < table_offset or name_end < 0:
            raise ValueError(f'invalid root name reference at {record_offset:#x}')
        name = index[name_offset:name_end].decode('ascii', 'strict')
        if name in ('.', '..') or name_ref & 2147483648:
            continue
        entries.append(RootEntry(name, name_ref, offset, size))
    return entries

def find_main_snr(entries: list[RootEntry]) -> RootEntry:
    matches = [entry for entry in entries if entry.name.lower() == 'main.snr']
    if len(matches) != 1:
        raise ValueError(f'expected one root main.snr entry, found {len(matches)}')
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
    for offset, value in enumerate(snr_data[:-9]):
        if value != RECORD_MAGIC:
            continue
        record_id = struct.unpack_from('<H', snr_data, offset + 1)[0]
        flags = snr_data[offset + 3]
        record_type = snr_data[offset + 4]
        group_id = struct.unpack_from('<H', snr_data, offset + 5)[0]
        body_size = struct.unpack_from('<H', snr_data, offset + 7)[0]
        body_start = offset + 9
        body_end = body_start + body_size
        if flags != 0 or record_type != 1 or body_size < 2 or (body_end > len(snr_data)):
            continue
        body = snr_data[body_start:body_end]
        if body[-1] != 0 or b'\x00' in body[:-1] or record_id <= previous_id:
            continue
        try:
            body[:-1].decode('cp932', 'strict')
        except UnicodeDecodeError:
            continue
        messages.append(Message(offset, record_id, group_id, body[:-1]))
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

def strip_name_and_voice(raw: bytes) -> bytes:
    if raw.startswith(b'['):
        name_end = find_single_byte(raw, ord(']'), 1)
        if name_end >= 0:
            raw = raw[name_end + 1:]
    if raw.startswith(b'rv'):
        voice_end = raw.find(b'.', 2)
        if voice_end >= 0:
            raw = raw[voice_end + 1:]
    return raw

def decode_message(raw: bytes) -> tuple[str, int]:
    raw = strip_name_and_voice(raw)
    output = []
    pua_count = 0
    offset = 0
    while offset < len(raw):
        value = raw[offset]
        if value == ord('r'):
            offset += 1
            continue
        if value == ord('v'):
            voice_end = raw.find(b'.', offset + 1)
            if 0 <= voice_end - offset <= 128:
                offset = voice_end + 1
                continue
        if (129 <= value <= 159 or 224 <= value <= 252) and offset + 1 < len(raw):
            chunk = raw[offset:offset + 2]
            offset += 2
        else:
            chunk = raw[offset:offset + 1]
            offset += 1
        character = chunk.decode('cp932', 'replace')
        if not character:
            continue
        codepoint = ord(character[0])
        if 57344 <= codepoint <= 63743:
            pua_count += 1
            continue
        if codepoint < 32 or codepoint == 127:
            continue
        output.append(character)
    return (''.join(output).strip(), pua_count)

def write_outputs(messages: list[Message], output_path: Path, offsets_path: Path | None) -> tuple[int, int]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    offsets_file = None
    if offsets_path is not None:
        offsets_path.parent.mkdir(parents=True, exist_ok=True)
        offsets_file = offsets_path.open('w', encoding='utf-8', newline='\n')
    lines = []
    removed_pua = 0
    try:
        for message in messages:
            text, pua_count = decode_message(message.body)
            removed_pua += pua_count
            if not text:
                continue
            lines.append(text)
            if offsets_file is not None:
                offsets_file.write(json.dumps({'line': len(lines), 'record_id': message.record_id, 'group_id': message.group_id, 'snr_offset': message.offset}, ensure_ascii=False) + '\n')
    finally:
        if offsets_file is not None:
            offsets_file.close()
    with output_path.open('w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(lines) + '\n')
    return (len(lines), removed_pua)

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iso', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--dump-main', type=Path)
    parser.add_argument('--offsets', type=Path)
    args = parser.parse_args()
    index, sectors = read_rom_index(args.iso)
    entries = read_root_entries(index)
    main_entry = find_main_snr(entries)
    main_snr = extract_file(args.iso, main_entry)
    messages = parse_messages(main_snr)
    if args.dump_main is not None:
        args.dump_main.parent.mkdir(parents=True, exist_ok=True)
        args.dump_main.write_bytes(main_snr)
    line_count, pua_count = write_outputs(messages, args.output, args.offsets)
    print(f'catalog_sectors={sectors} root_files={len(entries)} main_snr_lba={ROM_LBA + main_entry.offset} main_snr_size={main_entry.size} records={len(messages)} lines={line_count} removed_pua={pua_count}')
if __name__ == '__main__':
    main()
