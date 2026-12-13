"""Native NMB identity and CRI TOC growth evidence; CPU-only."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from pathlib import Path
import struct
import zlib
from hyakki_intake import REPORT, WORK, load_cpk, save_json, progress, sha256
from hyakki_native_cpu import NativeCPU
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_V0, UC_MIPS_REG_PC, UC_MIPS_REG_RA

def add_memcpy(cpu):

    def copy(uc, address, size, user):
        a, b, n = [uc.reg_read(r) for r in (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2)]
        uc.mem_write(a, bytes(uc.mem_read(b, n)))
        uc.reg_write(UC_MIPS_REG_V0, a)
        uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    cpu.uc.hook_add(UC_HOOK_CODE, copy, begin=450064, end=450064)

def nmb():
    meta = next((r for r in json.loads((REPORT / 'selected_members_by_id.json').read_text(encoding='utf-8')) if r['name'] == 'data0.nmb'))
    data = Path(meta['path']).read_bytes()
    _, count, root, pool_size = struct.unpack_from('<4I', data)
    assert data[:4] == b'\x00NMB' and count == 5077
    pool = 16 + 40 * count
    assert len(data) == pool + pool_size
    cpu = NativeCPU()
    obj = cpu.alloc(32)
    raw = cpu.alloc(len(data))
    cpu.uc.mem_write(raw, data)
    cpu.call(255780, obj, raw, len(data))
    search = cpu.alloc(256)
    steps = cpu.alloc(4)
    names = []
    for index in range(count):
        values = struct.unpack_from('<5I', data, 16 + index * 20)
        strings = [data[pool + off:data.index(0, pool + off)] for off in values[:3]]
        assert zlib.crc32(strings[0]) == values[3]
        assert sum(strings[0]) == values[4]
        cpu.uc.mem_write(search, strings[0] + b'\x00')
        cpu.write_word(steps, 0)
        actual = cpu.call(255180, obj, search, steps)
        assert actual < count
        if actual != index:
            other = struct.unpack_from('<5I', data, 16 + actual * 20)
            other_strings = [data[pool + off:data.index(0, pool + off)] for off in other[:3]]
            assert other_strings[0] == strings[0] and other_strings[2] == strings[2], (index, actual, strings, other_strings)
            assert strings[0] == b'endroll.ks' and {index, actual} == {12, 75}
            assert (WORK / 'native_members/00012/endroll.ks').read_bytes() == (WORK / 'native_members/00075/endroll.ks').read_bytes()
        names.append({'index': index, 'native_lookup_result': actual, 'alias': strings[0].decode('ascii'), 'directory': strings[1].decode('ascii'), 'source_filename': strings[2].decode('ascii'), 'lookup_steps': cpu.word(steps)})
    cpu.uc.mem_write(search, b'__absent_translation_resource__\x00')
    assert cpu.call(255180, obj, search, steps) == 4294967295
    save_json(REPORT / 'native_nmb_cpu_proof.json', {'source_sha256': sha256(data), 'record_count': count, 'root': root, 'all_aliases_native_lookup_exact': True, 'fifth_field': 'sum of alias encoded bytes, verified by native 0x1E83C; not CPK id or byte size', 'resource_identity_unchanged': True, 'names': names, 'runtime_tested': False})
    progress('data0.nmb全部5077个别名已由原生CPU查找精确返回原记录；第5字段核实为字节和校验，非资源偏移/大小，NMB可保持原字节。')

def cpk_toc():
    helper = load_cpk()
    target = WORK / 'build/replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk'
    cpk = helper.CPK(str(target))
    table = cpk.toc
    raw = bytes(table.raw[:table.table_size + 8])
    cpu = NativeCPU()
    add_memcpy(cpu)
    allocator = cpu.alloc(16)
    cpu.write_word(allocator, 120296)
    cpu.write_word(allocator + 8, 26120)
    src = cpu.alloc(len(raw))
    cpu.uc.mem_write(src, raw)
    handle = cpu.call(941104, allocator, src, len(raw))
    assert handle
    context = cpu.alloc(32)
    cpu.write_word(context, handle)
    cpu.write_word(context + 4, len(cpk.entries))
    native_object = cpu.alloc(48)
    native_header = cpu.alloc(128)
    cpu.uc.mem_write(native_header + 96, 7 .to_bytes(2, 'little'))
    cpu.write_word(native_object + 8, native_header)
    cpu.write_word(native_object, handle)
    cpu.write_word(native_object + 4, len(cpk.entries))
    output = cpu.alloc(64)
    changed = {r['id'] for r in json.loads((REPORT / 'cpk_rebuild_proof.json').read_text(encoding='utf-8'))['members']}
    checked = []
    for index, entry in enumerate(cpk.entries):
        if entry['id'] not in changed:
            continue
        assert cpu.call(830560, native_object, output, index) == 1
        packed, extracted = (cpu.word(output + 8), cpu.word(output + 12))
        offset = cpu.word(output + 16) | cpu.word(output + 20) << 32
        assert (packed, extracted, offset) == (entry['FileSize'], entry['ExtractSize'], entry['offset']), (entry, packed, extracted, offset)
        checked.append({'id': entry['id'], 'packed_size': packed, 'extract_size': extracted, 'offset': offset})
    save_json(REPORT / 'native_cpk_growth_cpu_proof.json', {'target_sha256': sha256(target.read_bytes()), 'changed_members': checked, 'native_toc_function': '0xCAC60', 'native_utf_parser': '0xE5C30', 'all_changed_offsets_and_sizes_obtained_from_final_toc': True, 'native_version7_relative_base': 2048, 'no_new_resource_id': True, 'raw_member_read_allocation_evidence': '0xF65C allocates compressed ExtractSize or raw FileSize obtained from the resource descriptor; 0xCAD04/0xCAD1C/0xCAD44 read FileSize/ExtractSize/FileOffset by name.', 'runtime_tested': False})
    cpk.f.close()
    progress('原生CRI UTF/TOC读者已读取最终CPK的146个修改成员，实际packed/extract大小及偏移全部吻合；资源增长仅来自索引值，无新增资源身份。')
if __name__ == '__main__':
    import sys
    (nmb if sys.argv[1] == 'nmb' else cpk_toc)()
