"""Execute this build's original archive registration and Unicode-table load.

Only libc, allocation, the OS file interface and unrelated image/font object
construction are sinks. No game, emulator front end, GPU or console is launched.
"""
from collections import Counter, deque
import hashlib
import json
from pathlib import Path
import struct
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X4, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_CPACR_EL1
WORK = Path(__file__).resolve().parent

def sha(data):
    return hashlib.sha256(data).hexdigest()

class LoaderProbe:

    def __init__(self, native, files):
        self.files = files
        self.machine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.machine.mem_map(0, 83886080)
        self.machine.mem_write(0, native)
        self.machine.reg_write(UC_ARM64_REG_CPACR_EL1, 3 << 20)
        self.machine.mem_map(121872384, 4096)
        self.heap = 16777216
        self.handles = {}
        self.calls = Counter()
        self.opened = []
        self.trace = deque(maxlen=18)
        self.machine.hook_add(UC_HOOK_CODE, lambda m, a, s, u: self.trace.append(a))
        self.sinks = {18240, 583632, 583616, 583584, 583568, 583600, 583648, 583664, 583712, 583776, 583808, 584688, 583824, 583856, 585856, 174576, 526080, 372032}
        for addr in self.sinks:
            self.machine.hook_add(UC_HOOK_CODE, self.sink, begin=addr, end=addr)

    def cstring(self, addr):
        result = bytearray()
        for offset in range(65536):
            char = self.machine.mem_read(addr + offset, 1)[0]
            if not char:
                return bytes(result)
            result.append(char)
        raise AssertionError('Unterminated C string')

    def sink(self, m, addr, size, unused):
        regs = [m.reg_read(r) for r in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X4)]
        x0, x1, x2, x3, x4 = regs
        self.calls[hex(addr)] += 1
        result = 0
        if addr in (18240, 583632):
            result = self.heap
            self.heap += x0 + 255 & ~255
            assert self.heap < 81788928
        elif addr == 583648:
            result = len(self.cstring(x0))
        elif addr == 585856:
            result = x0 - 32 if 97 <= x0 <= 122 else x0
        elif addr in (583584, 583568):
            dest = x0 + (len(self.cstring(x0)) if addr == 583568 else 0)
            m.mem_write(dest, self.cstring(x1) + b'\x00')
            result = x0
        elif addr == 583600:
            m.mem_write(x0, bytes([x1 & 255]) * x2)
            result = x0
        elif addr == 583664:
            m.mem_write(x0, bytes(m.mem_read(x1, x2)))
            result = x0
        elif addr in (583712, 583776):
            if addr == 583776:
                a, b = (bytes(m.mem_read(x0, x2)), bytes(m.mem_read(x1, x2)))
            else:
                a, b = (self.cstring(x0), self.cstring(x1))
            result = (a > b) - (a < b)
        elif addr == 583808:
            path = self.cstring(x1).decode('ascii')
            self.opened.append(path)
            key = path.removeprefix('rom:/').casefold()
            if key not in self.files:
                result = 1
            else:
                handle = len(self.handles) + 1
                self.handles[handle] = self.files[key]
                m.mem_write(x0, struct.pack('<Q', handle))
        elif addr == 584688:
            m.mem_write(x0, struct.pack('<Q', len(self.handles[x1])))
        elif addr == 583824:
            data = self.handles[x1][x2:x2 + x4]
            assert len(data) == x4
            m.mem_write(x3, data)
            m.mem_write(x0, struct.pack('<Q', len(data)))
        elif addr == 372032:
            raise AssertionError(('native_loader_diagnostic', hex(addr), self.cstring(x1), self.opened))
        m.reg_write(UC_ARM64_REG_X0, result & (1 << 64) - 1)
        m.reg_write(UC_ARM64_REG_PC, m.reg_read(UC_ARM64_REG_LR))

    def run(self):
        m = self.machine
        m.reg_write(UC_ARM64_REG_SP, 82837504)
        m.reg_write(UC_ARM64_REG_LR, 83820544)
        try:
            m.emu_start(525712, 83820544, count=20000000)
        except Exception as error:
            raise AssertionError({'pc': hex(m.reg_read(UC_ARM64_REG_PC)), 'opened': self.opened, 'sinks': dict(self.calls), 'trace': [hex(a) for a in self.trace]}) from error
        assert m.reg_read(UC_ARM64_REG_PC) == 83820544
        assert m.reg_read(UC_ARM64_REG_X0) == 0
        ptr, size = struct.unpack('<QQ', m.mem_read(121873304, 16))
        assert ptr and size
        return bytes(m.mem_read(ptr, size))

def check(native, index, archive, expected):
    probe = LoaderProbe(native, {'fontdata.bin': index, 'fontdata.arc': archive})
    actual = probe.run()
    assert actual == expected
    assert not any(('unicode' in p.lower() for p in probe.opened))
    return {'loaded_bytes': len(actual), 'loaded_sha256': sha(actual), 'actual_os_open_paths': probe.opened, 'stubs': dict(probe.calls)}

def main():
    native = (WORK / 'native_ready/main.patched.flat').read_bytes()
    original = check(native, (WORK / 'resources/FONTDATA.BIN').read_bytes(), (WORK / 'resources/FONTDATA.ARC').read_bytes(), (WORK / 'UNICODE_SJIS.bin').read_bytes())
    final = check(native, (WORK / 'payload_ready/FONTDATA.BIN').read_bytes(), (WORK / 'payload_ready/FONTDATA.ARC').read_bytes(), (WORK / 'fonts_ready/UNICODE_SJIS').read_bytes())
    assert final['loaded_sha256'] != original['loaded_sha256']
    report = {'status': 'PASS', 'native_flat_sha256': sha(native), 'entry_function': '0x80590', 'original_functions_executed': ['0x5f330 archive registration/index offsets', '0x5df40 path adapter', '0x5d800 resource dispatcher', '0x5e130 archive search/member reader', '0x678d0 path split', '0x67460 uppercase'], 'original': original, 'final': final, 'mapping': 'data/unicode_sjis.dat -> uppercase basename UNICODE_SJIS in registered FONTDATA (ALL extension)', 'limits': 'OS I/O is an in-memory whitelist; libc/allocation and unrelated font object/PNG construction are sinks; this is not a startup/GPU/hardware test.', 'runtime_tested': False}
    (WORK / 'native_loader_cpu_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'PASS', 'original_bytes': original['loaded_bytes'], 'final_bytes': final['loaded_bytes'], 'mapping': report['mapping'], 'runtime_tested': False}, ensure_ascii=False))
if __name__ == '__main__':
    main()
