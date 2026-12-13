"""Bounded CPU execution of this PC build's actual glyph append consumer.

Executes only 0x421280/0x420D50 from the authenticated user-supplied PE.
No executable is launched and no Windows/game services are modeled as success.
"""
import hashlib
import struct
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UcError
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EAX
STACK = 50331648
TEXT = 51380224
STOP = 52428800
CONSUMER = 4330112

class NativeConsumer:

    def __init__(self, executable):
        self.sha256 = hashlib.sha256(executable).hexdigest()
        pe = pefile.PE(data=executable)
        assert pe.FILE_HEADER.Machine == 332
        assert pe.OPTIONAL_HEADER.ImageBase == 4194304
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        size = pe.OPTIONAL_HEADER.SizeOfImage + 4095 & ~4095
        self.uc.mem_map(4194304, size)
        self.uc.mem_write(4194304, pe.get_memory_mapped_image())
        self.uc.mem_map(STACK, 65536)
        self.uc.mem_map(TEXT, 65536)
        self.uc.mem_map(STOP, 4096)
        self.uc.mem_write(STOP, b'\xcc')
        self.uc.hook_add(UC_HOOK_CODE, self.guard)

    def guard(self, uc, address, size, user_data):
        if address == STOP:
            uc.emu_stop()
        elif not (4330112 <= address < 4330856 or 4328784 <= address < 4329040):
            raise RuntimeError(f'Unexpected native service or branch: 0x{address:X}')

    def put32(self, address, value):
        self.uc.mem_write(address, struct.pack('<I', value))

    def get32(self, address):
        return struct.unpack('<I', self.uc.mem_read(address, 4))[0]

    def render(self, raw):
        assert b'\x00' not in raw and len(raw) < 61440
        self.uc.mem_write(TEXT, raw + b'\x00' * 32)
        for address, value in ((12321264, 0), (12321176, 0), (12321296, 0), (9539440, 24), (9441156, 0), (9781404, 0), (4624244, 0), (12320884, len(raw))):
            self.put32(address, value)
        position = 0
        steps = []
        row = 0
        while position < len(raw):
            if raw[position] == 10:
                position += 1
                row += 1
                self.put32(9781404, 0)
                self.put32(9441156, row * 32)
                continue
            before = self.get32(12321264)
            stack_pointer = STACK + 32768
            self.uc.mem_write(stack_pointer, struct.pack('<5I', STOP, TEXT, position, 0, 1))
            self.uc.reg_write(UC_X86_REG_ESP, stack_pointer)
            try:
                self.uc.emu_start(CONSUMER, STOP, count=10000)
            except UcError as error:
                raise RuntimeError(f'Native fixture failed at byte {position}: {error}') from error
            after = self.uc.reg_read(UC_X86_REG_EAX)
            assert after > position
            count = self.get32(12321264)
            for index in range(before, count):
                address = 9786440 + index * 32
                glyph = bytes(self.uc.mem_read(address + 28, 3)).split(b'\x00', 1)[0]
                steps.append({'byte_offset': position, 'next_offset': after, 'glyph': glyph.hex(), 'row': row, 'x': self.get32(address), 'y': self.get32(address + 4)})
            position = after
        return {'source_bytes': len(raw), 'consumed_bytes': position, 'glyphs': steps, 'native_exe_sha256': self.sha256, 'game_launched': False, 'runtime_tested': False}
