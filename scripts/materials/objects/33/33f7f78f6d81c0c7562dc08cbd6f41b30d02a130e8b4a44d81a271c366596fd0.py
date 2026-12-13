"""Restore the original Japanese game title while keeping translated save UI."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
ROOT = Path(__file__).resolve().parent
BASE = ROOT / 'build_release_savedata_v13_20261202'
OUTPUT = ROOT / 'build_release_original_title_v14_20261203'
SOURCE_SFO = ROOT / 'PSP_GAME' / 'PARAM.SFO'
PSPDECRYPT = ROOT.parent / 'tools' / 'pspdecrypt' / 'pspdecrypt.exe'
SIGN_ELF = ROOT / 'tools_sign_np' / 'sign_elf.exe'
EBOOT_STRINGS = ({'offset': 383708, 'span': 24, 'source': '克罗诺斯塔西娅', 'target': 'クロノスタシア', 'purpose': 'PSP save-data title; restore the original Japanese game name'}, {'offset': 383732, 'span': 20, 'source': '存档数据', 'target': '存档数据', 'purpose': 'PSP save-data heading'}, {'offset': 383752, 'span': 52, 'source': '克罗诺斯塔西娅的存档数据', 'target': 'クロノスタシア的存档数据', 'purpose': 'PSP save-data description; retain the original Japanese game name'})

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
        if len(target) > item['span']:
            raise AssertionError(f'UTF-8 target exceeds original slot at {start:#x}')
        image[start:end] = target + b'\x00' + bytes(item['span'] - len(target) - 1)
        spans.append((start, end))
        audit.append({**item, 'source_utf8_bytes': len(source), 'target_utf8_bytes': len(target), 'source_hex': source.hex(), 'target_hex': target.hex()})
    changed = [i for i, (before, after) in enumerate(zip(data, image)) if before != after]
    if any((not any((start <= pos < end for start, end in spans)) for pos in changed)):
        raise AssertionError('EBOOT changed outside the three audited UTF-8 slots')
    return (bytes(image), audit)

def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f'Refusing to replace existing build: {OUTPUT}')
    for path in (BASE / 'EBOOT.BIN', BASE / 'MES.DAT', BASE / 'RES.DAT', SOURCE_SFO, PSPDECRYPT, SIGN_ELF):
        if not path.is_file():
            raise FileNotFoundError(path)
    OUTPUT.mkdir()
    decrypted = OUTPUT / 'EBOOT.v13.roundtrip.ELF'
    subprocess.run([str(PSPDECRYPT), f'--outfile={decrypted}', str(BASE / 'EBOOT.BIN')], check=True)
    source_elf = decrypted.read_bytes()
    patched_elf, eboot_audit = patch_utf8_slots(source_elf)
    (OUTPUT / 'EBOOT.ELF').write_bytes(patched_elf)
    subprocess.run([str(SIGN_ELF), str(OUTPUT / 'EBOOT.ELF'), str(OUTPUT / 'EBOOT.BIN')], check=True)
    roundtrip = OUTPUT / 'EBOOT.roundtrip.ELF'
    subprocess.run([str(PSPDECRYPT), f'--outfile={roundtrip}', str(OUTPUT / 'EBOOT.BIN')], check=True)
    if roundtrip.read_bytes() != patched_elf:
        raise AssertionError('Encrypted EBOOT round-trip differs from the restored-title ELF')
    sfo = SOURCE_SFO.read_bytes()
    if 'クロノスタシア'.encode('utf-8') not in sfo:
        raise AssertionError('Original PARAM.SFO does not contain the Japanese game title')
    shutil.copyfile(SOURCE_SFO, OUTPUT / 'PARAM.SFO')
    for name in ('MES.DAT', 'RES.DAT', 'FONT0.IMG'):
        shutil.copyfile(BASE / name, OUTPUT / name)
    for name in ('MES.DAT', 'RES.DAT'):
        if (OUTPUT / name).read_bytes() != (BASE / name).read_bytes():
            raise AssertionError(f'v14 unexpectedly changed v13 resource {name}')
    report = {'title_id': 'ULJM06359', 'game_version': '1.01', 'build_date': '2026-12-03', 'base_build': str(BASE), 'param_sfo_restored_original': True, 'param_sfo_sha256': sha256(sfo), 'param_sfo_title': 'クロノスタシア', 'eboot_utf8_patches': eboot_audit, 'eboot_encrypted_roundtrip_exact': True, 'resources': {name: {'size': (OUTPUT / name).stat().st_size, 'sha256': sha256((OUTPUT / name).read_bytes())} for name in ('EBOOT.BIN', 'MES.DAT', 'RES.DAT', 'PARAM.SFO', 'FONT0.IMG')}, 'runtime_tested': False}
    (OUTPUT / 'original_title_restore_audit_v14.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUTPUT / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
