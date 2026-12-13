"""Native Wind archive/PSP executable rebuild with exact-source guards."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import subprocess
from resume_intake import WORK, REPORT, save, progress

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def keep_write(path, blob):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        old = path.read_bytes()
        if old == blob:
            return
        history = path.parent / 'history'
        history.mkdir(exist_ok=True)
        previous = history / (path.name + '.' + sha(old)[:12])
        if not previous.exists():
            previous.write_bytes(old)
    path.write_bytes(blob)

def pack_common(original, replacements):
    count = struct.unpack_from('<I', original)[0]
    assert count == 25
    first = 4 + struct.unpack_from('<I', original, 4)[0]
    result = bytearray(original[:first])
    for i in range(count):
        field = 4 + i * 4
        start = field + struct.unpack_from('<I', original, field)[0]
        size = struct.unpack_from('<I', original, 4 + count * 4 + i * 4)[0]
        part = replacements.get(i, original[start:start + size])
        result += bytes(-len(result) % 32)
        struct.pack_into('<I', result, field, len(result) - field)
        struct.pack_into('<I', result, 4 + count * 4 + i * 4, len(part))
        result += part
    return bytes(result)

def main():
    out = WORK / 'build/native'
    out.mkdir(parents=True, exist_ok=True)
    inventory = json.loads((REPORT / 'resource-inventory.json').read_text(encoding='utf-8'))
    source = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    assert sha(source) == inventory['data_sha256'] == '9cb68f227856ccfb77b98811df17fd585be90f2699338de0fb73e93258a85f95'
    common_row = next((r for r in inventory['entries'] if r['name'] == 'data/cmn/w/cmn.pak'))
    common_index = common_row['index']
    assert common_index == 16
    common_source = source[common_row['offset']:common_row['offset'] + common_row['size']]
    assert sha(common_source) == common_row['sha256']
    replacements = {i: (WORK / path).read_bytes() for i, path in ((0, 'build/font/jis-unicode.bin'), (1, 'build/font/glyph-list.bin'), (2, 'build/font/main.tx'), (3, 'build/font/ascii.tx'))}
    common = pack_common(common_source, replacements)
    keep_write(out / 'cmn.pak', common)
    members = {2: (WORK / 'build/text/shared.bin').read_bytes(), common_index: common, 355: (WORK / 'build/text/pct_mess.dat').read_bytes()}
    result = bytearray(source[:inventory['directory_bytes']])
    for row in inventory['entries']:
        if row['offset'] == 0 and row['size'] == 0:
            continue
        result += bytes(-len(result) % 2048)
        old = source[row['offset']:row['offset'] + row['size']]
        blob = members.get(row['index'], old)
        struct.pack_into('<II', result, row['index'] * 8, len(result), len(blob))
        result += blob
    result += bytes(-len(result) % 2048)
    used_prefix = len(result)
    assert used_prefix <= len(source), ('Native fixed-length ISO strategy cannot accommodate resource growth', used_prefix, len(source))
    result += source[len(result):]
    assert len(result) == len(source)
    keep_write(out / 'DATA.DAT', bytes(result))
    original = (WORK / 'original/EBOOT.elf').read_bytes()
    image = bytearray(original)
    config = json.loads((REPORT / 'native-config.json').read_text(encoding='utf-8'))
    assert sha(original) == config['original_elf_sha256']
    phoff = struct.unpack_from('<I', original, 28)[0]
    phsize = struct.unpack_from('<H', original, 42)[0]
    segment1 = phoff + phsize
    assert tuple(config['program_headers'][1]) == struct.unpack_from('<8I', original, segment1)
    old_memsz = config['old_segment1_memsz']
    buffer = old_memsz + 63 & ~63
    new_memsz = buffer + 8192
    struct.pack_into('<I', image, segment1 + 20, new_memsz)
    changes = []
    for high, low in config['index_pairs']:
        old_high = struct.unpack_from('<I', original, 192 + high)[0]
        old_low = struct.unpack_from('<I', original, 192 + low)[0]
        assert old_high & 65535 == 12 and old_low & 65535 == 38768
        assert old_high >> 26 == 15 and old_low >> 26 == 9
        struct.pack_into('<I', image, 192 + high, old_high & 4294901760 | buffer + 32768 >> 16)
        struct.pack_into('<I', image, 192 + low, old_low & 4294901760 | buffer & 65535)
        changes.append({'high_va': high, 'low_va': low, 'old_high': old_high, 'old_low': old_low, 'new_high': struct.unpack_from('<I', image, 192 + high)[0], 'new_low': struct.unpack_from('<I', image, 192 + low)[0]})
    relocation = config['relocation_header']
    assert image[relocation[1]:relocation[1] + relocation[4]] == original[relocation[1]:relocation[1] + relocation[4]]
    keep_write(out / 'EBOOT.edited.elf', bytes(image))
    retail = (WORK / 'original/PSP_GAME/SYSDIR/EBOOT.BIN').read_bytes()
    header = bytearray(retail)
    assert header[:4] == b'~PSP' and struct.unpack_from('<I', header, 88)[0] == old_memsz
    original_header_sizes = {hex(p): struct.unpack_from('<I', header, p)[0] for p in (56, 88)}
    segment1_filesz = config['program_headers'][1][4]
    assert original_header_sizes['0x38'] == old_memsz - segment1_filesz
    header_sizes = {56: new_memsz - segment1_filesz, 88: new_memsz}
    for p, value in header_sizes.items():
        struct.pack_into('<I', header, p, value)
    keep_write(out / 'EBOOT.header-template.bin', bytes(header))
    tools = Path(_ptp_config.value('input_bf49ef30cf'))
    signer = tools / 'sign_eboot_local.exe'
    provenance = json.loads((tools / 'encryptor_provenance.json').read_text(encoding='utf-8'))
    assert sha(signer.read_bytes()) == provenance['tool_sha256']
    prior = out / 'EBOOT.readback.elf'
    eboot_path = out / 'EBOOT.BIN'
    valid_prior_header = eboot_path.exists() and all((struct.unpack_from('<I', eboot_path.read_bytes(), p)[0] == value for p, value in header_sizes.items()))
    if not valid_prior_header or not prior.exists() or prior.read_bytes() != bytes(image):
        if eboot_path.exists():
            old = eboot_path.read_bytes()
            history = out / 'history'
            history.mkdir(exist_ok=True)
            previous = history / ('EBOOT.BIN.' + sha(old)[:12])
            if not previous.exists():
                previous.write_bytes(old)
        completed = subprocess.run([str(signer), str(out / 'EBOOT.header-template.bin'), str(out / 'EBOOT.edited.elf'), str(out / 'EBOOT.BIN')], check=True, timeout=60, cwd=out, capture_output=True)
        assert completed.returncode == 0
    encrypted = (out / 'EBOOT.BIN').read_bytes()
    assert len(encrypted) == len(retail), (len(encrypted), len(retail))
    assert encrypted[:4] == b'~PSP' and encrypted[208:212] == retail[208:212]
    assert all((struct.unpack_from('<I', encrypted, p)[0] == value for p, value in header_sizes.items()))
    decryptor = Path(_ptp_config.value('input_89906dc879'))
    subprocess.run([str(decryptor), '-o', str(prior), str(out / 'EBOOT.BIN')], check=True, capture_output=True, timeout=60)
    assert prior.read_bytes() == bytes(image)
    report = {'disc_id': 'ULJM06202', 'data_source_size': len(source), 'data_used_prefix': used_prefix, 'data_output_size': len(result), 'data_sha256': sha(result), 'changed_members': sorted(members), 'eboot_elf_sha256': sha(image), 'eboot_sha256': sha(encrypted), 'eboot_size': len(encrypted), 'elf_length_preserved': True, 'relocations_preserved': True, 'old_segment1_memsz': old_memsz, 'new_segment1_memsz': new_memsz, 'original_psp_header_sizes': original_header_sizes, 'segment1_initialized_bytes': segment1_filesz, 'new_psp_bss_size': header_sizes[56], 'index_buffer': {'offset_in_segment1': buffer, 'runtime_relative_address': config['segment1_base'] + buffer, 'bytes': 8192}, 'code_changes': changes, 'crypto_tool_sha256': sha(signer.read_bytes()), 'eboot_decrypted_readback_exact': True, 'runtime_tested': False, 'unchanged_disc_module': 'libccc.prx retained byte-identical; shared JIS Unicode table updated only inside common PAK'}
    save('resource-build.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    progress(_ptp_config.value('text_data_3e68ff8cfc'))
if __name__ == '__main__':
    main()
