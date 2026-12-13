"""Repair six packed backup-resource leaves without replacing startup code.

The candidate is private until native CPU and package readback checks pass.
"""
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
from zipfile import ZipFile
import pefile
from packed_stage_codec import decode, encode_with_tokens
WORK = Path(__file__).resolve().parent
STAGE = WORK / 'resource-backup-v6-candidate'
TRACE = WORK / 'cpu-backup-layers-v1' / 'backup-layers.json'
BASE = 17887252
BACKUP = 21321731
BACKUP_SIZE = 3040
WATCH_START, WATCH_END = (21321696, 21324804)
V5_RELEASE = Path(_ptp_config.value('input_00464a6297')) / '絶対迷宮グリム_DC_PC_简体中文直覆盖补丁_20261207_v5'
V5_ZIP = V5_RELEASE / 'GrimmDC_PC_简体中文直覆盖补丁_20261207_v5.zip'
V5_HASH = 'ed7040b187a79d38c74491ff2d6abae0affad99132861379d2577b74510224dc'
SCRIPT_HASH = '51d137a8e0929b6828abf05c757ba07f8ef85f577c0c30327d9213d3b5dbe356'
LEAVES = [('EXEC/EXEC/0', 1712, 22994944, 9694896), ('MENU/APP/1041', 1872, 32689840, 510), ('MENU/APP2/1041', 1888, 32690352, 102), ('MENU/APP3/1041', 1904, 32690456, 628), ('MENU/APP4/1041', 1920, 32691084, 474), ('MENU/APP_DEBUG/1041', 1936, 32691560, 624)]
MASK = 4294967295

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dword_transform(pc, value, inverse=False):
    """Exact operations from the recorded native read-to-store instruction paths."""
    operations = {21295229: [('sub', 301282399), ('add', 1212310231), ('add', 890497830)], 21303906: [('xor', 1155173994), ('sub', 1206226872), ('xor', 534828113)], 21304402: [('add', 1169943709), ('add', 405964482), ('xor', 1017473345)], 21305147: [('add', 172910198), ('add', 349029305), ('xor', 390807080)], 21320380: [('xor', 1327234018), ('xor', 1365079201), ('add', 104028348)], 21321122: [('xor', 964179137), ('sub', 668296214), ('xor', 1795725526)], 21321625: [('add', 659559759), ('sub', 613449529), ('sub', 163234128)]}[pc]
    for operation, constant in reversed(operations) if inverse else operations:
        if operation == 'xor':
            value ^= constant
        elif (operation == 'add') != inverse:
            value += constant
        else:
            value -= constant
        value &= MASK
    return value

def transform(row, data, inverse=False):
    value = int.from_bytes(data, 'little')
    if row['size'] == 4:
        value = dword_transform(row['pc'], value, inverse)
    else:
        assert row['size'] == 1
        opcode = bytes.fromhex(row['code'])[0]
        eax = row['registers']['eax']
        if opcode == 48:
            value ^= eax & 255
        elif opcode == 0:
            key = eax >> 8 & 255
            value = (value - key if inverse else value + key) & 255
        else:
            raise ValueError((hex(row['pc']), row['code']))
    return value.to_bytes(row['size'], 'little')

def changed_spans(before, after, base=0):
    assert len(before) == len(after)
    spans = []
    for index, (left, right) in enumerate(zip(before, after)):
        if left == right:
            continue
        if spans and spans[-1][1] == base + index:
            spans[-1][1] += 1
        else:
            spans.append([base + index, base + index + 1])
    return spans

def prepare_stage():
    original = (WORK / 'unpacked-stage-two.bin').read_bytes()
    assert sha(original) == '989bd0eac95934cffce82e67d8b99be6b8670f2b9a97c3bcd96d22798f199173'
    trace = json.loads(TRACE.read_text(encoding='utf-8'))
    assert trace['last_pc'] == '0x1456e12'
    assert trace['stopping_conditions'] == [{'reached_original_directory_restore': '0x1456e12'}]
    rows = trace['resource_writes']
    current = bytearray(original)
    edge_repairs = []
    for index, row in enumerate(rows):
        offset = row['address'] - BASE
        size = row['size']
        before = bytes.fromhex(row['before'])
        after = row['value'].to_bytes(size, 'little')
        assert transform(row, before) == after, (index, hex(row['pc']))
        actual = bytes(current[offset:offset + size])
        if actual != before:
            differences = [row['address'] + i for i, (a, b) in enumerate(zip(actual, before)) if a != b]
            assert all((address < WATCH_START + 8 or address >= WATCH_END - 8 for address in differences)), (index, differences)
            edge_repairs.append(index)
            current[offset:offset + size] = before
        current[offset:offset + size] = after
    expected = bytes.fromhex(trace['backup_hex'])
    final_offset = BACKUP - BASE
    expected_core = expected[BACKUP - WATCH_START:BACKUP - WATCH_START + BACKUP_SIZE]
    assert current[final_offset:final_offset + BACKUP_SIZE] == expected_core
    desired = bytearray(current)
    leaf_report = []
    permitted = set()
    for name, relative, rva, size in LEAVES:
        offset = final_offset + relative
        old_rva, old_size, codepage, reserved = struct.unpack_from('<4I', current, offset)
        assert rva != old_rva
        if name.startswith('EXEC/'):
            assert (old_rva, old_size) == (3455968, 10082392)
        struct.pack_into('<II', desired, offset, rva, size)
        permitted.update(range(offset, offset + 8))
        leaf_report.append({'resource': name, 'backup_va': hex(BACKUP + relative), 'relative': hex(relative), 'old_rva': hex(old_rva), 'old_size': old_size, 'rva': rva, 'size': size, 'codepage': codepage, 'reserved': reserved})
    assert all((index in permitted for index, (a, b) in enumerate(zip(current, desired)) if a != b))
    desired_final = bytes(desired)
    for row in reversed(rows):
        offset, size = (row['address'] - BASE, row['size'])
        after = bytes(desired[offset:offset + size])
        restored = transform(row, after, inverse=True)
        assert transform(row, restored) == after
        desired[offset:offset + size] = restored
    for lower, upper in ((WATCH_START - BASE, WATCH_START - BASE + 8), (WATCH_END - BASE - 8, WATCH_END - BASE + 4)):
        desired[lower:upper] = original[lower:upper]
    differences = changed_spans(original, desired, BASE)
    assert differences and all((21323392 <= start < end <= 21323776 for start, end in differences))
    check = bytearray(desired)
    for index, row in enumerate(rows):
        offset, size = (row['address'] - BASE, row['size'])
        if index in edge_repairs:
            check[offset:offset + size] = bytes.fromhex(row['before'])
        check[offset:offset + size] = transform(row, bytes(check[offset:offset + size]))
    assert check == desired_final
    return (bytes(desired), {'recorded_writes': len(rows), 'dword_instruction_paths': len(trace['instruction_samples']), 'trace_sha256': sha(TRACE.read_bytes()), 'original_stage_sha256': sha(original), 'desired_stage_sha256': sha(desired), 'initial_stage_changes': differences, 'initial_changed_bytes': sum((end - start for start, end in differences)), 'final_plaintext_changes': changed_spans(current, desired_final, BASE), 'leaves': leaf_report, 'edge_traffic_outside_backup': len(edge_repairs), 'all_native_transform_values_verified': True, 'modified_forward_replay_exact': True, 'unrelated_backup_bytes_preserved': True})

def main():
    STAGE.mkdir(exist_ok=True)
    desired, report = prepare_stage()
    with ZipFile(V5_ZIP) as archive:
        assert archive.testzip() is None
        source = archive.read('grimmDC.exe')
    assert sha(source) == V5_HASH
    prefix = (WORK / 'decrypted-first-stage.bin').read_bytes()[504:]
    assert len(prefix) == 3592
    packed = prefix + source[2662400:6328320]
    original, tokens, consumed = decode(packed)
    assert original == (WORK / 'unpacked-stage-two.bin').read_bytes()
    rebuilt, expanded = encode_with_tokens(desired, tokens)
    del tokens
    decoded, tokens, consumed_again = decode(rebuilt)
    assert decoded == desired and consumed_again == len(rebuilt)
    del tokens
    assert len(rebuilt) <= len(packed)
    assert rebuilt[:len(prefix)] == prefix, 'Encrypted first-page prefix changed'
    candidate = bytearray(source)
    end = 2662400 + len(rebuilt) - len(prefix)
    candidate[2662400:end] = rebuilt[len(prefix):]
    pe = pefile.PE(data=bytes(candidate), fast_load=True)
    checksum_offset = pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    struct.pack_into('<I', candidate, checksum_offset, pe.generate_checksum())
    assert pefile.PE(data=bytes(candidate), fast_load=True).verify_checksum()
    changes = changed_spans(source, candidate)
    assert all((checksum_offset <= lower < upper <= checksum_offset + 4 or 2662400 <= lower < upper <= 6328320 for lower, upper in changes))
    for name, data in (('grimmDC.exe', bytes(candidate)), ('modified-stage.bin', desired), ('modified-packed.bin', rebuilt)):
        path = STAGE / name
        if path.exists():
            assert path.read_bytes() == data, ('Refusing to overwrite a different candidate', name)
        else:
            path.write_bytes(data)
    report.update({'candidate_sha256': sha(candidate), 'candidate_bytes': len(candidate), 'baseline_sha256': sha(source), 'compressed_bytes_original': consumed, 'compressed_bytes_modified': len(rebuilt), 'compressed_capacity': len(packed), 'encrypted_prefix_preserved': True, 'expanded_backreferences': len(expanded), 'native_depacker_verified': False, 'runtime_tested': False, 'game_files_modified': False, 'process_memory_modified': False})
    (STAGE / 'candidate-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
