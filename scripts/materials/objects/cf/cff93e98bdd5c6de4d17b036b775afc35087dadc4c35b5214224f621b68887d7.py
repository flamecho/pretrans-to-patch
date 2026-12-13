import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import defaultdict, deque
import glob
import os
import struct

def decompress_lzs(data):
    if len(data) < 5:
        raise ValueError('truncated LZS stream')
    output_size = struct.unpack_from('<I', data, 0)[0]
    compressed = data[4:]
    window = bytearray(4096)
    write_pos = 4078
    output = bytearray()
    position = 0
    while len(output) < output_size:
        if position >= len(compressed):
            raise ValueError('LZS input ended before declared output size')
        flags = compressed[position]
        position += 1
        for bit in range(8):
            if len(output) >= output_size:
                break
            if flags & 1 << bit:
                if position >= len(compressed):
                    raise ValueError('truncated LZS literal')
                value = compressed[position]
                position += 1
                output.append(value)
                window[write_pos] = value
                write_pos = write_pos + 1 & 4095
            else:
                if position + 2 > len(compressed):
                    raise ValueError('truncated LZS match')
                low, high = compressed[position:position + 2]
                position += 2
                read_pos = low | (high & 240) << 4
                count = (high & 15) + 3
                for _ in range(count):
                    value = window[read_pos]
                    read_pos = read_pos + 1 & 4095
                    output.append(value)
                    window[write_pos] = value
                    write_pos = write_pos + 1 & 4095
                    if len(output) >= output_size:
                        break
    if position != len(compressed):
        raise ValueError(f'unconsumed LZS bytes: {len(compressed) - position}')
    return bytes(output)

def compress_lzs_literals(data):
    output = bytearray(struct.pack('<I', len(data)))
    for offset in range(0, len(data), 8):
        chunk = data[offset:offset + 8]
        output.append((1 << len(chunk)) - 1)
        output.extend(chunk)
    return bytes(output)

def compress_lzs(data):
    output = bytearray(struct.pack('<I', len(data)))
    candidates = defaultdict(deque)
    position = 0
    while position < len(data):
        flag_position = len(output)
        output.append(0)
        flags = 0
        for bit in range(8):
            if position >= len(data):
                break
            best_length = 0
            best_distance = 0
            if position + 3 <= len(data):
                key = data[position:position + 3]
                positions = candidates[key]
                while positions and position - positions[0] > 4096:
                    positions.popleft()
                for candidate in reversed(positions):
                    distance = position - candidate
                    length = 3
                    while length < 18 and position + length < len(data) and (data[position + length] == data[position + length - distance]):
                        length += 1
                    if length > best_length:
                        best_length = length
                        best_distance = distance
                        if length == 18:
                            break
            if best_length >= 3:
                read_pos = 4078 + position - best_distance & 4095
                output.append(read_pos & 255)
                output.append(read_pos >> 4 & 240 | best_length - 3)
                end = position + best_length
                for cursor in range(position, min(end, len(data) - 2)):
                    candidates[data[cursor:cursor + 3]].append(cursor)
                position = end
            else:
                flags |= 1 << bit
                output.append(data[position])
                if position + 3 <= len(data):
                    candidates[data[position:position + 3]].append(position)
                position += 1
        output[flag_position] = flags
    return bytes(output)

def parse_container(data):
    if len(data) < 16:
        raise ValueError('truncated SCD container')
    count, bytecode_offset, bytecode_size, _padding = struct.unpack_from('<4I', data, 0)
    entry_count = count - 1
    table_end = 16 + entry_count * 64
    if count > 65536 or table_end > len(data):
        raise ValueError('invalid SCD entry table')
    if bytecode_offset < table_end or bytecode_offset + bytecode_size > len(data):
        raise ValueError('invalid SCD bytecode bounds')
    return (count, bytecode_offset, bytecode_size)

def parse_entries(data):
    count, bytecode_offset, bytecode_size = parse_container(data)
    entries = []
    for index in range(count - 1):
        position = 16 + index * 64
        name = data[position:position + 48].split(b'\x00', 1)[0]
        value, offset, size, entry_index = struct.unpack_from('<4I', data, position + 48)
        entries.append((position, name, value, offset, size, entry_index))
    return (bytecode_offset, bytecode_size, entries)

def iter_commands(bytecode):
    offset = 0
    while offset + 4 <= len(bytecode):
        opcode, length = struct.unpack_from('<HH', bytecode, offset)
        if length < 4 or offset + length > len(bytecode):
            raise ValueError(f'invalid command length at {offset:#x}')
        yield (offset, offset + length, opcode, bytecode[offset + 4:offset + length])
        offset += length
    if offset != len(bytecode):
        raise ValueError('trailing bytes after SCD command stream')

def parse_message(payload):
    if len(payload) < 12:
        raise ValueError('truncated SCD message')
    speaker = struct.unpack_from('<H', payload, 6)[0]
    label_length = struct.unpack_from('<H', payload, 10)[0]
    position = 12 + label_length
    if position + 2 > len(payload):
        raise ValueError('truncated SCD message label')
    name_length_position = position
    name_length = struct.unpack_from('<H', payload, position)[0]
    position += 2
    name_start = position
    if position + name_length + 2 > len(payload):
        raise ValueError('truncated SCD speaker name')
    name_end = position + name_length
    text_length_position = name_end
    text_length = struct.unpack_from('<H', payload, text_length_position)[0]
    text_start = text_length_position + 2
    text_end = text_start + text_length
    if text_end > len(payload):
        raise ValueError('truncated SCD message text')
    return {'speaker': speaker, 'name_length_position': name_length_position, 'name_start': name_start, 'name_end': name_end, 'text_length_position': text_length_position, 'text_start': text_start, 'text_end': text_end, 'name': payload[name_start:name_end], 'text': payload[text_start:text_end], 'padding': payload[text_end:]}

def rebuild_scd(original, bytecode):
    bytecode_offset, bytecode_size, entries = parse_entries(original)
    old_end = bytecode_offset + bytecode_size
    tail_offsets = [entry[3] for entry in entries if entry[3] >= old_end]
    if tail_offsets and any((entry[3] < old_end for entry in entries)):
        raise ValueError('SCD entries straddle bytecode and tail regions')
    old_tail_start = min(tail_offsets) if tail_offsets else len(original)
    if old_tail_start < old_end or old_tail_start > len(original):
        raise ValueError('invalid SCD tail start')
    if any(original[old_end:old_tail_start]):
        raise ValueError('nonzero bytes in SCD bytecode alignment gap')
    has_tail = bool(tail_offsets)
    new_end = bytecode_offset + len(bytecode)
    new_tail_start = new_end + 255 & ~255 if has_tail else new_end
    tail_delta = new_tail_start - old_tail_start
    prefix = bytearray(original[:bytecode_offset])
    struct.pack_into('<I', prefix, 8, len(bytecode))
    for entry_position, _name, _value, entry_offset, _size, _entry_index in entries:
        if entry_offset >= old_tail_start:
            struct.pack_into('<I', prefix, entry_position + 52, entry_offset + tail_delta)
    padding = bytes(new_tail_start - new_end)
    return bytes(prefix) + bytecode + padding + original[old_tail_start:]

def unpack_directory(romfs_dir, output_dir):
    source_dir = os.path.join(romfs_dir, 'Data', 'SCD')
    os.makedirs(output_dir, exist_ok=True)
    paths = sorted(glob.glob(os.path.join(source_dir, '*.lzs')))
    if not paths:
        raise FileNotFoundError(f'no SCD LZS files under {source_dir}')
    total_bytes = 0
    for source_path in paths:
        output = decompress_lzs(open(source_path, 'rb').read())
        parse_container(output)
        target_path = os.path.join(output_dir, os.path.basename(source_path)[:-4])
        with open(target_path, 'wb') as target:
            target.write(output)
        total_bytes += len(output)
    print(f'files={len(paths)} output_bytes={total_bytes}')

def unpack_file(source_path, output_path):
    output = decompress_lzs(open(source_path, 'rb').read())
    with open(output_path, 'wb') as target:
        target.write(output)
    print(f"output_bytes={len(output)} header={struct.unpack_from('<4I', output, 0)}")

def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='command', required=True)
    unpack = commands.add_parser('unpack-dir')
    unpack.add_argument('--romfs', default=os.path.join(_ptp_config.value('input_f277d0fb3f'), 'romfs'))
    unpack.add_argument('--out', default=os.path.join(_ptp_config.value('input_f277d0fb3f'), 'scd'))
    one_file = commands.add_parser('unpack-file')
    one_file.add_argument('source')
    one_file.add_argument('output')
    args = parser.parse_args()
    if args.command == 'unpack-dir':
        unpack_directory(args.romfs, args.out)
    elif args.command == 'unpack-file':
        unpack_file(args.source, args.output)
if __name__ == '__main__':
    main()
