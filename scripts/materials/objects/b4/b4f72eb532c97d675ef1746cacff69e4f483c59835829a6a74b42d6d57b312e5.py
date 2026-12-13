from __future__ import annotations
import hashlib
import json
import struct
from pathlib import Path
from chronostasia_format import read_mes_archive, read_res_archive
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'build_eboot_ready'
OUTPUT = ROOT / 'build_startup_fixed_20261202'
INDEX_ENTRY_SIZE = 64
INDEX_NAME_SIZE = 56

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def read_cached_index(data: bytes) -> list[tuple[str, int, int]]:
    count = struct.unpack_from('<I', data)[0]
    if len(data) != 4 + count * INDEX_ENTRY_SIZE:
        raise ValueError('RES 中的 MES.DAT 缓存索引长度与条目数不符。')
    result = []
    for index in range(count):
        start = 4 + index * INDEX_ENTRY_SIZE
        name = data[start:start + INDEX_NAME_SIZE].split(b'\x00', 1)[0]
        offset, size = struct.unpack_from('<II', data, start + INDEX_NAME_SIZE)
        result.append((name.decode('ascii'), offset, size))
    return result

def find_res_member(data: bytes, name: str) -> tuple[int, int]:
    matches = [entry for entry in read_res_archive(data) if entry[0] == name]
    if len(matches) != 1:
        raise ValueError(f'RES 内应有且仅有一个 {name} 成员。')
    _, offset, size, _ = matches[0]
    return (offset, size)

def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f'输出目录已存在，拒绝覆盖：{OUTPUT}')
    source_mes = (SOURCE / 'MES.DAT').read_bytes()
    source_res = (SOURCE / 'RES.DAT').read_bytes()
    original_mes = (ROOT / 'PSP_GAME' / 'USRDIR' / 'MES.DAT').read_bytes()
    original_res = (ROOT / 'PSP_GAME' / 'USRDIR' / 'RES.DAT').read_bytes()
    source_entries = read_mes_archive(source_mes)
    original_entries = read_mes_archive(original_mes)
    original_index_offset, original_index_size = find_res_member(original_res, 'MES.DAT')
    original_index = original_res[original_index_offset:original_index_offset + original_index_size]
    if read_cached_index(original_index) != original_entries:
        raise ValueError('原版 RES 中的缓存目录与原版 MES 外档目录不一致。')
    index_offset, index_size = find_res_member(source_res, 'MES.DAT')
    stale_index = source_res[index_offset:index_offset + index_size]
    cached_entries = read_cached_index(stale_index)
    if cached_entries != original_entries:
        raise ValueError('当前汉化 RES 中的缓存目录不是预期的原版缓存目录。')
    if len(cached_entries) != len(source_entries):
        raise ValueError('汉化前后脚本条目数改变。')
    repaired_index = bytearray(stale_index)
    changes = []
    for index, (cached_entry, source_entry) in enumerate(zip(cached_entries, source_entries)):
        old_name, old_offset, old_size = cached_entry
        new_name, new_offset, new_size = source_entry
        if old_name != new_name:
            raise ValueError(f'脚本目录条目顺序改变：{old_name} / {new_name}')
        field_offset = 4 + index * INDEX_ENTRY_SIZE + INDEX_NAME_SIZE
        struct.pack_into('<II', repaired_index, field_offset, new_offset, new_size)
        if old_offset != new_offset or old_size != new_size:
            changes.append({'name': old_name, 'old_offset': old_offset, 'new_offset': new_offset, 'old_size': old_size, 'new_size': new_size, 'res_offset_field': index_offset + field_offset})
    if read_cached_index(repaired_index) != source_entries:
        raise AssertionError('新缓存目录与汉化 MES 外档逐条比对失败。')
    repaired_res = bytearray(source_res)
    repaired_res[index_offset:index_offset + index_size] = repaired_index
    if len(repaired_res) != len(source_res):
        raise AssertionError('最小修复改变了 RES 总长度。')
    if repaired_res[:index_offset] != source_res[:index_offset]:
        raise AssertionError('缓存索引之前的 RES 数据改变。')
    if repaired_res[index_offset + index_size:] != source_res[index_offset + index_size:]:
        raise AssertionError('缓存索引之后的 RES 数据改变。')
    verified_index_offset, verified_index_size = find_res_member(repaired_res, 'MES.DAT')
    verified_index = repaired_res[verified_index_offset:verified_index_offset + verified_index_size]
    if read_cached_index(verified_index) != source_entries:
        raise AssertionError('最终 RES 缓存目录回读失败。')
    changed_member_names = []
    original_built_members = {name: source_res[offset:offset + size] for name, offset, size, _ in read_res_archive(source_res)}
    for name, offset, size, _ in read_res_archive(repaired_res):
        if repaired_res[offset:offset + size] != original_built_members[name]:
            changed_member_names.append(name)
    if changed_member_names != ['MES.DAT']:
        raise AssertionError(f'修复范围超出 MES 索引成员：{changed_member_names}')
    OUTPUT.mkdir()
    (OUTPUT / 'MES.DAT').write_bytes(source_mes)
    (OUTPUT / 'RES.DAT').write_bytes(repaired_res)
    (OUTPUT / 'FONT0.IMG').write_bytes((SOURCE / 'FONT0.IMG').read_bytes())
    report = {'purpose': '同步 RES.DAT 内 MES.DAT 缓存目录，使其引用汉化外档的实际脚本偏移和长度。', 'source_directory': str(SOURCE), 'output_directory': str(OUTPUT), 'source_mes_sha256': digest(source_mes), 'source_res_sha256': digest(source_res), 'repaired_mes_sha256': digest(source_mes), 'repaired_res_sha256': digest(repaired_res), 'res_length': len(repaired_res), 'index_offset': index_offset, 'index_size': index_size, 'index_entry_count': len(source_entries), 'index_layout': 'u32 count; count * {char name[56]; u32 offset; u32 size}', 'old_cached_index_matches_original_mes': True, 'new_cached_index_matches_translated_mes': True, 'changed_res_member_names': changed_member_names, 'changed_index_entry_count': len(changes), 'changed_offset_entry_count': sum((item['old_offset'] != item['new_offset'] for item in changes)), 'changed_size_entry_count': sum((item['old_size'] != item['new_size'] for item in changes)), 'changes': changes, 'runtime_tested': False}
    (OUTPUT / 'resource_index_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key != 'changes'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
