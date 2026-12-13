"""Bounded execution of this build's actual name-conversion/whitelist code."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from unicorn import Uc, UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X30
from project_io import WORK, sha

class NativeNameConverter:

    def __init__(self):
        self.binary = (WORK / 'analysis/native/main.flat.bin').read_bytes()
        self.engine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.engine.mem_map(0, (len(self.binary) + 4095) // 4096 * 4096)
        self.engine.mem_write(0, self.binary)
        self.engine.mem_map(268435456, 65536)
        self.engine.mem_map(536870912, 131072)
        self.obj, self.view, self.source, self.stop = (268435456, 268439552, 268443648, 536997888)
        self.language, self.converted = (1, None)
        for address in (433024, 8313200, 8313536, 8313552, 8313040):
            self.engine.hook_add(UC_HOOK_CODE, self.service, begin=address, end=address)

    def cstring(self, address):
        data = bytes(self.engine.mem_read(address, 512))
        return data[:data.index(0)]

    def service(self, uc, address, size, unused):
        x0, x1, x2 = (uc.reg_read(reg) for reg in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2))
        result = 0
        if address == 433024:
            result = self.language
        elif address == 8313200:
            uc.mem_write(x0, bytes([x1 & 255]) * x2)
            result = x0
        elif address == 8313536:
            raw = self.cstring(x2).decode('utf-8').encode('utf-16-le') + b'\x00\x00'
            assert len(raw) <= x1 * 2
            uc.mem_write(x0, raw)
        elif address == 8313552:
            raw = bytes(uc.mem_read(x2, 128))
            end = next((i for i in range(0, len(raw), 2) if raw[i:i + 2] == b'\x00\x00'))
            text = raw[:end].decode('utf-16-le').encode('utf-8') + b'\x00'
            assert len(text) <= x1
            uc.mem_write(x0, text)
        elif address == 8313040:
            assert x0 == self.obj + 72
            self.converted = self.cstring(x1)
            result = x0
        uc.reg_write(UC_ARM64_REG_X0, result)
        uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_X30))

    def convert(self, text, language=1):
        assert isinstance(text, bytes) and b'\x00' not in text
        text.decode('utf-8')
        self.language, self.converted = (language, None)
        self.engine.mem_write(self.obj, bytes(4096))
        self.engine.mem_write(self.source, text + b'\x00')
        self.engine.mem_write(self.view, struct.pack('<QQ', self.source, len(text)))
        for register, value in ((UC_ARM64_REG_X0, self.obj), (UC_ARM64_REG_X1, self.view), (UC_ARM64_REG_SP, 536936448), (UC_ARM64_REG_X30, self.stop)):
            self.engine.reg_write(register, value)
        self.engine.emu_start(202800, self.stop, count=3000000)
        assert self.engine.reg_read(UC_ARM64_REG_PC) == self.stop
        result = bool(self.engine.reg_read(UC_ARM64_REG_X0))
        return (result, self.converted if result else text)

    def predicate(self, char):
        assert len(char) == 1 and ord(char) <= 65535
        self.engine.reg_write(UC_ARM64_REG_X0, ord(char))
        self.engine.reg_write(UC_ARM64_REG_X30, self.stop)
        self.engine.emu_start(442560, self.stop, count=100000)
        assert self.engine.reg_read(UC_ARM64_REG_PC) == self.stop
        return bool(self.engine.reg_read(UC_ARM64_REG_X0))

    def evidence(self):
        return {'converter_pc': '0x31830', 'converter_code_sha256': sha(self.binary[202800:203112]), 'predicate_pc': '0x6c0c0', 'predicate_code_sha256': sha(self.binary[442560:442632]), 'whitelist_offset': '0x8a6720', 'whitelist_entries': 6592, 'whitelist_sha256': sha(self.binary[9070368:9070368 + 6592 * 2]), 'unmodified_native_logic_executed': ['name iteration', 'Japanese whitelist', 'English ASCII range', 'replacement', 'return flag'], 'modeled_services_only': ['language getter', 'memset', 'UTF8/UTF16 conversion', 'std::string assignment'], 'game_or_gpu_initialized': False, 'runtime_tested': False}
