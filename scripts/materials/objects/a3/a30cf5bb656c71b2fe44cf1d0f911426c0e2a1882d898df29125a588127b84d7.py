from __future__ import annotations
import _ptp_source_config_71baaf8fed as _ptp_config
import hashlib
import json
import os
import shutil
import struct
from pathlib import Path
from test_preserve_iso_record_lengths import BLOCK, Iso9660, sha256_file
ROOT = Path(_ptp_config.value('input_f296b0f529'))
MATRIX = ROOT / 'startup_matrix_20261202'
SOURCE = MATRIX / 'A_original_eboot_translated_resources.iso'
OUTPUT = MATRIX / 'G_only_restore_resource_record_lengths.iso'
REPORT = OUTPUT.with_suffix('.json')
TARGETS = {b'MES.DAT': {'iso_path': '/PSP_GAME/USRDIR/MES.DAT', 'record_length_in_a': 3277056, 'restore_length': 3598336}, b'RES.DAT': {'iso_path': '/PSP_GAME/USRDIR/RES.DAT', 'record_length_in_a': 2679486, 'restore_length': 2681796}}

def read_extent(iso: Iso9660, lba: int, length: int) -> bytes:
    iso.stream.seek(lba * BLOCK)
    data = iso.stream.read(length)
    if len(data) != length:
        raise ValueError('无法完整读取 USRDIR 目录区。')
    return data

def find_member_records(data: bytes) -> dict[bytes, int]:
    found: dict[bytes, int] = {}
    cursor = 0
    while cursor < len(data):
        record_length = data[cursor]
        if record_length == 0:
            cursor = (cursor // BLOCK + 1) * BLOCK
            continue
        if cursor + record_length > len(data):
            raise ValueError('USRDIR 目录记录越界。')
        record = data[cursor:cursor + record_length]
        if record_length < 34:
            raise ValueError(f'USRDIR 目录记录无效，偏移 0x{cursor:X}。')
        identifier_length = record[32]
        identifier_end = 33 + identifier_length
        if identifier_end > record_length:
            raise ValueError('USRDIR 目录文件名超出记录边界。')
        identifier = record[33:identifier_end]
        if identifier in TARGETS:
            if identifier in found:
                raise ValueError(f'USRDIR 内出现重复文件记录：{identifier!r}')
            found[identifier] = cursor
        cursor += record_length
    return found

def read_u32_both(record: bytes, offset: int) -> int:
    little = struct.unpack_from('<I', record, offset)[0]
    big = struct.unpack_from('>I', record, offset + 4)[0]
    if little != big:
        raise ValueError('ISO 文件长度双端序字段不一致。')
    return little

def main() -> None:
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    if OUTPUT.exists() or REPORT.exists():
        raise FileExistsError('G 对照 ISO 或报告已存在，拒绝覆盖。')
    iso = Iso9660(SOURCE)
    try:
        directory = iso.member_info('/PSP_GAME/USRDIR')
        if not directory['flags'] & 2:
            raise ValueError('USRDIR 路径不是目录。')
        directory_data = read_extent(iso, directory['lba'], directory['length'])
        offsets = find_member_records(directory_data)
        if offsets.keys() != TARGETS.keys():
            raise ValueError(f'未找到预期 ISO 文件记录：{offsets}')
        records = {}
        for identifier, target in TARGETS.items():
            record_offset = offsets[identifier]
            record_length = directory_data[record_offset]
            record = directory_data[record_offset:record_offset + record_length]
            current_length = read_u32_both(record, 10)
            if current_length != target['record_length_in_a']:
                raise ValueError(f"{identifier.decode()}: A 版长度预期 {target['record_length_in_a']}，实际 {current_length}")
            records[target['iso_path']] = {'identifier': identifier.decode('ascii'), 'lba': int.from_bytes(record[2:6], 'little'), 'record_length_in_a': current_length, 'restored_original_record_length': target['restore_length'], 'record_location_offset': directory['lba'] * BLOCK + record_offset, 'field_location_offsets': [directory['lba'] * BLOCK + record_offset + 10, directory['lba'] * BLOCK + record_offset + 14]}
    finally:
        iso.close()
    shutil.copyfile(SOURCE, OUTPUT)
    with OUTPUT.open('r+b') as output_stream:
        for target in records.values():
            field_offset = target['record_location_offset'] + 10
            size = target['restored_original_record_length']
            output_stream.seek(field_offset)
            output_stream.write(struct.pack('<I', size) + struct.pack('>I', size))
        output_stream.flush()
        os.fsync(output_stream.fileno())
    check = Iso9660(OUTPUT)
    try:
        for path, target in records.items():
            actual = check.member_info(path)
            if actual['length'] != target['restored_original_record_length']:
                raise AssertionError(f'文件长度恢复失败：{path} -> {actual}')
    finally:
        check.close()
    allowed = {offset + index for target in records.values() for offset in target['field_location_offsets'] for index in range(4)}
    changed = []
    position = 0
    chunk_size = 4 * 1024 * 1024
    with SOURCE.open('rb') as left, OUTPUT.open('rb') as right:
        while True:
            a, b = (left.read(chunk_size), right.read(chunk_size))
            if not a:
                break
            if a != b:
                for index, (x, y) in enumerate(zip(a, b)):
                    if x != y:
                        absolute = position + index
                        if absolute not in allowed:
                            raise AssertionError(f'G 与 A 除长度字段外还存在变化：0x{absolute:X}')
                        changed.append(absolute)
            position += len(a)
    if len(changed) > len(allowed) or not changed:
        raise AssertionError('G ISO 的目录记录差异校验失败。')
    report = {'purpose': '与 A 版作严格对照：只恢复 MES.DAT 和 RES.DAT 的 ISO 目录记录长度字段，其他 ISO 字节保持不变。', 'source_a_iso': str(SOURCE), 'source_a_iso_sha256': sha256_file(SOURCE), 'output_iso': str(OUTPUT), 'output_iso_size': OUTPUT.stat().st_size, 'output_iso_sha256': sha256_file(OUTPUT), 'changed_offsets': [f'0x{offset:X}' for offset in changed], 'only_changed_iso_byte_offsets_allowed': [f'0x{offset:X}' for offset in sorted(allowed)], 'patch_files': records, 'outside_length_fields_identical': True, 'runtime_tested': False}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
