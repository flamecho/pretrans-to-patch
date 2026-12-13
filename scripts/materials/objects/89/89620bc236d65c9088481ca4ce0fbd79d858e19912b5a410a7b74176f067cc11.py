# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""用 unicorn 模拟执行 SLPM 里的解压函数（0x142c80 = type1, 0x142a20 = type2）

ELF 已打过补丁：$sp 基址的 sq/lq 改写成 sd/ld（栈存取成对，标量代码语义不变）。
"""
import struct
from unicorn import *
from unicorn.mips_const import *
ELF = __import__('os').environ.get('PRETRANS_PATH_E8F5F3316DCC', 'input/SLPM_an.bin')
IMG_BASE, IMG_OFF, IMG_SIZE = (1048576, 128, 902528)
SRC, DST, STK = (3145728, 4194304, 7340032)
RET = 8388352

class Decomp:

    def __init__(self):
        self.img = open(ELF, 'rb').read()
        self.mu = None

    def _setup(self, src, cap):
        mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS64 + UC_MODE_LITTLE_ENDIAN)
        mu.mem_map(IMG_BASE, 1048576)
        mu.mem_write(IMG_BASE, self.img[IMG_OFF:IMG_OFF + IMG_SIZE])
        mu.mem_map(2097152, 2097152)
        mu.mem_map(4194304, 3145728)
        mu.mem_map(7340032, 1048576)
        mu.mem_write(SRC, src)
        mu.reg_write(UC_MIPS_REG_SP, STK + 61440)
        mu.reg_write(UC_MIPS_REG_GP, 1982704)
        mu.reg_write(UC_MIPS_REG_RA, RET)
        mu.mem_write(RET, b'\x00' * 8)
        return mu

    def run(self, func, src, out_cap):
        mu = self._setup(src, out_cap)
        mu.reg_write(UC_MIPS_REG_A0, SRC)
        mu.reg_write(UC_MIPS_REG_A1, len(src))
        mu.reg_write(UC_MIPS_REG_A2, DST)
        mu.reg_write(UC_MIPS_REG_A3, out_cap)
        calls = []

        def on_code(uc, address, size, _):
            if address == RET:
                uc.emu_stop()
            elif address == 0:
                uc.emu_stop()
        mu.hook_add(UC_HOOK_CODE, on_code)
        try:
            mu.emu_start(func, RET, count=200000000)
        except UcError as e:
            return (None, 'ucerr:%s @pc=%08x' % (e, mu.reg_read(UC_MIPS_REG_PC)))
        out = bytes(mu.mem_read(DST, out_cap))
        return (out, 'ok')

def dec1(src, out_cap):
    return Decomp().run(1322112, src, out_cap)

def dec2(src, out_cap):
    return Decomp().run(1321504, src, out_cap)
