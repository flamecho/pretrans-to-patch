"""Bounded CPU-only model of the installed Vita3K ELF dump reader.

This copies no game memory: loaded PT_LOAD payloads are supplied by the verified
ELF. Reject the old corrupt sizes before allocating/copying them.
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
sys.path.insert(0, r'INPUT_PATH')
from read_vita_fself import decode_fself
from verify_native import verify as verify_native


def model(raw):
    elf, _ = decode_fself(raw)
    header_len, elf_size, self_size = struct.unpack_from('<3Q', raw, 0x10)
    elf_at, ph_at = struct.unpack_from('<2Q', raw, 0x40)
    phoff = struct.unpack_from('<I', raw, elf_at + 28)[0]
    count = struct.unpack_from('<H', raw, elf_at + 44)[0]
    assert self_size <= len(raw) and elf_size == len(elf)
    # Mirrors load_self.cpp: create vector [header_length,self_filesize), then
    # resize to elf_filesize, and use embedded ELF's e_phoff in that vector.
    exported = bytearray(raw[header_len:self_size])
    exported = exported[:elf_size] + bytearray(max(0, elf_size - len(exported)))
    rows = []
    valid = True
    for i in range(count):
        p = struct.unpack_from('<8I', raw, ph_at + i * 32)
        if p[0] != 1:
            continue
        d = struct.unpack_from('<8I', exported, phoff + i * 32)
        safe_source = d[4] <= p[4]
        safe_destination = d[1] + d[4] <= len(exported)
        row = {'index': i, 'loaded_guest_address': hex(p[2]),
               'actual_loaded_bytes': p[4], 'dump_reader_copy_bytes': d[4],
               'dump_reader_destination_offset': d[1],
               'source_copy_in_bounds': safe_source,
               'destination_copy_in_bounds': safe_destination}
        rows.append(row)
        if not safe_source or not safe_destination:
            valid = False
            continue
        payload = elf[p[1]:p[1] + d[4]]
        exported[d[1]:d[1] + d[4]] = payload
        struct.pack_into('<I', exported, phoff + i * 32 + 8, p[2])
    return {'dump_header_is_elf': exported[:4] == b'\x7fELF',
            'dump_program_headers_match_embedded_elf': raw[header_len:header_len + 212] == elf[:212],
            'pt_load_copies_in_bounds': valid, 'segments': rows}


def verify(path, record_path=None):
    old = (WORK / 'native/eboot.bin').read_bytes()
    new = Path(path).read_bytes()
    old_result = model(old)
    new_result = model(new)
    assert not old_result['dump_header_is_elf']
    assert not old_result['pt_load_copies_in_bounds']
    assert all(new_result[k] for k in ['dump_header_is_elf', 'dump_program_headers_match_embedded_elf', 'pt_load_copies_in_bounds'])
    expected_bad_length = 0x9047CFD7
    assert old_result['segments'][0]['dump_reader_copy_bytes'] == expected_bad_length
    # Faulting AVX memory-copy instruction reads its last 32-byte block at
    # source+count-32. A 0x400000000 host mapping plus guest 0x81000000 gives
    # precisely the twice-observed 0x51147CFB7 address. This mapping is inferred
    # from the log, not claimed to have been sampled from a live process.
    guest = int(old_result['segments'][0]['loaded_guest_address'], 16)
    observed_address = 0x51147CFB7
    inferred_mapping_base = observed_address - expected_bad_length + 32 - guest
    assert inferred_mapping_base == 0x400000000
    native = verify_native(path)
    old_elf, _ = decode_fself(old)
    new_elf, _ = decode_fself(new)
    assert old_elf == new_elf
    changes = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]
    assert len(old) == len(new) and changes and all(0x1000 <= i < 0x10E0 for i in changes)
    result = {
        'version': '0.1.2', 'status': 'PASS_STATIC_TARGETED_CRASH_PATH',
        'input_path': str(path), 'eboot_sha256': hashlib.sha256(new).hexdigest(),
        'old_v011_reproduces_invalid_copy': old_result,
        'new_v012_dump_reader': new_result,
        'observed_crash_host_address': hex(observed_address),
        'inferred_host_mapping_base': hex(inferred_mapping_base),
        'predicted_last_avx_read': hex(inferred_mapping_base + guest + expected_bad_length - 32),
        'predicted_address_matches_log': True,
        'faulting_runtime_instruction': 'VCRUNTIME140.dll RVA 0x12251: vmovdqu ymm5,[rdx+r8-0x20]',
        'changed_container_byte_count': len(changes),
        'container_changes_confined_to': ['0x1000', '0x10e0'],
        'decoded_elf_unchanged': True,
        'packed_segment_bytes_unchanged': True,
        'native_imports_and_code': native,
        'runtime_tested': False, 'bootability_verified': False,
        'limitation': 'CPU-only reproduction of known dump reader failure; does not validate later native font/game behavior.',
    }
    if record_path:
        Path(record_path).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    return result


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else WORK / 'native_v0_1_2/eboot.bin'
    result = verify(path, path.parent / 'dump_reader_verification.json')
    print(json.dumps({k: result[k] for k in ['status', 'eboot_sha256', 'changed_container_byte_count',
                                            'predicted_address_matches_log', 'decoded_elf_unchanged', 'runtime_tested']}, indent=2))
