"""Read the verified C0, clear/compressed, ELF32-ARM FSELF subset.

No encryption, signing, loader, game launch or in-place modification. This is
deliberately narrower than a general SELF tool. Unsupported layouts fail.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib


def decode_fself(data):
    def require(condition, message):
        if not condition:
            raise ValueError(message)

    def read(fmt, offset):
        require(0 <= offset <= len(data) - struct.calcsize(fmt), 'header extent outside input')
        return struct.unpack_from(fmt, data, offset)

    require(len(data) >= 128 and data[:4] == b'SCE\0', 'not a supported SCE container')
    require(read('<H', 8)[0] == 0xc0, 'only explicitly marked C0 FSELF is supported')
    elf_at, phdr_at = read('<QQ', 64)
    segment_at, = read('<Q', 88)
    require(elf_at + 52 <= len(data), 'missing ELF header')
    eh = data[elf_at:elf_at + 52]
    require(eh[:7] == b'\x7fELF\x01\x01\x01', 'only little-endian ELF32 is supported')
    require(struct.unpack_from('<H', eh, 18)[0] == 40, 'not ARM ELF')
    phoff, shoff = struct.unpack_from('<II', eh, 28)
    ehsize, phsize, phnum, shsize, shnum, shstr = struct.unpack_from('<6H', eh, 40)
    require(ehsize == 52 and phsize == 32 and 0 < phnum < 4096, 'unsupported ELF header sizes')
    require(shoff == 0 and shnum == 0, 'section-header-bearing ELF is outside this reader contract')
    require(phoff == 52 and phdr_at + phnum * 32 <= len(data), 'unsupported program-header extent')
    require(segment_at + phnum * 32 <= len(data), 'missing SELF segment descriptors')
    descriptors = []
    compressed_extents = []
    for index in range(phnum):
        ph = data[phdr_at + index * 32:phdr_at + (index + 1) * 32]
        ptype, offset, va, pa, size, memsize, flags, align = struct.unpack('<8I', ph)
        position, packed, compression, reserved, encryption, reserved2 = read('<QQIIII', segment_at + index * 32)
        require(compression == encryption == 2, 'only clear, zlib-compressed segments are supported')
        require(reserved == reserved2 == 0, 'unsupported segment flags')
        require(0 < packed and position + packed <= len(data), 'segment data outside input')
        require(size <= 512 * 1024 * 1024 and offset + size <= 512 * 1024 * 1024, 'oversized ELF extent')
        inflater = zlib.decompressobj()
        decoded = inflater.decompress(data[position:position + packed], size + 1)
        require(inflater.eof and len(decoded) == size and not inflater.unconsumed_tail,
                'incomplete, oversized or incorrectly sized compressed segment')
        require(not any(inflater.unused_data), 'nonzero trailing bytes after zlib stream')
        descriptors.append(dict(index=index, type=ptype, offset=offset, size=size, ph=ph,
                                payload=decoded, packed_offset=position, packed_size=packed))
        compressed_extents.append((position, position + packed))
    for a, b in zip(sorted(compressed_extents), sorted(compressed_extents)[1:]):
        require(a[1] <= b[0], 'overlapping SELF segment slots')
    total = max([phoff + phnum * 32] + [d['offset'] + d['size'] for d in descriptors])
    output = bytearray(total)
    output[:52] = eh
    for d in descriptors:
        output[phoff + d['index'] * 32:phoff + (d['index'] + 1) * 32] = d['ph']
    end = phoff + phnum * 32
    # Preserve descriptor order in the header, but reconstruct payloads by their
    # actual file offsets. PT_LOOS entries need not occur in ascending order.
    for d in sorted(descriptors, key=lambda item: item['offset']):
        if not d['size']:
            continue
        require(d['offset'] >= end, 'overlapping ELF payload/header extents')
        output[d['offset']:d['offset'] + d['size']] = d['payload']
        end = d['offset'] + d['size']
    elf = bytes(output)
    info = dict(format='C0 clear/compressed FSELF', elf_size=len(elf),
                elf_sha256=hashlib.sha256(elf).hexdigest(),
                self_sha256=hashlib.sha256(data).hexdigest(),
                segments=[{k: v for k, v in d.items() if k not in ('ph', 'payload')} for d in descriptors],
                runtime_tested=False, bootability_verified=False,
                limitation='Decoding proves payload structure, not signature, authorization or bootability.')
    return elf, info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, help='Optional new analysis ELF; never overwrites an existing path')
    args = parser.parse_args()
    elf, info = decode_fself(args.input.read_bytes())
    if args.output:
        with args.output.open('xb') as f:
            f.write(elf)
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
