"""Translate the PSP save-data UI strings omitted from the v12 text inventory."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
ROOT = Path(__file__).resolve().parent
BASE = ROOT / 'build_release_nonbody_v12_20261202'
OUTPUT = ROOT / 'build_release_savedata_v13_20261202'
SOURCE_SFO = ROOT / 'PSP_GAME' / 'PARAM.SFO'
PSPDECRYPT = ROOT.parent / 'tools' / 'pspdecrypt' / 'pspdecrypt.exe'
SIGN_ELF = ROOT / 'tools_sign_np' / 'sign_elf.exe'
EBOOT_STRINGS = ({'offset': 383708, 'span': 24, 'source': 'クロノスタシア', 'target': '克罗诺斯塔西娅', 'purpose': 'PSP save-data title'}, {'offset': 383732, 'span': 20, 'source': 'セーブデータ', 'target': '存档数据', 'purpose': 'PSP save-data heading'}, {'offset': 383752, 'span': 52, 'source': 'クロノスタシアのセーブデータです', 'target': '克罗诺斯塔西娅的存档数据', 'purpose': 'PSP save-data description'})
SFO_TITLE = '克罗诺斯塔西娅'

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def patch_utf8_slots(data: bytes) -> tuple[bytes, list[dict]]:
    image = bytearray(data)
    spans = []
    audit = []
    for item in EBOOT_STRINGS:
        start = item['offset']
        end = start + item['span']
        source = item['source'].encode('utf-8')
        target = item['target'].encode('utf-8')
        if image[start:start + len(source)] != source:
            raise AssertionError(f'Unexpected source at EBOOT file offset {start:#x}: {image[start:start + len(source)].hex()}')
        if image[start + len(source)] != 0:
            raise AssertionError(f'Missing UTF-8 NUL at EBOOT file offset {start + len(source):#x}')
        if any(image[start + len(source) + 1:end]):
            raise AssertionError(f'Nonzero bytes after source string at {start:#x}')
        if len(target) > len(source):
            raise AssertionError(f'UTF-8 target exceeds the original string slot at {start:#x}: {len(target)} > {len(source)}')
        image[start:end] = target + b'\x00' + bytes(item['span'] - len(target) - 1)
        spans.append((start, end))
        audit.append({**item, 'source_utf8_bytes': len(source), 'target_utf8_bytes': len(target), 'source_hex': source.hex(), 'target_hex': target.hex()})
    for left, right in zip(sorted(spans), sorted(spans)[1:]):
        if left[1] > right[0]:
            raise AssertionError(('overlapping UTF-8 slots', left, right))
    result = bytes(image)
    changed = [i for i, (before, after) in enumerate(zip(data, result)) if before != after]
    if any((not any((start <= pos < end for start, end in spans)) for pos in changed)):
        raise AssertionError('UTF-8 metadata patch changed bytes outside its three string slots')
    return (result, audit)

def patch_sfo_title(data: bytes) -> tuple[bytes, dict]:
    if len(data) < 20 or data[:4] != b'\x00PSF':
        raise AssertionError('PARAM.SFO header is invalid')
    key_table, data_table, count = __import__('struct').unpack_from('<III', data, 8)
    image = bytearray(data)
    found = None
    for index in range(count):
        entry_offset = 20 + index * 16
        key_offset, fmt, data_length, max_length, value_offset = __import__('struct').unpack_from('<HHIII', data, entry_offset)
        key_end = data.index(0, key_table + key_offset)
        key = data[key_table + key_offset:key_end].decode('ascii')
        if key == 'TITLE':
            found = (fmt, data_length, max_length, data_table + value_offset)
            break
    if found is None:
        raise AssertionError('PARAM.SFO TITLE entry is missing')
    fmt, data_length, max_length, value_start = found
    source = 'クロノスタシア'.encode('utf-8')
    target = SFO_TITLE.encode('utf-8')
    if fmt != 516 or data_length != len(source) + 1 or max_length != 128:
        raise AssertionError(('Unexpected PARAM.SFO TITLE layout', fmt, data_length, max_length))
    if data[value_start:value_start + data_length] != source + b'\x00':
        raise AssertionError('PARAM.SFO TITLE value differs from the audited Japanese source')
    value_end = value_start + max_length
    if value_end > len(data) or any(data[value_start + data_length:value_end]):
        raise AssertionError('PARAM.SFO TITLE reserved field is not zero-padded')
    if len(target) + 1 != data_length:
        raise AssertionError('New PARAM.SFO TITLE must retain its original data length')
    image[value_start:value_end] = target + b'\x00' + bytes(max_length - len(target) - 1)
    result = bytes(image)
    changed = [i for i, (before, after) in enumerate(zip(data, result)) if before != after]
    if any((not value_start <= pos < value_end for pos in changed)):
        raise AssertionError('PARAM.SFO patch changed bytes outside the TITLE field')
    return (result, {'key': 'TITLE', 'source': 'クロノスタシア', 'target': SFO_TITLE, 'format': 'UTF-8', 'entry_data_length': data_length, 'reserved_bytes': max_length, 'source_sha256': sha256(data), 'target_sha256': sha256(result), 'changed_byte_count': len(changed)})

def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f'Refusing to replace existing build: {OUTPUT}')
    for path in (BASE / 'EBOOT.BIN', BASE / 'MES.DAT', BASE / 'RES.DAT', SOURCE_SFO, PSPDECRYPT, SIGN_ELF):
        if not path.is_file():
            raise FileNotFoundError(path)
    OUTPUT.mkdir()
    decrypted = OUTPUT / 'EBOOT.v12.roundtrip.ELF'
    subprocess.run([str(PSPDECRYPT), f'--outfile={decrypted}', str(BASE / 'EBOOT.BIN')], check=True)
    source_elf = decrypted.read_bytes()
    patched_elf, eboot_audit = patch_utf8_slots(source_elf)
    (OUTPUT / 'EBOOT.ELF').write_bytes(patched_elf)
    subprocess.run([str(SIGN_ELF), str(OUTPUT / 'EBOOT.ELF'), str(OUTPUT / 'EBOOT.BIN')], check=True)
    roundtrip = OUTPUT / 'EBOOT.roundtrip.ELF'
    subprocess.run([str(PSPDECRYPT), f'--outfile={roundtrip}', str(OUTPUT / 'EBOOT.BIN')], check=True)
    if roundtrip.read_bytes() != patched_elf:
        raise AssertionError('Encrypted EBOOT round-trip differs from the translated ELF')
    original_sfo = SOURCE_SFO.read_bytes()
    patched_sfo, sfo_audit = patch_sfo_title(original_sfo)
    (OUTPUT / 'PARAM.SFO').write_bytes(patched_sfo)
    for name in ('MES.DAT', 'RES.DAT', 'FONT0.IMG'):
        shutil.copyfile(BASE / name, OUTPUT / name)
    report = {'title_id': 'ULJM06359', 'game_version': '1.01', 'build_date': '2026-12-02', 'base_build': str(BASE), 'base_eboot_sha256': sha256((BASE / 'EBOOT.BIN').read_bytes()), 'eboot_utf8_patches': eboot_audit, 'eboot_encrypted_roundtrip_exact': True, 'sfo_patch': sfo_audit, 'resources': {name: {'size': (OUTPUT / name).stat().st_size, 'sha256': sha256((OUTPUT / name).read_bytes())} for name in ('EBOOT.BIN', 'MES.DAT', 'RES.DAT', 'PARAM.SFO', 'FONT0.IMG')}, 'runtime_tested': False}
    (OUTPUT / 'savedata_metadata_audit_v13.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUTPUT / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
