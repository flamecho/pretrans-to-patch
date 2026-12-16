"""Bounded CPU execution of this PC build's actual glyph append consumer.

Executes only 0x421280/0x420D50 from the authenticated user-supplied PE.
No executable is launched and no Windows/game services are modeled as success.
"""
import hashlib
import struct

import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UcError
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EAX

STACK = 0x03000000
TEXT = 0x03100000
STOP = 0x03200000
CONSUMER = 0x421280


class NativeConsumer:
    def __init__(self, executable):
        self.sha256 = hashlib.sha256(executable).hexdigest()
        pe = pefile.PE(data=executable)
        assert pe.FILE_HEADER.Machine == 0x14C
        assert pe.OPTIONAL_HEADER.ImageBase == 0x400000
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
        self.uc.mem_map(0x400000, size)
        self.uc.mem_write(0x400000, pe.get_memory_mapped_image())
        self.uc.mem_map(STACK, 0x10000)
        self.uc.mem_map(TEXT, 0x10000)
        self.uc.mem_map(STOP, 0x1000)
        self.uc.mem_write(STOP, b"\xcc")
        self.uc.hook_add(UC_HOOK_CODE, self.guard)

    def guard(self, uc, address, size, user_data):
        if address == STOP:
            uc.emu_stop()
        elif not (0x421280 <= address < 0x421568 or 0x420D50 <= address < 0x420E50):
            raise RuntimeError(f"Unexpected native service or branch: 0x{address:X}")

    def put32(self, address, value):
        self.uc.mem_write(address, struct.pack("<I", value))

    def get32(self, address):
        return struct.unpack("<I", self.uc.mem_read(address, 4))[0]

    def render(self, raw):
        assert b"\0" not in raw and len(raw) < 0xF000
        self.uc.mem_write(TEXT, raw + b"\0" * 32)
        for address, value in ((0xBC01F0, 0), (0xBC0198, 0), (0xBC0210, 0),
                               (0x918F70, 24), (0x900F84, 0), (0x95409C, 0),
                               (0x468F74, 0), (0xBC0074, len(raw))):
            self.put32(address, value)
        position = 0
        steps = []
        row = 0
        while position < len(raw):
            if raw[position] == 10:
                position += 1
                row += 1
                self.put32(0x95409C, 0)
                self.put32(0x900F84, row * 32)
                continue
            before = self.get32(0xBC01F0)
            stack_pointer = STACK + 0x8000
            self.uc.mem_write(stack_pointer, struct.pack("<5I", STOP, TEXT, position, 0, 1))
            self.uc.reg_write(UC_X86_REG_ESP, stack_pointer)
            try:
                self.uc.emu_start(CONSUMER, STOP, count=10000)
            except UcError as error:
                raise RuntimeError(f"Native fixture failed at byte {position}: {error}") from error
            after = self.uc.reg_read(UC_X86_REG_EAX)
            assert after > position
            count = self.get32(0xBC01F0)
            for index in range(before, count):
                address = 0x955448 + index * 32
                glyph = bytes(self.uc.mem_read(address + 28, 3)).split(b"\0", 1)[0]
                steps.append({"byte_offset": position, "next_offset": after,
                              "glyph": glyph.hex(), "row": row,
                              "x": self.get32(address), "y": self.get32(address + 4)})
            position = after
        return {"source_bytes": len(raw), "consumed_bytes": position,
                "glyphs": steps, "native_exe_sha256": self.sha256,
                "game_launched": False, "runtime_tested": False}
