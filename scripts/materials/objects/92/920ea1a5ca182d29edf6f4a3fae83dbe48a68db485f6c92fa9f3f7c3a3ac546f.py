"""Synchronize Chinese alias codes with the game's native JIS/Unicode tables."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib
import json
from pathlib import Path
import struct
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *
WORK = Path(__file__).resolve().parent.parent
ISO = Path(json.loads((WORK / 'reports/iso_inventory.json').read_text('utf-8'))['source'])

def main():
    original = {}
    with ISO.open('rb') as stream:
        for name, lba in [('jis2ucs.bin', 57488), ('ucs2jis.bin', 57648)]:
            path = WORK / 'original' / name
            stream.seek(lba * 2048)
            raw = stream.read(131072)
            if path.exists():
                assert path.read_bytes() == raw
            else:
                path.write_bytes(raw)
            original[name] = raw
    tables = {name: bytearray(raw) for name, raw in original.items()}
    machine = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    elf = (WORK / 'original/EBOOT.ELF').read_bytes()
    machine.mem_map(0, 4194304)
    machine.mem_write(0, elf[192:192 + 3159940])
    candidate = bytearray((WORK / 'build/EBOOT.ELF').read_bytes())
    edits = []
    for va, before, after in [(2027312, 623837143, 623837141), (2027316, 768409603, 768409601)]:
        assert struct.unpack_from('<I', candidate, va + 192)[0] == before, hex(va)
        struct.pack_into('<I', candidate, va + 192, after)
        machine.mem_write(va, struct.pack('<I', after))
        edits.append(dict(va=hex(va), original=hex(before), patched=hex(after)))
    machine.mem_write(945500, struct.pack('<H', 8481))
    machine.mem_map(33554432, 1048576)
    machine.mem_map(50331648, 393216)
    stop, string, pointer, output = (34598912, 50331648, 50335744, 50339840)
    stack = 34537472

    def call(pc, a0, a1=0, a2=0):
        machine.reg_write(UC_MIPS_REG_SP, stack)
        machine.reg_write(UC_MIPS_REG_RA, stop)
        for reg, val in [(UC_MIPS_REG_A0, a0), (UC_MIPS_REG_A1, a1), (UC_MIPS_REG_A2, a2)]:
            machine.reg_write(reg, val)
        machine.emu_start(pc, stop, count=20000)
        assert machine.reg_read(UC_MIPS_REG_PC) == stop
        return machine.reg_read(UC_MIPS_REG_V0)

    def jis_key(encoded):
        machine.mem_write(string, encoded + b'\x00\x00')
        machine.mem_write(pointer, struct.pack('<I', string))
        result = call(2026804, pointer)
        assert int.from_bytes(machine.mem_read(pointer, 4), 'little') == string + len(encoded)
        machine.mem_write(pointer, struct.pack('<I', output))
        call(2027184, pointer, result)
        end = int.from_bytes(machine.mem_read(pointer, 4), 'little')
        assert bytes(machine.mem_read(output, end - output)) == encoded, (encoded.hex(), hex(result), bytes(machine.mem_read(output, end - output)).hex())
        return result
    codec = json.loads((WORK / 'reports/alias_codec.json').read_text('utf-8'))
    proof = []
    for row in codec['aliases']:
        character = row['character']
        encoded = bytes.fromhex(row['code'])
        key = jis_key(encoded)
        old_u = struct.unpack_from('<H', tables['jis2ucs.bin'], key * 2)[0]
        old_j = struct.unpack_from('<H', tables['ucs2jis.bin'], ord(character) * 2)[0]
        assert old_u == 0 or 57344 <= old_u <= 63743, (character, key, old_u)
        struct.pack_into('<H', tables['jis2ucs.bin'], key * 2, ord(character))
        struct.pack_into('<H', tables['ucs2jis.bin'], ord(character) * 2, key)
        proof.append(dict(character=character, code=encoded.hex(), jis_key=key, original_unicode=old_u, original_reverse=old_j))
    for name, raw in tables.items():
        dest = WORK / 'build/iso_members/data' / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
    (WORK / 'build/EBOOT.final.ELF').write_bytes(candidate)
    machine.mem_write(50462720, bytes(tables['jis2ucs.bin']))
    machine.mem_write(50593792, bytes(tables['ucs2jis.bin']))
    machine.mem_write(945512, struct.pack('<II', 50462720, 50593792))
    results = []
    for character, code in codec['unicode_to_code'].items():
        number = int(code, 16)
        encoded = number.to_bytes(1 if number < 256 else 2, 'big')
        machine.mem_write(string, encoded + b'\x00\x00')
        call(2028296, output, 128, string)
        converted = bytes(machine.mem_read(output, 4))
        expected = character.encode('utf-16le') + b'\x00\x00'
        if converted != expected:
            results.append(dict(character=character, code=code, actual=converted.hex()))
        if any((row['character'] == character for row in codec['aliases'])):
            assert converted == expected, (character, code, converted.hex())
            machine.mem_write(string, expected)
            call(2028544, output, 128, string)
            assert bytes(machine.mem_read(output, len(encoded) + 1)) == encoded + b'\x00'
    report = dict(alias_count=len(proof), aliases=proof, existing_compatibility_variants=results, executable_edits=edits, final_elf_sha256=hashlib.sha256(candidate).hexdigest(), sha256={name: hashlib.sha256(raw).hexdigest() for name, raw in tables.items()}, native_functions=['0x1372f4', '0x1eed34', '0x1eeeb0', '0x1ef308', '0x1ef400'], runtime_tested=False)
    (WORK / 'reports/name_conversion_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(alias_count=len(proof), compatibility_variants=results), ensure_ascii=False))
if __name__ == '__main__':
    main()
