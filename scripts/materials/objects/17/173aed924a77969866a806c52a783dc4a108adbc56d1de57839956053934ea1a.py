"""Execute bounded original A64 text layout and encoding, without a game runtime."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X4, UC_ARM64_REG_X5, UC_ARM64_REG_X6, UC_ARM64_REG_X7, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_CPACR_EL1
WORK = Path(__file__).resolve().parent
REGS = [UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X4, UC_ARM64_REG_X5, UC_ARM64_REG_X6, UC_ARM64_REG_X7]

class NativeProbe:

    def __init__(self, native=None, unicode_table=None):
        self.native = native or (WORK / 'main.flat').read_bytes()
        self.machine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.machine.mem_map(0, 6291456)
        self.machine.mem_write(0, self.native)
        self.machine.mem_map(25382912, 4096)
        self.machine.mem_map(121872384, 4096)
        self.machine.reg_write(UC_ARM64_REG_CPACR_EL1, 3 << 20)
        self.state = 1843712 + 132096
        self.font = 3211264
        self.table = 3276800
        self.string = 4194304
        self.output = 4259840
        self.stack = 6225920
        self.stop = 6287360
        self.points = []
        self.stubs = Counter()
        table = unicode_table or (WORK / 'UNICODE_SJIS.bin').read_bytes()
        self.machine.mem_write(self.table, table)
        self.machine.mem_write(121873304, struct.pack('<QI', self.table, len(table)))
        self.machine.mem_write(25383832, struct.pack('<II', 1920, 1080))
        for address in (158016, 544208, 139856, 546368, 546976, 165424, 158064, 165648):
            self.machine.hook_add(UC_HOOK_CODE, self.stub, begin=address, end=address)
        self.call(157552, [], limit=5000000)

    def stub(self, machine, address, size, unused):
        self.stubs[hex(address)] += 1
        if address == 139856:
            pointer = machine.reg_read(UC_ARM64_REG_X1)
            raw = bytes(machine.mem_read(pointer, 2))
            n = 2 if 129 <= raw[0] <= 159 or 224 <= raw[0] <= 234 else 1
            raw = raw[:n]
            x = machine.reg_read(UC_ARM64_REG_X2) & 65535
            y = machine.reg_read(UC_ARM64_REG_X3) & 65535
            self.points.append({'code': raw.hex(), 'x': x, 'y': y})
        machine.reg_write(UC_ARM64_REG_X0, 1 if address == 158016 else 0)
        machine.reg_write(UC_ARM64_REG_PC, machine.reg_read(UC_ARM64_REG_LR))

    def call(self, address, values, limit=2000000):
        for reg, value in zip(REGS, values):
            self.machine.reg_write(reg, value)
        self.machine.reg_write(UC_ARM64_REG_SP, self.stack)
        self.machine.reg_write(UC_ARM64_REG_LR, self.stop)
        self.machine.emu_start(address, self.stop, count=limit)
        assert self.machine.reg_read(UC_ARM64_REG_PC) == self.stop, hex(address)
        return self.machine.reg_read(UC_ARM64_REG_X0)

    def encode(self, text):
        encoded = text.encode('utf-8') + b'\x00'
        assert len(encoded) < 65536
        self.machine.mem_write(self.string, encoded)
        self.machine.mem_write(self.output, b'\x00' * 65536)
        status = self.call(539888, [self.output, self.string], limit=100000000)
        data = bytes(self.machine.mem_read(self.output, 65536)).split(b'\x00', 1)[0]
        return (status, data)

    def layout(self, text, width=1840, height=384, cell=60, strict=True):
        self.machine.mem_write(self.state, b'\x00' * 192)
        self.machine.mem_write(self.state + 144, struct.pack('<H', 1024))
        self.machine.mem_write(self.font, b'\x00' * 88)
        self.machine.mem_write(self.font, struct.pack('<hh', 112 * cell, 64 * cell))
        self.call(157648, [self.state, self.font, width, height, 1024, 0])
        if strict:
            self.machine.mem_write(self.state + 179, b'\x01')
        metrics = bytes(self.machine.mem_read(self.state, 192))
        raw = text.encode('cp932') if isinstance(text, str) else text
        assert len(raw) < 65536
        self.machine.mem_write(self.string, raw + b'\x00\x00')
        self.points = []
        self.call(158752, [self.state, self.string, 0, 0, 0], limit=20000000)
        events = [struct.unpack('<II', self.machine.mem_read(1843712 + 10948 + i * 8, 8)) for i in range(8)]
        return {'cell': cell, 'width': width, 'height': height, 'font_width': metrics[164], 'font_height': metrics[165], 'tracking': struct.unpack_from('<b', metrics, 166)[0], 'leading': struct.unpack_from('<b', metrics, 167)[0], 'scale': struct.unpack_from('<ff', metrics, 156), 'points': list(self.points), 'wait_events': [v for v in events if v[0] != 255]}

def main():
    probe = NativeProbe()
    cases = {}
    for name, text, width, cell in [('normal_32_fullwidth', '漢' * 32, 1840, 60), ('fullscreen_33_fullwidth', '漢' * 33, 1864, 60), ('halfwidth_and_fullwidth', 'AA漢AA漢', 1840, 60), ('explicit_soft_newline', '漢漢\\n漢', 1840, 60), ('wait_control', '漢\\c漢\\c漢', 1840, 60), ('small_face', '漢漢A漢', 1000, 48)]:
        cases[name] = probe.layout(text, width=width, cell=cell)
    p = cases['normal_32_fullwidth']['points']
    assert len(p) == 32 and p[30]['x'] == 30 * 58 and (p[31]['x'] == 0) and (p[31]['y'] == 66)
    p = cases['fullscreen_33_fullwidth']['points']
    assert len(p) == 33 and p[31]['x'] == 31 * 58 and (p[32]['x'] == 0)
    p = cases['halfwidth_and_fullwidth']['points']
    assert [r['x'] for r in p] == [0, 28, 56, 114, 142, 170]
    assert [r['y'] for r in cases['explicit_soft_newline']['points']] == [0, 0, 66]
    assert cases['wait_control']['wait_events'] == [(1, 5), (2, 5)]
    status, encoded = probe.encode('天地日月，ｙ')
    assert status == 0 and encoded == '天地日月，ｙ'.encode('cp932')
    report = {'status': 'PASS', 'native_flat_sha256': hashlib.sha256(probe.native).hexdigest(), 'source_handlers': {'normal_rect': 'SCR INIT@0x194f -> opcode0x50/0x130b0 -> fields0x96/0x98', 'font_metrics': '0x267d0/0x807d0/0x80890', 'layout': '0x26c20', 'fullwidth_advance': '0x280d4..0x280f4', 'halfwidth_advance': '0x28354..0x28374', 'wait_anchor': '0x272d0..0x27340', 'unicode_conversion': '0x83cf0'}, 'cases': cases, 'stubs': dict(probe.stubs), 'stub_scope': 'allocation-state check, glyph submission/color/style and post-line alignment sinks; original parsing, metrics, step, line overflow and wait indices executed', 'runtime_tested': False}
    (WORK / 'native_layout_cpu_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'PASS', 'normal_fullwidth_advance': 58, 'halfwidth_advance': 28, 'line_pitch': 66, 'normal_fullwidth_limit': 31, 'wide_fullscreen_limit': 32, 'runtime_tested': False}, ensure_ascii=False))
if __name__ == '__main__':
    main()
