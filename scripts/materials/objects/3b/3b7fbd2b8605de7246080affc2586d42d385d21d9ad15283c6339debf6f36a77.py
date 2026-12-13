"""Isolated SCR2 CPU execution; resource/video operations are explicitly stubbed.

This is not a game/emulator launch. Native operand readers, script caching,
calls/returns, labels, assignments and dispatcher execute from the verified NSO.
"""
import struct
import zipfile
from collections import Counter
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
from project import *
from verify_refresh import read_lsd, read_scr, read_ips, text_decode
ENGINE = 1682124
SCRIPTS = 1801440
STACK = 100663296
STOP = 101711872
FILE_NAME = 102760448
HEAP = 50331648
REGS = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]

class Harness:

    def __init__(self, native, members, skip_display_handlers=True):
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.uc.mem_map(0, 117440512)
        self.uc.mem_write(0, native)
        self.uc.reg_write(UC_ARM_REG_C1_C0_2, 15 << 20)
        self.uc.reg_write(UC_ARM_REG_FPEXC, 1073741824)
        self.native = native
        self.members = members
        self.allocations = []
        self.next_heap = HEAP
        self.events = []
        self.calls = Counter()
        self.handlers = {struct.unpack_from('<I', native, 877168 + op * 8)[0]: op for op in range(350)}
        for start, end in [(686800, 690271), (471632, 471632), (484948, 484948), (489148, 489148), (79676, 79676), (5536, 5536), (624568, 624568), (STOP, STOP), (56132, 56132), (669268, 669268)]:
            self.uc.hook_add(UC_HOOK_CODE, self.hook, begin=start, end=end)
        for address, op in self.handlers.items() if skip_display_handlers else []:
            if op not in (26, 30, 31, 33, 34, 35, 37, 38, 39, 40, 41, 42, 90, 253):
                self.uc.hook_add(UC_HOOK_CODE, self.skip_handler, begin=address, end=address)

    def u32(self, at):
        return struct.unpack('<I', self.uc.mem_read(at, 4))[0]

    def put32(self, at, value):
        self.uc.mem_write(at, struct.pack('<I', value & 4294967295))

    def cstring(self, at, maximum=16384):
        return bytes(self.uc.mem_read(at, maximum)).split(b'\x00', 1)[0]

    def ret(self, value=0):
        self.uc.reg_write(UC_ARM_REG_R0, value & 4294967295)
        self.uc.reg_write(UC_ARM_REG_PC, self.uc.reg_read(UC_ARM_REG_LR))

    def allocate(self, size):
        assert 0 <= size <= 67108864, hex(size)
        at = self.next_heap + 4095 & ~4095
        self.next_heap = at + size + 4096
        assert self.next_heap < STACK - 1048576
        self.uc.mem_write(at - 32, b'\xa5' * 32)
        self.uc.mem_write(at + size, b'\xa5' * 32)
        self.allocations.append((at, size))
        return at

    def call(self, address, *args):
        for reg, val in zip(REGS, args):
            self.uc.reg_write(reg, val)
        self.uc.reg_write(UC_ARM_REG_SP, STACK)
        self.uc.reg_write(UC_ARM_REG_LR, STOP)
        self.uc.emu_start(address, STOP, count=3000000)
        assert self.uc.reg_read(UC_ARM_REG_PC) == STOP, hex(self.uc.reg_read(UC_ARM_REG_PC))
        return self.uc.reg_read(UC_ARM_REG_R0)

    def skip_handler(self, engine, address, size, user):
        script = self.u32(ENGINE + 68)
        base, off = (self.u32(script), self.u32(script + 8))
        length = engine.mem_read(base + off + 2, 1)[0]
        self.put32(script + 12, off + length)
        self.ret()

    def hook(self, engine, address, size, user):
        self.calls[hex(address)] += 1
        r0, r1, r2, r3 = [engine.reg_read(r) for r in REGS]
        if address == STOP:
            engine.emu_stop()
        elif address == 471632:
            message = self.cstring(r1)
            raise AssertionError(('native error', message, hex(engine.reg_read(UC_ARM_REG_LR))))
        elif address == 484948:
            name = self.cstring(r0).decode('ascii').replace('\\', '/').split('/')[-1].split('.')[0].upper()
            assert name in self.members, name
            raw = self.members[name]
            dest = self.allocate(len(raw))
            engine.mem_write(dest, raw)
            self.put32(r1, dest)
            engine.mem_write(r2, struct.pack('<Q', len(raw)))
            self.events.append({'load': name})
            self.ret()
        elif address == 79676:
            script = self.u32(ENGINE + 68)
            self.events.append({'dialogue': self.cstring(r1).hex(), 'script': self.cstring(script + 16).decode('ascii'), 'offset': self.u32(script + 8)})
            self.put32(ENGINE + 60, 1)
            self.ret()
        elif address in (489148, 624568, 56132, 690256):
            self.ret()
        elif address == 5536:
            self.ret(1)
        elif address in (669268, 686880):
            self.ret(self.allocate(r0))
        elif address == 686864:
            self.ret()
        elif address == 686896:
            self.ret(len(self.cstring(r0)))
        elif address == 686832:
            engine.mem_write(r0, self.cstring(r1) + b'\x00')
            self.ret(r0)
        elif address == 686816:
            engine.mem_write(r0 + len(self.cstring(r0)), self.cstring(r1) + b'\x00')
            self.ret(r0)
        elif address in (686960, 687072):
            a, b = (self.cstring(r0), self.cstring(r1)) if address == 686960 else (bytes(engine.mem_read(r0, r2)), bytes(engine.mem_read(r1, r2)))
            self.ret((a > b) - (a < b))
        elif address in (686912, 687040):
            engine.mem_write(r0, bytes(engine.mem_read(r1, r2)))
            self.ret(r0)
        elif address in (686848, 686928, 687104):
            engine.mem_write(r0, b'\x00' * r1)
            self.ret(r0)
        elif address == 687056:
            engine.mem_write(r0, bytes([r2 & 255]) * r1)
            self.ret(r0)
        elif address == 686976:
            self.ret(0)
        elif address == 688752:
            self.ret(r0 - 32 if 97 <= r0 <= 122 else r0)
        else:
            raise AssertionError(('unexpected import', hex(address), hex(engine.reg_read(UC_ARM_REG_LR))))

def main():
    native = (WORK / 'original/main.flat').read_bytes()
    members = {p.stem: p.read_bytes() for p in (WORK / 'original/scripts').glob('*.bin')}
    with zipfile.ZipFile(load(WORK / 'build-release.json')['candidate']) as archive:
        names = archive.namelist()
        _, patched = read_lsd(archive.read(next((n for n in names if n.endswith('/SCRDATA.BIN')))), archive.read(next((n for n in names if n.endswith('/SCRDATA.ARC')))))
        altered = bytearray(native)
        for offset, raw in read_ips(archive.read(next((n for n in names if n.endswith('.ips'))))).items():
            altered[offset:offset + len(raw)] = raw
    results = {}
    for stage, code, scripts in [('original', native, members), ('candidate', bytes(altered), patched)]:
        h = Harness(code, scripts)
        h.uc.mem_write(FILE_NAME, b'COM001.SCR\x00')
        assert h.call(118684, FILE_NAME)
        script = h.u32(ENGINE + 68)
        h.call(52628, script, 16)
        for _ in range(100):
            h.uc.mem_write(ENGINE + 48, b'\x00')
            h.call(122820, h.u32(ENGINE + 68))
            if len([e for e in h.events if 'dialogue' in e]) >= 6:
                break
        for at, size in h.allocations:
            assert bytes(h.uc.mem_read(at - 32, 32)) == b'\xa5' * 32
            assert bytes(h.uc.mem_read(at + size, 32)) == b'\xa5' * 32
        results[stage] = {'events': h.events, 'native_sha256': digest(code), 'guarded_allocations': len(h.allocations)}
        print(stage, results[stage], flush=True)
    save(WORK / 'regression-native-vm.json', results)
if __name__ == '__main__':
    main()
