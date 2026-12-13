"""Fixed-slot native UI edits, retained relocations and encrypted PSP readback."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import json
from pathlib import Path
import struct
import subprocess
from hyakki_intake import REPORT, WORK, save_json, progress, sha256
from hyakki_native_analysis import ELF, CODE
from hyakki_native_cpu import NativeCPU
from hyakki_encoding import encode, decode
SIGN = Path(_ptp_config.value('input_9f4c950c44'))
DECRYPT = Path(_ptp_config.value('input_853eb8dea5'))

def sign_and_readback(elf_path, target, prefix):
    original = WORK / 'game_code/SYSDIR_EBOOT.BIN'
    assert sha256(SIGN.read_bytes()) == 'ca4363badc9474523813e3a7768164920a094adfc9ba78a5d34ca0121cbc5a18'
    target.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run([str(SIGN), str(original), str(elf_path), str(target)], capture_output=True, check=True)
    (WORK / 'build' / (prefix + '_sign.log')).write_bytes(result.stdout + result.stderr)
    plain = WORK / 'build' / (prefix + '_readback.elf')
    result = subprocess.run([str(DECRYPT), '-o', str(plain), str(target)], capture_output=True, check=True)
    (WORK / 'build' / (prefix + '_decrypt.log')).write_bytes(result.stdout + result.stderr)
    assert plain.read_bytes() == elf_path.read_bytes(), 'PSP encrypted container changed ELF or relocation bytes'
    signed = target.read_bytes()
    assert signed[:128] == original.read_bytes()[:128]
    assert len(signed) == original.stat().st_size
    assert signed[208:212] == original.read_bytes()[208:212]
    return {'container_size': len(signed), 'container_sha256': sha256(signed), 'elf_sha256': sha256(plain.read_bytes()), 'first_0x80_header_preserved': True, 'source_tag_preserved': True, 'independent_decryption_exact': True}

def main():
    noop = sign_and_readback(WORK / 'game_code/SYSDIR_EBOOT.BIN.dec', WORK / 'build/noop_EBOOT.BIN', 'noop')
    source = (WORK / 'build/encoding_stage.elf').read_bytes()
    edited = bytearray(source)
    rows = json.loads((REPORT / 'native_ui_translation_inventory.json').read_text(encoding='utf-8'))
    pointers = []
    for row in rows:
        start = row['address']
        end = start + row['owned_bytes_including_nul']
        old = row['text'].encode('cp932') + b'\x00'
        assert source[192 + start:192 + end] == old
        new = encode(row['translation']) + b'\x00'
        assert len(new) <= len(old)
        for address in range(1376256, len(CODE) - 3, 4):
            value = struct.unpack_from('<I', CODE, address)[0]
            if start < value < end - 1:
                pointers.append({'string_va': start, 'interior_target_va': value, 'pointer_va': address})
        edited[192 + start:192 + end] = new.ljust(len(old), b'\x00')
    assert not pointers, ('shared string suffix requires consumer review', pointers)
    image = bytes(edited[192:])
    for row in rows:
        start = row['address']
        end = image.index(0, start)
        assert decode(image[start:end], image) == row['translation']
    allowed = set()
    mapping = json.loads((REPORT / 'native_character_encoding_map.json').read_text(encoding='utf-8'))
    for row in mapping['changes']:
        allowed.update(range(row['file_offset'], row['file_offset'] + 2))
    for row in rows:
        allowed.update(range(row['file_offset'], row['file_offset'] + row['owned_bytes_including_nul']))
    assert len(edited) == len(ELF)
    assert all((index in allowed for index, (a, b) in enumerate(zip(ELF, edited)) if a != b))
    target_elf = WORK / 'build/translated_EBOOT.elf'
    target_elf.write_bytes(edited)
    cpu = NativeCPU(image)
    defaults = []
    for address in (343176, 343188):
        pointer = cpu.call(address)
        defaults.append(decode(cpu.read_c(pointer), image))
    assert defaults == ['忧', '龙田'], defaults
    target = WORK / 'build/replacements/PSP_GAME/SYSDIR/EBOOT.BIN'
    signed = sign_and_readback(target_elf, target, 'translated')
    save_json(REPORT / 'native_executable_build_proof.json', {'noop': noop, 'translated': signed, 'ui_slots': len(rows), 'default_name_getters_cpu': defaults, 'no_interior_shared_string_pointer_found': True, 'all_elf_changes_owned_by_ui_or_encoding_tables': True, 'elf_headers_and_relocations_unchanged': True, 'runtime_tested': False})
    progress(_ptp_config.value('text_data_0a3b44b254'))
if __name__ == '__main__':
    main()
