"""Read SHS6/SHS7 HXP archives and extract their validated members.

The LZ token grammar follows the local himpac.py material derived from
CoffeeFlux/Fushigi-Tools, with strict span, output-length and input-consumption
validation. SHS6/SHS7 are detected from bytes; the .HXP extension alone is not
enough to select this reader. This is not a writer or a general Himauri reader.
"""

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import struct


def unpack_lz(encoded, decoded_length):
    output = bytearray()
    position = 0

    def take(count=1):
        nonlocal position
        end = position + count
        if end > len(encoded):
            raise ValueError(f'incomplete LZ token at {position:#x}')
        chunk = encoded[position:end]
        position = end
        return chunk

    def number(count=1):
        return int.from_bytes(take(count), 'big')

    while position < len(encoded):
        control = number()
        if control < 0x20:
            if control < 0x1D:
                count = control + 1
            elif control == 0x1D:
                count = number() + 0x1E
            elif control == 0x1E:
                count = number(2) + 0x11E
            else:
                count = number(4)
            if not 0 < count <= decoded_length - len(output):
                raise ValueError(f'invalid LZ literal count {count} at {position:#x}')
            output.extend(take(count))
            continue

        if control >= 0x80:
            distance = ((control & 0x1F) << 8) | number()
            count = (control >> 5) & 3
        elif control < 0x40:
            distance = (control >> 2) & 7
            count = control & 3
        elif control < 0x60:
            distance = number()
            count = (control & 0x1F) + 4
        else:
            distance = ((control & 0x1F) << 8) | number()
            count = number()
            if count == 0xFE:
                count = number(2) + 0x102
            elif count == 0xFF:
                count = number(4)
            else:
                count += 4

        distance += 1
        count += 3
        if distance > len(output) or count > decoded_length - len(output):
            raise ValueError(f'invalid LZ copy {count=} {distance=} at {position:#x}')
        for _ in range(count):
            output.append(output[-distance])

    if len(output) != decoded_length:
        raise ValueError(f'wrong LZ output length {len(output)} != {decoded_length}')
    return bytes(output)


@dataclass(frozen=True)
class Member:
    name: str
    table_position: int
    offset: int
    stored_size: int
    decoded_size: int
    compressed: bool


class Archive:
    def __init__(self, data):
        self.data = data
        if len(data) < 8 or data[:4] not in (b'SHS6', b'SHS7'):
            raise ValueError('SHS6 or SHS7 signature required')
        self.format = data[:4].decode('ascii')
        count = struct.unpack_from('<I', data, 4)[0]
        table_end = 8 + count * (4 if self.format == 'SHS6' else 8)
        if table_end > len(data):
            raise ValueError('SHS index exceeds file length')

        entries = []
        if self.format == 'SHS6':
            for index in range(count):
                position = 8 + 4 * index
                offset = struct.unpack_from('<I', data, position)[0]
                entries.append((f'{index:03d}', position, offset))
        else:
            directory_end = table_end
            for index in range(count):
                length, start = struct.unpack_from('<II', data, 8 + 8 * index)
                end = start + length
                if start != directory_end or end > len(data):
                    raise ValueError(f'invalid SHS7 bucket {index} span')
                directory_end = end
                if not length:
                    continue
                position = start
                while position < end - 1:
                    width = data[position]
                    if width < 7 or position + width >= end:
                        raise ValueError(f'invalid SHS7 entry width at {position:#x}')
                    name = data[position + 5:position + width - 1].decode('cp932')
                    if not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]*', name):
                        raise ValueError(f'unsupported SHS7 member name {name!r}')
                    if data[position + width - 1] != 0:
                        raise ValueError(f'missing SHS7 name terminator at {position:#x}')
                    offset = int.from_bytes(data[position + 1:position + 5], 'big')
                    entries.append((name, position, offset))
                    position += width
                if position != end - 1 or data[position] != 0:
                    raise ValueError(f'missing SHS7 bucket {index} terminator')
            table_end = directory_end

        names = set()
        self.members = []
        next_offset = table_end
        for name, position, offset in sorted(entries, key=lambda entry: entry[2]):
            if name.casefold() in names:
                raise ValueError(f'duplicate SHS member {name!r}')
            names.add(name.casefold())
            if not self.members and self.format == 'SHS7' and data[next_offset:offset] == bytes(5):
                next_offset = offset
            if offset != next_offset or offset + 8 > len(data):
                raise ValueError(f'invalid SHS member {name!r} span at {offset:#x}, expected {next_offset:#x}')
            stored, decoded = struct.unpack_from('<II', data, offset)
            actual_size = stored or decoded
            self.members.append(Member(name, position, offset, actual_size, decoded, stored != 0))
            next_offset = offset + 8 + actual_size
        if next_offset + 4 != len(data) or struct.unpack_from('<I', data, next_offset)[0] != len(data):
            raise ValueError(f'bad SHS file size trailer at {next_offset:#x}')

    def read(self, member):
        start = member.offset + 8
        stored = self.data[start:start + member.stored_size]
        if member.compressed:
            try:
                return unpack_lz(stored, member.decoded_size)
            except ValueError as exc:
                raise ValueError(f'{member.name} at archive offset {member.offset:#x}: {exc}') from exc
        return stored


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new output directory; parent must exist')
    parser.add_argument('archives', nargs='+', type=Path, help='SHS6/SHS7 archive files')
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error('output directory must not already exist')
    source_names = [source.stem.casefold() for source in args.archives]
    if len(source_names) != len(set(source_names)):
        parser.error('archive names must be distinct')
    if any(not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]*', source.stem)
           for source in args.archives):
        parser.error('archive basenames must be simple ASCII names')
    if not args.output.parent.is_dir():
        parser.error('output parent directory must already exist')

    # Parse and decode every source before creating output, so malformed later
    # inputs cannot leave an apparently complete first-archive result.
    prepared = []
    for source in args.archives:
        data = source.read_bytes()
        archive = Archive(data)
        rows = []
        for member in archive.members:
            decoded = archive.read(member)
            if decoded.startswith(b'SHSysSC\0') and int.from_bytes(decoded[8:11], 'big') != len(decoded):
                raise ValueError(f'{member.name}: SHSysSC declared length disagrees')
            rows.append((member, decoded))
        prepared.append((source, data, archive, rows))

    args.output.mkdir()
    inventory = []
    for source, data, archive, prepared_rows in prepared:
        destination = args.output / source.stem
        destination.mkdir()
        rows = []
        for member, decoded in prepared_rows:
            output = destination / (member.name + '.bin')
            with output.open('xb') as stream:
                stream.write(decoded)
            rows.append({**vars(member), 'sha256': sha256(decoded).hexdigest(),
                         'prefix': decoded[:16].hex(), 'output': output.relative_to(args.output).as_posix()})
        inventory.append({'archive_name': source.name, 'bytes': len(data), 'format': archive.format,
                          'sha256': sha256(data).hexdigest(), 'members': rows})
        print(f'{source.name}: {len(rows)} decoded members, {sum(row["decoded_size"] for row in rows)} bytes')
    with (args.output / 'hxp_manifest.json').open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(inventory, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
