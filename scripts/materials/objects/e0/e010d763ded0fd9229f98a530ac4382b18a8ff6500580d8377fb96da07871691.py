"""Bounded CPU-only calls of this game's KS parser and encoding functions."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
import re
import struct
import sys
from hyakki_intake import REPORT, WORK, save_json, sha256
from hyakki_native_analysis import CODE
sys.path.insert(0, str(WORK / 'python_deps'))
from unicorn import Uc, UcError, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2, UC_MIPS_REG_SP, UC_MIPS_REG_RA, UC_MIPS_REG_V0, UC_MIPS_REG_PC
ARGUMENTS = [UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2]

class NativeCPU:

    def __init__(self, image: bytes=CODE):
        self.uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        self.uc.mem_map(0, 16777216)
        self.uc.mem_write(0, bytes(image))
        self.uc.mem_map(33554432, 33554432)
        self.heap = 33554432
        self.end = 16773120
        self.stub_calls = {}
        self.uc.hook_add(UC_HOOK_CODE, lambda uc, a, s, data: uc.emu_stop(), begin=self.end, end=self.end)
        for address in (120296, 120380, 120476, 450836, 450888, 451072, 451164, 451220, 451272, 451340, 451376, 451704, 124616):
            self.uc.hook_add(UC_HOOK_CODE, self.stub, begin=address, end=address)

    def alloc(self, size: int, alignment=16) -> int:
        assert 0 <= size < 16777216, size
        pointer = self.heap + alignment - 1 & -alignment
        self.heap = pointer + max(size, 16)
        assert self.heap < 66060288
        self.uc.mem_write(pointer, b'\x00' * max(size, 16))
        return pointer

    def read_c(self, address: int, limit=131072) -> bytes:
        assert address > 0
        result = bytearray()
        while len(result) < limit:
            data = bytes(self.uc.mem_read(address + len(result), min(128, limit - len(result))))
            end = data.find(0)
            if end >= 0:
                return bytes(result) + data[:end]
            result.extend(data)
        raise ValueError('Unterminated native string')

    def word(self, address: int) -> int:
        return int.from_bytes(self.uc.mem_read(address, 4), 'little')

    def write_word(self, address: int, value: int):
        self.uc.mem_write(address, (value & 4294967295).to_bytes(4, 'little'))

    def stub(self, uc, address, size, data):
        self.stub_calls[hex(address)] = self.stub_calls.get(hex(address), 0) + 1
        a = [uc.reg_read(register) for register in ARGUMENTS]
        result = 0
        if address in (120296, 120380):
            result = self.alloc(a[1], max(16, a[2]) if address == 120380 else 16)
        elif address == 120476:
            pass
        elif address == 450836:
            uc.mem_write(a[0], bytes([a[1] & 255]) * a[2])
            result = a[0]
        elif address in (450888, 451220, 451376):
            x, y = (self.read_c(a[0]), self.read_c(a[1]))
            if address == 450888:
                x, y = (x.lower(), y.lower())
            if address == 451376:
                x, y = (x[:a[2]], y[:a[2]])
            result = (x > y) - (x < y)
        elif address in (451272, 451072):
            pointer = a[0] + (len(self.read_c(a[0])) if address == 451072 else 0)
            uc.mem_write(pointer, self.read_c(a[1]) + b'\x00')
            result = a[0]
        elif address == 451164:
            position = (self.read_c(a[0]) + b'\x00').find(bytes([a[1] & 255]))
            result = a[0] + position if position >= 0 else 0
        elif address == 451340:
            result = len(self.read_c(a[0]))
        elif address == 451704:
            position = self.read_c(a[0]).find(self.read_c(a[1]))
            result = a[0] + position if position >= 0 else 0
        elif address == 124616:
            text = self.read_c(a[0]).decode('ascii', errors='ignore').lstrip()
            match = re.match('[+-]?\\d+', text)
            result = int(match.group()) if match else 0
        uc.reg_write(UC_MIPS_REG_V0, result & 4294967295)
        uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))

    def call(self, address: int, *arguments: int, count=50000000) -> int:
        for register, value in zip(ARGUMENTS, arguments):
            self.uc.reg_write(register, value & 4294967295)
        self.uc.reg_write(UC_MIPS_REG_SP, 67104768)
        self.uc.reg_write(UC_MIPS_REG_RA, self.end)
        try:
            self.uc.emu_start(address, self.end + 4, count=count)
        except UcError as error:
            raise RuntimeError(f'Native CPU failed at {self.uc.reg_read(UC_MIPS_REG_PC):08x}: {error}') from error
        assert self.uc.reg_read(UC_MIPS_REG_PC) == self.end, (hex(address), 'instruction bound exceeded', hex(self.uc.reg_read(UC_MIPS_REG_PC)))
        return self.uc.reg_read(UC_MIPS_REG_V0)

    def parse(self, data: bytes) -> dict:
        obj = self.alloc(96)
        self.last_parse_object = obj
        self.call(137300, obj)
        cap = max(4096, len(data) // 8)
        self.write_word(obj, 1379584)
        self.write_word(obj + 4, int.from_bytes(CODE[1380248:1380252], 'little'))
        self.write_word(obj + 8, 1)
        self.write_word(obj + 12, 2)
        for pointer_offset, capacity_offset, stride in ((28, 32, 36), (40, 44, 36), (52, 56, 16), (64, 68, 12), (16, 20, 16)):
            self.write_word(obj + pointer_offset, self.alloc(cap * stride))
            self.write_word(obj + capacity_offset, cap)
        self.write_word(obj + 76, self.alloc(cap * 4))
        self.write_word(obj + 80, cap * 4)
        source = self.alloc(len(data) + 4)
        self.uc.mem_write(source, data + b'\x00')
        result = self.call(138276, obj, source, len(data))
        assert result == 1, ('Parser rejected', result)
        counters = [self.word(obj + offset) for offset in (36, 48, 60, 72, 84)]

        def node(pointer, depth=0):
            assert depth < 10
            record = struct.unpack('<9I', bytes(self.uc.mem_read(pointer, 36)))
            attributes = []
            for index in range(record[3]):
                values = struct.unpack('<4I', bytes(self.uc.mem_read(record[2] + index * 16, 16)))
                attributes.append({'kind': values[0], 'flags': values[1], 'value_hex': self.read_c(values[2]).hex(), 'numeric': values[3]})
            contents = []
            for index in range(record[5]):
                values = struct.unpack('<3I', bytes(self.uc.mem_read(record[4] + index * 12, 12)))
                assert bool(values[0]) != bool(values[1])
                if values[0]:
                    contents.append({'text_hex': self.read_c(values[0]).hex(), 'extra': values[2]})
                else:
                    contents.append({'command': node(values[1], depth + 1), 'extra': values[2]})
            return {'kind': record[0], 'name': self.read_c(record[1]).decode('ascii'), 'attributes': attributes, 'contents': contents, 'flags': record[6], 'command_ordinal': record[7]}
        commands = []
        for index in range(counters[0]):
            pointer = self.word(obj + 28) + index * 36
            commands.append(node(pointer))
        labels = []
        for index in range(self.word(obj + 24)):
            pointer = self.word(obj + 16) + index * 16
            values = struct.unpack('<4I', bytes(self.uc.mem_read(pointer, 16)))
            labels.append({'text': self.read_c(values[0]).decode('cp932'), 'command_index': (values[1] - self.word(obj + 28)) // 36, 'command_count': values[2], 'extra': values[3]})
        return {'counters': counters, 'labels': labels, 'commands': commands, 'stub_calls': self.stub_calls, 'parsed_sha256': sha256(data), 'native_parser': '0x21C24; native lexer and tree builder; allocator/libc stubs only'}

    def collect_message_calls(self, command_index=0):
        calls = []
        game = self.alloc(1507328)
        self.write_word(1376008, game)

        def append(uc, address, size, user_data):
            text = self.read_c(uc.reg_read(UC_MIPS_REG_A1))
            calls.append({'text_hex': text.hex(), 'text_cp932': text.decode('cp932'), 'size_selector': uc.reg_read(UC_MIPS_REG_A3)})
            uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
        hook = self.uc.hook_add(UC_HOOK_CODE, append, begin=293012, end=293012)
        command = self.word(self.last_parse_object + 28) + command_index * 36
        try:
            self.call(218496, game, command)
        finally:
            self.uc.hook_del(hook)
        return calls

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--file', default='prologue.ks')
    args = parser.parse_args()
    metadata = next((x for x in json.loads((REPORT / 'selected_members_by_id.json').read_text(encoding='utf-8')) if x['name'] == args.file))
    data = __import__('pathlib').Path(metadata['path']).read_bytes()
    result = NativeCPU().parse(data)
    save_json(REPORT / ('native_cpu_parse_' + args.file + '.json'), result)
    print(json.dumps({k: v for k, v in result.items() if k != 'commands'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
