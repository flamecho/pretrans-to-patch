"""A64 ADR/ADRP immediate references without disassembling whole images."""
import _ptp_source_config_f05956ef6e as _ptp_config
import struct

def signed(v, n):
    return v - (1 << n) if v & 1 << n - 1 else v

def refs(data, text_size):
    words = struct.unpack_from('<%dI' % (text_size // 4), data)
    out = {}
    for i, w in enumerate(words):
        kind = w & 2667577344
        if kind not in (268435456, 2415919104):
            continue
        imm = signed((w >> 5 & 524287) << 2 | w >> 29 & 3, 21)
        if kind == 268435456:
            out[i * 4] = i * 4 + imm
            continue
        page = (i * 4 & ~4095) + (imm << 12)
        rd = w & 31
        for j in range(i + 1, min(i + 9, len(words))):
            n = words[j]
            if n & 4286578688 == 2432696320 and n >> 5 & 31 == rd:
                value = page + ((n >> 10 & 4095) << (12 if n & 1 << 22 else 0))
                out[j * 4] = value
            if n & 31 == rd and n & 520093696 not in (335544320, 469762048):
                break
    return out
if __name__ == '__main__':
    from pathlib import Path
    import argparse
    import re
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    p = argparse.ArgumentParser()
    p.add_argument('game')
    p.add_argument('needles', nargs='+')
    p.add_argument('--context', type=int, default=0)
    a = p.parse_args()
    work = Path(__file__).resolve().parents[1] / (_ptp_config.value('input_055b68daf6') + a.game)
    b = (work / 'main.flat').read_bytes()
    nso = (work / 'main').read_bytes()
    sz = struct.unpack_from('<I', nso, 24)[0]
    x = refs(b, sz)
    c = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for needle in a.needles:
        if needle.startswith('0x'):
            matches = [int(needle, 16)]
        else:
            matches = [m.start() for m in re.finditer(re.escape(needle.encode()), b)]
        for target in matches[:30]:
            begin = b.rfind(b'\x00', max(target - 100, 0), target) + 1
            if needle.startswith('0x'):
                begin = target
            calls = [k for k, v in x.items() if begin <= v <= target]
            print(needle, 'at', hex(target), 'base', hex(begin), repr(b[begin:b.find(b'\x00', target)][:120]), 'refs', [hex(z) for z in calls])
            if a.context:
                for addr in calls:
                    for ins in c.disasm(b[max(0, addr - 24):addr + a.context], max(0, addr - 24)):
                        print(hex(ins.address), ins.mnemonic, ins.op_str)
