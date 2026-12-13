"""Isolated five-level outline-alpha proposal for this Garnet PSP executable.

Only patches the tiny palette-constructor span in an isolated CPU instance.
No EBOOT file, game image, installation or formal patch is written here.
"""
from pathlib import Path
import hashlib
import struct
from native_font_check import Native, W
from garnet_font import palette_from_pair
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import *
ADDRESS = 142762904
FILE_OFFSET = ADDRESS - 142622720 + 84

def smooth_palette(pair):
    pal = palette_from_pair(pair)
    alpha = pal[4][3]
    ramp = (alpha >> 2, alpha >> 1, alpha - (alpha >> 2), alpha)
    for i, a in enumerate(ramp, 1):
        pal[i] = pal[i][:3] + (a,)
    return pal

def r(rs, rt, rd, shift, fn):
    return rs << 21 | rt << 16 | rd << 11 | shift << 6 | fn

def sb(rt, offset):
    return 40 << 26 | 2 << 21 | rt << 16 | offset

def native_patch():
    elf = (W / 'EBOOT.elf').read_bytes()
    old = elf[FILE_OFFSET:FILE_OFFSET + 64]
    assert len(old) == 64
    original_words = list(struct.unpack('<16I', old))
    assert original_words[0] == 1006766371
    assert original_words[1] == sb(14, 14031)
    assert original_words[14] >> 26 == 3 and original_words[15] == sb(0, 14019)
    words = [1006766371, r(0, 14, 3, 2, 2), sb(3, 14023), r(0, 14, 3, 1, 2), sb(3, 14027), r(0, 14, 3, 2, 2), r(14, 3, 3, 0, 35), sb(3, 14031), sb(0, 14016), sb(0, 14017), sb(0, 14018), 0, 0, 0, original_words[14], original_words[15]]
    new = struct.pack('<16I', *words)
    return (old, new)

class NativeSmooth(Native):

    def __init__(self, font_bytes):
        super().__init__(font_bytes)
        old, new = native_patch()
        assert bytes(self.uc.mem_read(ADDRESS, len(old))) == old
        self.uc.mem_write(ADDRESS, new)

    def check_palettes(self):
        u = self.uc
        u.mem_write(153046464, struct.pack('<I', 154140672))
        copies = []

        def service(uc, address, size, user):
            if address == 142679304:
                dst, src, count = [uc.reg_read(i) for i in (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2)]
                assert count == 64
                uc.mem_write(dst, bytes(uc.mem_read(src, count)))
                copies.append(dst)
                uc.reg_write(UC_MIPS_REG_V0, dst)
                uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
            elif address == 143629424:
                uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
        hook = u.hook_add(UC_HOOK_CODE, service)
        u.emu_start(142762528, 142763020, count=150000)
        assert u.reg_read(UC_MIPS_REG_PC) == 142763020
        u.hook_del(hook)
        assert len(copies) == 16 and len(set(copies)) == 16
        elf = (W / 'EBOOT.elf').read_bytes()
        observed = []
        for i in range(16):
            pair = elf[1062088 + i * 8:1062096 + i * 8]
            old = palette_from_pair(pair)
            wanted = smooth_palette(pair)
            raw = bytes(u.mem_read(154140672 + (769 + i) * 256, 64))
            actual = [tuple(raw[n:n + 4]) for n in range(0, 64, 4)]
            assert actual == wanted, i
            assert [p[:3] for p in actual] == [p[:3] for p in old]
            assert actual[0] == old[0] and actual[4:] == old[4:]
            observed.append([p[3] for p in actual])
        return dict(native_palette_variants_verified=16, observed_alpha=observed, RGB_channels_unchanged=True, transparent_and_fill_entries_unchanged=True, code_patch_in_isolated_CPU_only=True)

def describe_patch():
    old, new = native_patch()
    return dict(address=hex(ADDRESS), file_offset=hex(FILE_OFFSET), length=len(old), expected_original=old.hex(), replacement=new.hex(), source_elf_sha256=hashlib.sha256((W / 'EBOOT.elf').read_bytes()).hexdigest(), original_white_palette_alpha=[0, 0, 63, 255, 255], proposed_white_palette_alpha=[0, 63, 127, 192, 255], source_file_modified=False, formal_patch_built=False, runtime_tested=False)
if __name__ == '__main__':
    import json
    from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
    font = (W / 'font_original.uf').read_bytes()
    proposal = NativeSmooth(font)
    result = proposal.check_palettes()
    result['patch'] = describe_patch()
    _, code = native_patch()
    cs = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    result['decoded_instructions'] = [f'{i.address:08x}: {i.mnemonic} {i.op_str}' for i in cs.disasm(code, ADDRESS)]
    assert len(result['decoded_instructions']) == 16
    (W / 'smooth_palette_native_proof_v7.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
