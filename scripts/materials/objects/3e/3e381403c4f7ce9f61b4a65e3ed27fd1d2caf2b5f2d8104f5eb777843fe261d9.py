"""Emulate the shipped A32 dictionary accessors with ASLR and its ELF relocations."""
import argparse
import json
from pathlib import Path
import struct
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
from shini_dictionary import BUILD_ID, TABLE, END, apply_ips, string, u
BASE = 301989888
HEAP = 419430400
RETURN = HEAP + 65536
OUTPUT = HEAP + 73728
ENCODE_INPUT = HEAP + 81920
FLAGS = HEAP + 90112
NAME = HEAP + 98304
STACK = HEAP + 131072

class Native:

    def __init__(self, data):
        self.emu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.emu.mem_map(BASE, 79273984)
        self.emu.mem_map(HEAP, 262144)
        self.emu.mem_write(BASE, bytes(data))
        self.data = data
        for p, info in struct.iter_unpack('<II', data[372788:372788 + 52080]):
            if info == 23:
                self.put(BASE + p, BASE + u(data, p))
        self.name_got = BASE + 108080 + u(data, 108208)
        self.state_got = BASE + 108100 + u(data, 108212)
        self.put(self.name_got, NAME)
        self.put(NAME, NAME + 16)
        self.emu.mem_write(NAME + 16, b'NameTest\x00')
        self.put(self.state_got, FLAGS - 16)
        self.put(FLAGS - 16, FLAGS)
        self.hooks = []
        for addr in (350052, 367920, 367952, 367984, 368080):
            self.hooks.append(self.emu.hook_add(UC_HOOK_CODE, self.libc, begin=BASE + addr, end=BASE + addr))

    def put(self, address, value):
        self.emu.mem_write(address, struct.pack('<I', value))

    def get(self, address):
        return struct.unpack('<I', self.emu.mem_read(address, 4))[0]

    def cstring(self, address):
        assert address and address >= BASE
        out = bytearray()
        while len(out) < 2048:
            b = bytes(self.emu.mem_read(address + len(out), 1))
            if b == b'\x00':
                return bytes(out)
            out.extend(b)
        raise ValueError('Unterminated native output')

    def libc(self, uc, addr, size, _):
        op = addr - BASE
        r0 = uc.reg_read(UC_ARM_REG_R0)
        r1 = uc.reg_read(UC_ARM_REG_R1)
        r2 = uc.reg_read(UC_ARM_REG_R2)
        if op == 367984:
            assert r1 == 256
            uc.mem_write(r0, b'\x00' * r1)
        elif op in (350052, 367952):
            uc.mem_write(r0, self.cstring(r1) + b'\x00')
        elif op == 367920:
            uc.mem_write(r0, bytes(uc.mem_read(r1, r2)))
        elif op == 368080:
            fmt = self.cstring(r1)
            args = [r2, uc.reg_read(UC_ARM_REG_R3)]
            pieces = fmt.split(b'%s')
            out = pieces[0]
            for index, part in enumerate(pieces[1:]):
                pointer = args[index] if index < len(args) else self.get(uc.reg_read(UC_ARM_REG_SP) + 4 * (index - len(args)))
                out += self.cstring(pointer) + part
            uc.mem_write(r0, out + b'\x00')
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def call(self, entry, args, count=10000):
        for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3):
            self.emu.reg_write(reg, 0)
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            self.emu.reg_write(reg, value)
        self.emu.reg_write(UC_ARM_REG_SP, STACK)
        self.emu.reg_write(UC_ARM_REG_LR, RETURN)
        self.emu.mem_write(OUTPUT, b'\x00' * 4096)
        self.emu.emu_start(BASE + entry, RETURN, count=count)
        assert self.emu.reg_read(UC_ARM_REG_PC) == RETURN
        return (self.emu.reg_read(UC_ARM_REG_R0), self.cstring(OUTPUT))

def verify(work, ips=None):
    original = (work / 'main.flat').read_bytes()
    if ips is None:
        ips = (work / 'dictionary_candidate' / (BUILD_ID + '.ips')).read_bytes()
    patched = apply_ips(original, ips)
    info = json.loads((work / 'dictionary_candidate/dictionary_summary.json').read_text('utf-8'))
    a = Native(original)
    b = Native(patched)
    counts = {'native_display_cases': 0, 'native_puzzle_cases': 0, 'native_id_cases': 0, 'native_original_puzzle_label_cases': 0}
    display = info['display_translations']
    for index in range(100):
        row = TABLE + index * 12
        states = [0, 1, 2] if u(original, row + 8) else [0, 1]
        for state in states:
            a.put(FLAGS + index * 4, state)
            b.put(FLAGS + index * 4, state)
            for routine, field in ((108048, row), (108224, row + (8 if state == 2 else 4))):
                old = a.call(routine, [index, OUTPUT])
                new = b.call(routine, [index, OUTPUT])
                assert old[0] == new[0]
                if state == 0:
                    assert old == new
                else:
                    expected = display[str(field)].replace('%s', 'NameTest').encode('utf-8')
                    assert new == (1, expected), (index, state, hex(routine), new, expected)
                counts['native_display_cases'] += 1
    for routine, limit in ((108556, 40), (108576, 24)):
        for index in range(limit):
            assert a.call(routine, [index]) == b.call(routine, [index])
            counts['native_id_cases'] += 1
    for state in (0, 1):
        for inst in (a, b):
            inst.emu.mem_write(FLAGS, struct.pack('<I', state) * 100)
        for routine, limit in ((108440, 40), (108472, 24)):
            for index in range(limit):
                assert a.call(routine, [index, OUTPUT]) == b.call(routine, [index, OUTPUT]), (hex(routine), index, state)
                counts['native_original_puzzle_label_cases'] += 1
    for i in range(40):
        for j in range(24):
            old = a.call(108600, [i, j, OUTPUT])
            new = b.call(108600, [i, j, OUTPUT])
            assert old == new, (i, j, old, new)
            counts['native_puzzle_cases'] += 1
    (work / 'dictionary_candidate/native_verification.json').write_text(json.dumps(counts, indent=2) + '\n', encoding='utf-8')
    print('Native relocated dictionary and puzzle accessor tests PASS', counts, flush=True)
    return counts

def verify_unicode(work, table=None):
    native = (work / 'main.flat').read_bytes()
    machine = Native(native)
    if table is None:
        table = (work / 'font_candidate/UNICODE_SJIS').read_bytes()
    font = json.loads((work / 'font_candidate/font_summary.json').read_text('utf-8'))
    buffer = HEAP + 143360
    assert len(table) < 118784
    machine.emu.mem_write(buffer, table)
    machine.put(BASE + 79270444, buffer)
    machine.put(BASE + 79270448, len(table))
    for entry in font['extension']:
        char = entry['char']
        machine.emu.mem_write(ENCODE_INPUT, char.encode('utf-8') + b'\x00')
        status, out = machine.call(350768, [OUTPUT, ENCODE_INPUT], count=2000000)
        assert status == 0 and out == bytes.fromhex(entry['code']), (char, status, out)
    glossary = json.loads((work / 'dictionary_candidate/dictionary_summary.json').read_text('utf-8'))
    for original in glossary['display_translations'].values():
        text = original.replace('%s', 'NameTest')
        machine.emu.mem_write(ENCODE_INPUT, text.encode('utf-8') + b'\x00')
        status, out = machine.call(350768, [OUTPUT, ENCODE_INPUT], count=20000000)
        assert status == 0 and out, (status, text, out.hex())
    counts = {'native_unicode_extension_checks': len(font['extension']), 'native_glossary_encoding_checks': len(glossary['display_translations'])}
    print('Native UTF-8 converter tests PASS', counts, flush=True)
    return counts
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    args = p.parse_args()
    verify(args.work)
    verify_unicode(args.work)
