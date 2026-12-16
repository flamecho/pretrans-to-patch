"""Bounded execution of this build's actual name-conversion/whitelist code."""
import struct

from unicorn import Uc, UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM
from unicorn.arm64_const import (
    UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1,
    UC_ARM64_REG_X2, UC_ARM64_REG_X30,
)

from project_io import WORK, sha


class NativeNameConverter:
    def __init__(self):
        self.binary = (WORK / "analysis/native/main.flat.bin").read_bytes()
        self.engine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.engine.mem_map(0, (len(self.binary) + 4095) // 4096 * 4096)
        self.engine.mem_write(0, self.binary)
        self.engine.mem_map(0x10000000, 0x10000)
        self.engine.mem_map(0x20000000, 0x20000)
        self.obj, self.view, self.source, self.stop = 0x10000000, 0x10001000, 0x10002000, 0x2001f000
        self.language, self.converted = 1, None
        for address in (0x69b80, 0x7ed970, 0x7edac0, 0x7edad0, 0x7ed8d0):
            self.engine.hook_add(UC_HOOK_CODE, self.service, begin=address, end=address)

    def cstring(self, address):
        data = bytes(self.engine.mem_read(address, 512))
        return data[:data.index(0)]

    def service(self, uc, address, size, unused):
        x0, x1, x2 = (uc.reg_read(reg) for reg in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2))
        result = 0
        if address == 0x69b80:
            result = self.language
        elif address == 0x7ed970:
            uc.mem_write(x0, bytes([x1 & 255]) * x2)
            result = x0
        elif address == 0x7edac0:
            raw = self.cstring(x2).decode("utf-8").encode("utf-16-le") + b"\0\0"
            assert len(raw) <= x1 * 2
            uc.mem_write(x0, raw)
        elif address == 0x7edad0:
            raw = bytes(uc.mem_read(x2, 128))
            end = next(i for i in range(0, len(raw), 2) if raw[i:i + 2] == b"\0\0")
            text = raw[:end].decode("utf-16-le").encode("utf-8") + b"\0"
            assert len(text) <= x1
            uc.mem_write(x0, text)
        elif address == 0x7ed8d0:
            assert x0 == self.obj + 0x48
            self.converted = self.cstring(x1)
            result = x0
        uc.reg_write(UC_ARM64_REG_X0, result)
        uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_X30))

    def convert(self, text, language=1):
        assert isinstance(text, bytes) and b"\0" not in text
        text.decode("utf-8")
        self.language, self.converted = language, None
        self.engine.mem_write(self.obj, bytes(0x1000))
        self.engine.mem_write(self.source, text + b"\0")
        self.engine.mem_write(self.view, struct.pack("<QQ", self.source, len(text)))
        for register, value in ((UC_ARM64_REG_X0, self.obj), (UC_ARM64_REG_X1, self.view),
                                (UC_ARM64_REG_SP, 0x20010000), (UC_ARM64_REG_X30, self.stop)):
            self.engine.reg_write(register, value)
        self.engine.emu_start(0x31830, self.stop, count=3000000)
        assert self.engine.reg_read(UC_ARM64_REG_PC) == self.stop
        result = bool(self.engine.reg_read(UC_ARM64_REG_X0))
        return result, self.converted if result else text

    def predicate(self, char):
        assert len(char) == 1 and ord(char) <= 0xffff
        self.engine.reg_write(UC_ARM64_REG_X0, ord(char))
        self.engine.reg_write(UC_ARM64_REG_X30, self.stop)
        self.engine.emu_start(0x6c0c0, self.stop, count=100000)
        assert self.engine.reg_read(UC_ARM64_REG_PC) == self.stop
        return bool(self.engine.reg_read(UC_ARM64_REG_X0))

    def evidence(self):
        return {"converter_pc": "0x31830", "converter_code_sha256": sha(self.binary[0x31830:0x31968]),
                "predicate_pc": "0x6c0c0", "predicate_code_sha256": sha(self.binary[0x6c0c0:0x6c108]),
                "whitelist_offset": "0x8a6720", "whitelist_entries": 6592,
                "whitelist_sha256": sha(self.binary[0x8a6720:0x8a6720 + 6592 * 2]),
                "unmodified_native_logic_executed": ["name iteration", "Japanese whitelist", "English ASCII range", "replacement", "return flag"],
                "modeled_services_only": ["language getter", "memset", "UTF8/UTF16 conversion", "std::string assignment"],
                "game_or_gpu_initialized": False, "runtime_tested": False}
