"""Native byte decoder and UF range lookup, with no texture/GPU calls."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from pathlib import Path
import struct
import native_context as native
from adapters.bws_ffu_font import read_uf, utf8key
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X22, UC_ARM64_REG_SP, UC_ARM64_REG_LR
HERE = Path(__file__).resolve().parent

def verify_blob(blob, keys, utf8=False):
    uf = read_uf(blob)
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(0, 17825792)
    uc.mem_write(0, native.RAW)
    obj, scratch, stack, data = (33554432, 34603008, 36696064, 67108864)
    uc.mem_map(obj, 3145728)
    uc.mem_map(data, len(blob) + 4095 & ~4095)
    uc.mem_write(data, blob)
    uc.mem_write(obj, struct.pack('<Q', data))
    uc.mem_write(obj + 8, bytes([int(utf8)]))
    found = []

    def lookup_stop(machine, address, size, user):
        found.append(machine.reg_read(UC_ARM64_REG_X22))
        machine.emu_stop()

    def return_stop(machine, address, size, user):
        machine.emu_stop()
    uc.hook_add(UC_HOOK_CODE, lookup_stop, begin=1035124, end=1035124)
    uc.hook_add(UC_HOOK_CODE, return_stop, begin=16777216, end=16777216)
    table = struct.unpack_from('<I', blob, 24)[0]
    for raw, expected in keys:
        uc.mem_write(scratch, raw + b'\x00' * 8)
        for reg, value in ((UC_ARM64_REG_X0, obj), (UC_ARM64_REG_X1, scratch), (UC_ARM64_REG_X2, scratch + 32), (UC_ARM64_REG_SP, stack), (UC_ARM64_REG_LR, 16777216)):
            uc.reg_write(reg, value)
        uc.emu_start(1034324, 16777220, count=1000)
        assert uc.reg_read(UC_ARM64_REG_X0) == 0
        actual, length = struct.unpack('<II', uc.mem_read(scratch + 32, 8))
        assert actual == expected and length == len(raw), (raw.hex(), actual, expected)
        for reg, value in ((UC_ARM64_REG_X0, obj), (UC_ARM64_REG_X1, actual), (UC_ARM64_REG_X2, scratch + 64), (UC_ARM64_REG_X3, scratch + 80), (UC_ARM64_REG_SP, stack), (UC_ARM64_REG_LR, 16777216)):
            uc.reg_write(reg, value)
        found.clear()
        uc.emu_start(1034664, 16777220, count=200000)
        assert len(found) == 1, ('Native missing glyph', hex(actual))
        idx = uf.mapping[actual]
        assert idx <= 65535
        assert found[0] == data + table + idx * 8, (hex(actual), idx, hex(found[0]))
        assert bytes(uc.mem_read(found[0], 2)) == bytes(uf.glyphs[idx][:2])
    hole = next((k for k in range(256, 65536) if k not in uf.mapping))
    found.clear()
    for reg, value in ((UC_ARM64_REG_X0, obj), (UC_ARM64_REG_X1, hole), (UC_ARM64_REG_X2, scratch + 64), (UC_ARM64_REG_X3, scratch + 80), (UC_ARM64_REG_SP, stack), (UC_ARM64_REG_LR, 16777216)):
        uc.reg_write(reg, value)
    uc.emu_start(1034664, 16777220, count=200000)
    assert not found and uc.reg_read(UC_ARM64_REG_X0) == 4294967295
    assert struct.unpack('<i', uc.mem_read(scratch + 64, 4))[0] == -2
    return {'native_decoded_and_range_resolved': len(keys), 'glyphs': len(uf.glyphs), 'ranges': struct.unpack_from('<H', blob, 2)[0], 'hole_negative_control': True, 'native_functions': ['0xfc854', '0xfc9a8 through 0xfcb74'], 'gpu_texture_path_executed': False}

def main():
    proof = json.loads((HERE / 'font_ready/proof.json').read_text('utf-8'))
    repertoire = ''.join((r['source'] for r in json.loads((HERE / 'reports/preserved_input_repertoire.json').read_text('utf-8'))))
    characters = set(proof['encoding']) | set(repertoire)
    result = {}
    for filename in ('msgfont.ffu', 'sysfont.ffu', 'utf_msgfont.ffu'):
        utf8 = filename.startswith('utf_')
        keys = []
        for char in sorted(characters):
            if utf8:
                raw = char.encode('utf-8')
                code = utf8key(char)
            else:
                raw = bytes.fromhex(proof['encoding'][char]) if char in proof['encoding'] else char.encode('cp932')
                code = int.from_bytes(raw, 'big')
            keys.append((raw, code))
        result[filename] = verify_blob((HERE / 'font_ready' / filename).read_bytes(), keys, utf8)
        print(filename, result[filename], flush=True)
    (HERE / 'reports/native_font_lookup_proof.json').write_text(json.dumps(result, indent=2) + '\n', 'utf-8')
if __name__ == '__main__':
    main()
