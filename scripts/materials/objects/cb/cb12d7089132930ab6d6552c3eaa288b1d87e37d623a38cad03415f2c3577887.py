"""Execute only the native frame-data initializer in a bounded CPU sandbox."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import struct
from pathlib import Path
import native_context as native
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_SP, UC_ARM64_REG_LR, UC_ARM64_REG_PC
HERE = Path(__file__).resolve().parent

def capture():
    machine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    machine.mem_map(0, 17825792)
    machine.mem_write(0, bytes(native.VIEW))
    machine.mem_map(33554432, 1048576)
    machine.reg_write(UC_ARM64_REG_SP, 34598912)
    machine.reg_write(UC_ARM64_REG_LR, 16777216)
    records = {}

    def hook(uc, address, size, user):
        if address == 16777216:
            uc.emu_stop()
        elif address == 2049712:
            dst = uc.reg_read(UC_ARM64_REG_X0)
            src = uc.reg_read(UC_ARM64_REG_X1)
            count = uc.reg_read(UC_ARM64_REG_X2)
            assert count == 132
            uc.mem_write(dst, bytes(uc.mem_read(src, count)))
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif address == 546528:
            idx = uc.reg_read(UC_ARM64_REG_X0)
            value = bytes(uc.mem_read(uc.reg_read(UC_ARM64_REG_X1), 132))
            records[idx] = {'record_hex': value.hex(), 'left': struct.unpack_from('<i', value, 0)[0], 'top': struct.unpack_from('<i', value, 4)[0], 'right': struct.unpack_from('<h', value, 8)[0], 'bottom': struct.unpack_from('<h', value, 10)[0], 'kind': struct.unpack_from('<H', value, 14)[0], 'reference_width': struct.unpack_from('<h', value, 20)[0], 'reference_height': struct.unpack_from('<h', value, 22)[0], 'resource': value[109:].split(b'\x00')[0].decode('ascii')}
            uc.reg_write(UC_ARM64_REG_X0, 0)
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif not (287696 <= address < 290832 or 528752 <= address < native.function(528752)[1]):
            raise AssertionError(('Unexpected native execution', hex(address)))
    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(287696, 16777220, count=10000)
    assert len(records) == 23
    return records
if __name__ == '__main__':
    result = capture()
    (HERE / 'reports/native_frame_definitions.json').write_text(json.dumps(result, indent=2) + '\n', 'utf-8')
    print(json.dumps({k: {p: v for p, v in r.items() if p != 'record_hex'} for k, r in result.items()}, indent=2))
