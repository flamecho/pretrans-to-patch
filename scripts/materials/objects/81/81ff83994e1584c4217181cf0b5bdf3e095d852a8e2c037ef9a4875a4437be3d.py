"""Water-only guarded native resource rebuild; source ISO remains read-only."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime
import hashlib
import json
import struct
import subprocess
WORK = Path(__file__).resolve().parents[1]
REPORT = Path(_ptp_config.value('input_67d02da42b'))
OWN = WORK / 'agent_native'
OUT = WORK / 'build/native'

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def save(name, value):
    (REPORT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def progress(text):
    line = f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} [Solomon 水 PSP native] {text}\n"
    for path in (REPORT / 'agent_native/progress.md', REPORT / '进度.md', Path(_ptp_config.value('input_6a402dcf8b'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)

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

def encoding(mapping, text):
    return b''.join((c.encode('ascii') if c in '\r\n\t' else bytes.fromhex(mapping[c]['bytes']) for c in text))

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

def shared_table(mapping):
    rows = json.loads((REPORT / 'agent_native/translation-ui-layout.json').read_text(encoding='utf-8'))
    assert len(rows) == 209 and [r['index'] for r in rows] == list(range(209))
    result = bytearray(struct.pack('<4I', len(rows), 2, 0, 2) + bytes(4 * len(rows)))
    for row in rows:
        field = 16 + 4 * row['index']
        start = len(result)
        struct.pack_into('<I', result, field, start - field)
        blob = encoding(mapping, row['target_layout']) + b'\x00'
        integer = start + 8 + len(blob) + 3 & ~3
        result += struct.pack('<2I', 8, integer - (start + 4)) + blob
        result += bytes(integer - len(result))
        result += struct.pack('<I', row['attribute'])
    keep_write(OWN / 'build/shared.bin', bytes(result))
    return bytes(result)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    inventory = json.loads((REPORT / 'resource-inventory.json').read_text(encoding='utf-8'))
    rows = inventory['entries']
    source = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    assert len(rows) == 14592 and len(source) == 250888192
    assert sha(source) == inventory['data_sha256'] == '7b7fc4e3c181ce00bb793355c2f97ecefd81ad403699013f022598f9301b442f'
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    common_source = source[rows[17]['offset']:rows[17]['offset'] + rows[17]['size']]
    fonts = {i: (WORK / path).read_bytes() for i, path in ((0, 'build/font/jis-unicode.bin'), (1, 'build/font/glyph-list.bin'), (2, 'build/font/main.tx'), (3, 'build/font/ascii.tx'))}
    common = pack_common(common_source, fonts)
    assert len(common) <= 2097152
    keep_write(OUT / 'cmn.pak', common)
    shared = shared_table(mapping)
    messages = (WORK / 'build/text/pct_mess.dat').read_bytes()
    replacements = {2: shared, 17: common, 506: messages}
    twin, retained = (rows[9548], rows[10792])
    assert twin['name'] == retained['name'] == 'data/vo/a/AND_1028.at3'
    old_twin = source[twin['offset']:twin['offset'] + twin['size']]
    assert len(old_twin) == 519800
    assert old_twin == source[retained['offset']:retained['offset'] + retained['size']]
    result = bytearray(source)
    targets = {2: rows[2]['offset'], 17: rows[17]['offset'], 506: rows[506]['offset']}
    target_limits = {2: rows[3]['offset'], 17: rows[20]['offset'], 506: rows[507]['offset']}
    moved = []
    cursor = twin['offset']
    for index in (18, 19):
        row = rows[index]
        cursor = cursor + 2047 & ~2047
        blob = source[row['offset']:row['offset'] + row['size']]
        assert cursor + len(blob) <= rows[9549]['offset']
        result[cursor:cursor + len(blob)] = blob
        struct.pack_into('<II', result, index * 8, cursor, len(blob))
        moved.append({'index': index, 'old_offset': row['offset'], 'new_offset': cursor, 'bytes': len(blob), 'sha256': sha(blob)})
        cursor += len(blob)
    struct.pack_into('<II', result, 9548 * 8, retained['offset'], retained['size'])
    writes = []
    for index, blob in replacements.items():
        start = targets[index]
        assert start % 2048 == 0 and start + len(blob) <= target_limits[index], (index, len(blob), target_limits[index] - start)
        result[start:start + len(blob)] = blob
        struct.pack_into('<II', result, index * 8, start, len(blob))
        writes.append({'index': index, 'offset': start, 'bytes': len(blob), 'capacity': target_limits[index] - start, 'sha256': sha(blob)})
    assert len(result) == len(source)
    keep_write(OUT / 'DATA.DAT', bytes(result))
    original = (WORK / 'original/EBOOT.elf').read_bytes()
    image = bytearray(original)
    config = json.loads((REPORT / 'agent_native/native-config.json').read_text(encoding='utf-8'))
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
        assert old_high & 65535 == 12 and old_low & 65535 == 38336
        assert old_high >> 26 == 15 and old_low >> 26 == 9
        struct.pack_into('<I', image, 192 + high, old_high & 4294901760 | buffer + 32768 >> 16)
        struct.pack_into('<I', image, 192 + low, old_low & 4294901760 | buffer & 65535)
        changes.append({'high_va': high, 'low_va': low, 'old_high': old_high, 'old_low': old_low, 'new_high': struct.unpack_from('<I', image, 192 + high)[0], 'new_low': struct.unpack_from('<I', image, 192 + low)[0]})
    relocation = config['relocation_header']
    assert image[relocation[1]:relocation[1] + relocation[4]] == original[relocation[1]:relocation[1] + relocation[4]]
    keep_write(OUT / 'EBOOT.edited.elf', bytes(image))
    retail = (WORK / 'original/PSP_GAME/SYSDIR/EBOOT.BIN').read_bytes()
    header = bytearray(retail)
    assert header[:4] == b'~PSP' and struct.unpack_from('<I', header, 88)[0] == old_memsz
    filesz = config['program_headers'][1][4]
    assert filesz == 0 and struct.unpack_from('<I', header, 56)[0] == old_memsz - filesz
    header_sizes = {56: new_memsz - filesz, 88: new_memsz}
    for at, value in header_sizes.items():
        struct.pack_into('<I', header, at, value)
    keep_write(OUT / 'EBOOT.header-template.bin', bytes(header))
    tools = OWN / 'tool_inputs'
    signer = tools / 'sign_eboot_local.exe'
    provenance = json.loads((tools / 'encryptor_provenance.json').read_text(encoding='utf-8'))
    assert sha(signer.read_bytes()) == provenance['tool_sha256']
    prior = OUT / 'EBOOT.readback.elf'
    eboot = OUT / 'EBOOT.BIN'
    if not eboot.exists() or not prior.exists() or prior.read_bytes() != bytes(image):
        if eboot.exists():
            keep_write(OUT / ('history/EBOOT.BIN.' + sha(eboot.read_bytes())[:12]), eboot.read_bytes())
        completed = subprocess.run([str(signer), str(OUT / 'EBOOT.header-template.bin'), str(OUT / 'EBOOT.edited.elf'), str(eboot)], check=True, timeout=60, cwd=OUT, capture_output=True)
        assert completed.returncode == 0
    encrypted = eboot.read_bytes()
    assert len(encrypted) == len(retail) and encrypted[:4] == b'~PSP'
    assert encrypted[208:212] == retail[208:212]
    assert all((struct.unpack_from('<I', encrypted, at)[0] == value for at, value in header_sizes.items()))
    subprocess.run([_ptp_config.value('input_f3b6dda81d'), '-o', str(prior), str(eboot)], check=True, capture_output=True, timeout=60)
    assert prior.read_bytes() == bytes(image)
    report = {'disc_id': 'ULJM06203', 'data_source_size': len(source), 'data_output_size': len(result), 'data_sha256': sha(result), 'changed_members': sorted(replacements), 'member_writes': writes, 'relocated_unchanged_members': moved, 'shared_identical_member': {'redirected': 9548, 'retained': 10792, 'bytes': len(old_twin), 'sha256': sha(old_twin), 'offset': retained['offset'], 'name': twin['name']}, 'layout_strategy': 'Original archive extents retained except two unchanged resources relocated into a verified whole-file duplicate extent; enlarged common stays at original start.', 'common_memory_budget': {'start': 'heap+0xc60800', 'next_pool': 'heap+0xe60800', 'bytes': 2097152, 'used': len(common), 'remaining': 2097152 - len(common), 'source_sites': ['0x2086c..0x20884', '0x17ea8..0x17ec4']}, 'eboot_elf_sha256': sha(image), 'eboot_sha256': sha(encrypted), 'eboot_size': len(encrypted), 'elf_length_preserved': True, 'relocations_preserved': True, 'old_segment1_memsz': old_memsz, 'new_segment1_memsz': new_memsz, 'segment1_initialized_bytes': filesz, 'new_psp_bss_size': header_sizes[56], 'index_buffer': {'offset_in_segment1': buffer, 'runtime_relative_address': config['segment1_base'] + buffer, 'bytes': 8192}, 'code_changes': changes, 'crypto_tool_sha256': sha(signer.read_bytes()), 'eboot_decrypted_readback_exact': True, 'runtime_tested': False, 'unchanged_disc_module': 'libccc.prx retained byte-identical; JIS Unicode table replaced only inside common PAK'}
    save('resource-build.json', report)
    progress(_ptp_config.value('text_data_a7ea374e9e'))
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
