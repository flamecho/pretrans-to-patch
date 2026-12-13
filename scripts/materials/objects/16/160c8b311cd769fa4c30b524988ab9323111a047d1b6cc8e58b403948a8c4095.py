"""Exercise the original in-memory PNG reader with fenced allocations."""
import sys
from PIL import Image
from unicorn import UC_HOOK_CODE
from regression_native_vm import Harness, WORK, FILE_NAME, STACK, STOP, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
from project import digest, save

class PngHarness(Harness):

    def __init__(self, native):
        super().__init__(native, {}, skip_display_handlers=False)
        self.uc.hook_add(UC_HOOK_CODE, self.allocate_stub, begin=19928, end=19928)
        self.uc.hook_add(UC_HOOK_CODE, self.debug_callback, begin=516324, end=516324)

    def debug_callback(self, engine, address, size, user):
        self.calls['uninitialized_host_debug_callback'] += 1
        self.ret()

    def allocate_stub(self, engine, address, size, user):
        self.ret(self.allocate(engine.reg_read(UC_ARM_REG_R0)))

def main():
    asset = WORK / 'regression_original_assets/MASKLR.bin'
    if len(sys.argv) > 1:
        asset = WORK / sys.argv[1]
    raw = asset.read_bytes()
    h = PngHarness((WORK / 'original/main.flat').read_bytes())
    h.uc.mem_write(FILE_NAME, raw)
    info = FILE_NAME - 4096
    h.uc.reg_write(UC_ARM_REG_R0, FILE_NAME)
    h.uc.reg_write(UC_ARM_REG_R1, info)
    h.uc.reg_write(UC_ARM_REG_SP, STACK)
    h.uc.reg_write(UC_ARM_REG_LR, STOP)
    try:
        pc = 581012
        for phase in range(12):
            h.uc.emu_start(pc, STOP, count=100000000)
            pc = h.uc.reg_read(UC_ARM_REG_PC)
            if pc == STOP:
                break
            print('native PNG decode chunk', phase + 1, hex(pc), flush=True)
    except Exception:
        print('decoder probe stopped', hex(h.uc.reg_read(UC_ARM_REG_PC)), hex(h.uc.reg_read(UC_ARM_REG_LR)), dict(h.calls), flush=True)
        raise
    assert h.uc.reg_read(UC_ARM_REG_PC) == STOP, hex(h.uc.reg_read(UC_ARM_REG_PC))
    pointer = h.uc.reg_read(UC_ARM_REG_R0)
    for at, size in h.allocations:
        assert bytes(h.uc.mem_read(at - 32, 32)) == b'\xa5' * 32, (hex(at), size, 'before')
        assert bytes(h.uc.mem_read(at + size, 32)) == b'\xa5' * 32, (hex(at), size, 'after')
    import struct
    width, height, fmt = struct.unpack('<III', h.uc.mem_read(info, 12))
    channels = {6407: 3, 6408: 4}[fmt]
    pixels = bytes(h.uc.mem_read(pointer, width * height * channels))
    expected = Image.open(asset).convert('RGB' if channels == 3 else 'RGBA').tobytes()
    assert pixels == expected, (digest(pixels), digest(expected))
    result = {'input': str(asset), 'sha256': digest(raw), 'size': [width, height], 'format': hex(fmt), 'pixel_sha256': digest(pixels), 'fenced_allocations': len(h.allocations), 'all_guards_intact': True, 'native_decode_matches_independent_pillow': True, 'imports': dict(h.calls), 'runtime_tested': False}
    save(WORK / ('regression-png-' + asset.stem + '.json'), result)
    print(result, flush=True)
if __name__ == '__main__':
    main()
