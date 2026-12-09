"""Read-only check of the mirrored-ELF dump view used by a verified Vita3K loader.

Opt in only after tracing a loader that reads an ELF header/table at
SELF.header_length in addition to the embedded header and compressed segments.
Supports the same narrow clear/compressed C0 ELF32-ARM subset as read_vita_fself.
It does not repair, sign, run or establish bootability of any executable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

from read_vita_fself import decode_fself

MAX_INPUT = 512 * 1024 * 1024


def audit(data):
    def require(value, message):
        if not value:
            raise ValueError(message)

    require(128 <= len(data) <= MAX_INPUT, 'unsupported input size')
    elf, decoded = decode_fself(data)
    require(struct.unpack_from('<I', data, 4)[0] == 3, 'unsupported SELF version')
    require(struct.unpack_from('<H', data, 10)[0] == 1, 'unsupported SELF type')
    header_length, elf_size, self_size = struct.unpack_from('<3Q', data, 16)
    elf_at, ph_at = struct.unpack_from('<2Q', data, 64)
    count = struct.unpack_from('<H', data, elf_at + 44)[0]
    phoff = struct.unpack_from('<I', data, elf_at + 28)[0]
    prefix_size = phoff + count * 32
    require(128 <= header_length <= self_size <= len(data), 'invalid declared SELF extent')
    require(elf_size == len(elf), 'declared ELF size differs from decoded payload')
    require(header_length + prefix_size <= self_size, 'truncated mirrored ELF header/table')
    require(prefix_size <= elf_size, 'program table exceeds ELF size')

    # Do not allocate a buffer from untrusted mirrored offsets or copy lengths.
    # The actual loader may copy only PT_LOAD members; compare every header
    # first so unsupported table changes cannot silently pass bounds checks.
    mirrored = data[header_length:header_length + prefix_size]
    header_matches = mirrored[:52] == elf[:52]
    table_matches = mirrored[phoff:prefix_size] == elf[phoff:prefix_size]
    loaded = []
    first_payload = min(d['offset'] for d in decoded['segments'] if d['size'])
    require(prefix_size <= first_payload, 'ELF prefix overlaps a payload')
    packed_overlap = any(
        header_length < d['packed_offset'] + d['packed_size'] and
        d['packed_offset'] < header_length + prefix_size
        for d in decoded['segments']
    )
    for i in range(count):
        original = struct.unpack_from('<8I', data, ph_at + i * 32)
        if original[0] != 1:
            continue
        mirror = struct.unpack_from('<8I', mirrored, phoff + i * 32)
        loaded.append({
            'index': i, 'guest_address': hex(original[2]),
            'loaded_file_bytes': original[4], 'loaded_memory_bytes': original[5],
            'dump_copy_bytes': mirror[4], 'dump_destination_offset': mirror[1],
            'source_within_loaded_file': mirror[4] <= original[4],
            'destination_within_elf': mirror[1] <= elf_size and mirror[4] <= elf_size - mirror[1],
            'header_matches': mirror == original,
        })
    failures = []
    if not header_matches:
        failures.append('mirrored ELF header differs from embedded/decoded ELF')
    if not table_matches:
        failures.append('mirrored program table differs from embedded/decoded ELF')
    if packed_overlap:
        failures.append('mirrored header/table overlaps packed segment bytes')
    if not loaded:
        failures.append('no PT_LOAD segments')
    for row in loaded:
        if not row['source_within_loaded_file'] or not row['destination_within_elf']:
            failures.append(f"PT_LOAD {row['index']} dump copy exceeds verified source/destination")
    return {
        'status': 'PASS_STATIC_DUMP_VIEW' if not failures else 'FAIL_DUMP_VIEW',
        'failures': failures, 'self_sha256': hashlib.sha256(data).hexdigest(),
        'decoded_elf_sha256': decoded['elf_sha256'], 'header_length': header_length,
        'elf_size': elf_size, 'declared_self_size': self_size,
        'mirrored_header_matches': header_matches, 'mirrored_program_table_matches': table_matches,
        'mirrored_prefix_overlaps_packed_segments': packed_overlap, 'pt_load': loaded,
        'runtime_tested': False, 'bootability_verified': False,
        'scope': 'Conditional mirrored-header dump reader only; not every Vita SELF/loader uses this view.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, help='Optional new JSON file; refuses overwrite')
    args = parser.parse_args()
    if not 128 <= args.input.stat().st_size <= MAX_INPUT:
        parser.error('unsupported input size')
    result = audit(args.input.read_bytes())
    text = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as f:
            f.write(text)
    print(text, end='')
    return 0 if not result['failures'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
