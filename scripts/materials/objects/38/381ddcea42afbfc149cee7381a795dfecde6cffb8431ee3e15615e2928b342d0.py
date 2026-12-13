from __future__ import annotations
import hashlib
import io
import json
import struct
from pathlib import Path
from capstone import CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32, Cs
from elftools.elf.elffile import ELFFile
from chronostasia_format import parse_mes, read_cached_archive_index, read_mes_archive, read_res_archive
ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / 'audit_resource_consumer_20261202'
BUILD = ROOT / 'build_startup_aligned_20261202'
SOURCE = ROOT / 'PSP_GAME' / 'USRDIR'

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def member(data: bytes, name: str) -> bytes:
    matches = [data[offset:offset + size] for item_name, offset, size, _ in read_res_archive(data) if item_name == name]
    assert len(matches) == 1, name
    return matches[0]

def main() -> None:
    original_elf = (ROOT / 'EBOOT.ELF').read_bytes()
    patched_elf = (ROOT / 'EBOOT.patched_20261201.ELF').read_bytes()
    elf = ELFFile(io.BytesIO(original_elf))
    segments = [{'file_offset': int(segment['p_offset']), 'virtual_address': int(segment['p_vaddr']), 'file_size': int(segment['p_filesz']), 'memory_size': int(segment['p_memsz'])} for segment in elf.iter_segments() if segment['p_type'] == 'PT_LOAD']

    def file_offset(address: int, length: int) -> int:
        for segment in segments:
            relative = address - segment['virtual_address']
            if 0 <= relative and relative + length <= segment['file_size']:
                return segment['file_offset'] + relative
        raise ValueError(f'No file-backed PT_LOAD range for 0x{address:X}')
    mes_name_address = 763540
    mes_name_offset = file_offset(mes_name_address, 8)
    assert original_elf[mes_name_offset:mes_name_offset + 8] == b'MES.DAT\x00'
    disassembler = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    excerpts = [('cached_index_binary_search', 168736, 169064), ('res_load_and_allocation', 169064, 169584), ('res_directory_find', 169584, 169816), ('external_member_seek', 170284, 170680), ('preloaded_or_external_member_read', 170680, 171280), ('mes_file_object_open', 178924, 179072), ('cached_index_attach_to_file_object', 180160, 180448)]
    disassembly = []
    code_equal = True
    code_ranges = []
    for label, start, end in excerpts:
        position = file_offset(start, end - start)
        payload = original_elf[position:position + end - start]
        patched_payload = patched_elf[position:position + end - start]
        code_equal = code_equal and payload == patched_payload
        code_ranges.append({'label': label, 'virtual_start': start, 'virtual_end_exclusive': end, 'file_offset': position, 'length': end - start, 'original_sha256': sha256(payload), 'identical_in_patched_elf': payload == patched_payload})
        disassembly.append(f'{label}  VA 0x{start:08X}..0x{end:08X} (exclusive)\nfile offset 0x{position:08X}; patched code identical: {payload == patched_payload}')
        for instruction in disassembler.disasm(payload, start):
            disassembly.append(f"0x{instruction.address:08X}  {instruction.bytes.hex(' '):11}  {instruction.mnemonic:8} {instruction.op_str}")
        disassembly.append('')
    assert code_equal, 'Resource consumers changed in the translated executable.'
    original_mes = (SOURCE / 'MES.DAT').read_bytes()
    original_res = (SOURCE / 'RES.DAT').read_bytes()
    old_mes = (ROOT / 'build_eboot_ready' / 'MES.DAT').read_bytes()
    old_res = (ROOT / 'build_eboot_ready' / 'RES.DAT').read_bytes()
    fixed_mes = (BUILD / 'MES.DAT').read_bytes()
    fixed_res = (BUILD / 'RES.DAT').read_bytes()
    original_index = read_cached_archive_index(member(original_res, 'MES.DAT'))
    old_index = read_cached_archive_index(member(old_res, 'MES.DAT'))
    fixed_index = read_cached_archive_index(member(fixed_res, 'MES.DAT'))
    original_external = read_mes_archive(original_mes)
    fixed_external = read_mes_archive(fixed_mes)
    assert original_index == original_external
    assert old_index == original_external
    assert old_index != read_mes_archive(old_mes)
    assert fixed_index == fixed_external
    assert fixed_mes == old_mes
    assert len(original_external) == len(fixed_external)
    relocated_address_count = 0
    original_mes_entries = {name: (offset, size) for name, offset, size in original_external}
    for name, offset, size in fixed_external:
        original_offset, original_size = original_mes_entries[name]
        before = parse_mes(original_mes[original_offset:original_offset + original_size])
        after = parse_mes(fixed_mes[offset:offset + size])
        assert before['count'] == after['count']
        assert before['ids'] == after['ids']
        assert len(before['commands']) == len(after['commands'])
        relocation = {old_command.start - before['code_base']: new_command.start - after['code_base'] for old_command, new_command in zip(before['commands'], after['commands'])}
        relocation[before['end'] - before['code_base']] = after['end'] - after['code_base']
        relocation[3] = 3
        for old_address, new_address in zip(before['addresses'], after['addresses']):
            expected = old_address & 2147483648 | relocation[old_address & 2147483647]
            assert new_address == expected, (name, hex(old_address), hex(new_address), hex(expected))
            relocated_address_count += 1
    changes = []
    for before, after in zip(old_index, fixed_index):
        old_name, old_offset, old_size = before
        new_name, new_offset, new_size = after
        assert old_name == new_name
        changes.append({'name': old_name, 'old_offset': old_offset, 'new_offset': new_offset, 'old_size': old_size, 'new_size': new_size})

    def alignment(data: bytes) -> dict:
        entries = read_res_archive(data)
        gaps = [data[offset + size:next_offset] for (_, offset, size, _), (_, next_offset, _, _) in zip(entries, entries[1:])]
        _, last_offset, last_size, _ = entries[-1]
        gaps.append(data[last_offset + last_size:])
        return {'length': len(data), 'member_count': len(entries), 'all_member_offsets_minus_4_multiple_of_64': all(((offset - 4) % 64 == 0 for _, offset, _, _ in entries)), 'length_minus_4_multiple_of_64': (len(data) - 4) % 64 == 0, 'inter_member_and_final_padding_is_zero': all((not any(gap) for gap in gaps)), 'first_member_offset': entries[0][1], 'final_padding_bytes': len(gaps[-1])}
    original_alignment = alignment(original_res)
    fixed_alignment = alignment(fixed_res)
    assert original_alignment['all_member_offsets_minus_4_multiple_of_64']
    assert original_alignment['length_minus_4_multiple_of_64']
    assert original_alignment['inter_member_and_final_padding_is_zero']
    assert fixed_alignment['all_member_offsets_minus_4_multiple_of_64']
    assert fixed_alignment['length_minus_4_multiple_of_64']
    assert fixed_alignment['inter_member_and_final_padding_is_zero']
    assert original_alignment['first_member_offset'] == fixed_alignment['first_member_offset']
    evidence = {'date': '2026-12-02', 'scope': "Resource directory consumers in this title's EBOOT; static evidence only.", 'original_elf_sha256': sha256(original_elf), 'patched_elf_sha256': sha256(patched_elf), 'elf_load_segments': segments, 'disassembled_code_ranges': code_ranges, 'resource_consumer_code_identical_after_text_patch': code_equal, 'mes_file_object': {'virtual_address': 763520, 'name_field_offset': 20, 'name_virtual_address': mes_name_address, 'name_bytes_verified': 'MES.DAT\\0'}, 'original_mes_sha256': sha256(original_mes), 'original_res_sha256': sha256(original_res), 'old_build_mes_sha256': sha256(old_mes), 'old_build_res_sha256': sha256(old_res), 'fixed_build_directory': str(BUILD), 'fixed_mes_sha256': sha256(fixed_mes), 'fixed_res_sha256': sha256(fixed_res), 'cached_index_layout': 'u32 count; count * {char name[56]; u32 offset; u32 size}', 'index_length': len(member(original_res, 'MES.DAT')), 'index_entry_count': len(fixed_index), 'original_cached_index_equals_original_external_directory': True, 'old_build_cached_index_equals_original_external_directory': True, 'old_build_cached_index_differs_from_its_external_directory': True, 'fixed_cached_index_equals_fixed_external_directory': True, 'external_mes_unchanged_by_index_and_alignment_fix': True, 'mes_header_address_entries_verified_against_same_command_identity': relocated_address_count, 'mes_header_address_high_bits_and_ids_preserved': True, 'changed_offset_entry_count': sum((entry['old_offset'] != entry['new_offset'] for entry in changes)), 'changed_size_entry_count': sum((entry['old_size'] != entry['new_size'] for entry in changes)), 'original_res_alignment': original_alignment, 'old_build_res_alignment': alignment(old_res), 'fixed_res_alignment': fixed_alignment, 'directory_changes': changes, 'runtime_claim': 'No runtime conclusion is made by this static audit.'}
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / 'resource_consumer_evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUTPUT / 'eboot_resource_consumers.txt').write_text('\n'.join(disassembly) + '\n', encoding='utf-8')
    print(json.dumps({'audit_directory': str(OUTPUT), 'index_entry_count': len(fixed_index), 'changed_offset_entry_count': evidence['changed_offset_entry_count'], 'changed_size_entry_count': evidence['changed_size_entry_count'], 'resource_consumer_code_identical_after_text_patch': code_equal, 'mes_header_address_entries_verified': relocated_address_count, 'fixed_cached_index_matches_external': True, 'fixed_alignment_matches_native_rule': True}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
