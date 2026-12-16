"""Recover compiled string arrays in Unity 6.3 NSO (IL2CPP metadata 39)."""
from array import array
from pathlib import Path
import json
import re
import struct
import sys


def literals(metadata):
    h = struct.unpack_from('<11I', metadata)
    assert h[0] == 0xFAB11BAF and h[1] == 39
    off, size, count, start, length, entries = h[2:8]
    assert size == count * 4 and count == entries + 1
    offsets = struct.unpack_from(f'<{count}I', metadata, off)
    assert offsets[0] == 0 and offsets[-1] == length
    assert all(a <= b for a, b in zip(offsets, offsets[1:]))
    return [metadata[start+a:start+b].decode('utf-8') for a, b in zip(offsets, offsets[1:])]


def memory_image(nso):
    import lz4.block
    assert nso[:4] == b'NSO0'
    flags, = struct.unpack_from('<I', nso, 0xC)
    out = bytearray()
    for i, at in enumerate((0x10, 0x20, 0x30)):
        fileoff, mem, size = struct.unpack_from('<III', nso, at)
        compressed, = struct.unpack_from('<I', nso, 0x60 + i*4)
        part = nso[fileoff:fileoff + (compressed if flags & (1 << i) else size)]
        if flags & (1 << i):
            part = lz4.block.decompress(part, uncompressed_size=size)
        assert len(part) == size
        if len(out) < mem:
            out.extend(bytes(mem - len(out)))
        out[mem:mem+size] = part
    return out


def extract_arrays(mem, texts, start=0x1800000, end=0x2800000):
    words = array('I')
    words.frombytes(mem[start:end])
    regs = {}
    arrays = []
    current = None

    def put(addr, value, pc):
        if isinstance(addr, tuple) and addr[0] == 'arr' and isinstance(value, tuple) and value[0] == 'str':
            n, off = addr[1:]
            idx = (off - 0x20) // 8
            if off >= 0x20 and (off - 0x20) % 8 == 0:
                if idx in arrays[n]['values']:
                    assert arrays[n]['values'][idx] == value[1], (hex(pc), idx)
                arrays[n]['values'][idx] = value[1]

    def plus(value, offset):
        if isinstance(value, int):
            return value + offset
        if isinstance(value, tuple) and value[0] == 'arr':
            return value[0], value[1], value[2] + offset
        return None

    def load(addr):
        if isinstance(addr, int) and 0 <= addr <= len(mem) - 8:
            value = struct.unpack_from('<Q', mem, addr)[0]
            if value & 0xFFFFFFFFE0000001 == 0xA0000001:
                idx = (value & 0x1FFFFFFF) >> 1
                if idx < len(texts):
                    return 'str', idx
            return value
        return None

    for i, w in enumerate(words):
        pc = start + i * 4
        rd, rn = w & 31, (w >> 5) & 31
        if w & 0x9F000000 == 0x90000000:  # ADRP
            imm = ((w >> 5) & 0x7FFFF) * 4 + ((w >> 29) & 3)
            if imm & (1 << 20):
                imm -= 1 << 21
            regs[rd] = (pc & ~4095) + (imm << 12)
        elif w & 0x7F000000 == 0x11000000:  # ADD immediate
            imm = (w >> 10) & 4095
            if w & (1 << 22):
                imm <<= 12
            regs[rd] = plus(regs.get(rn), imm)
        elif w & 0x7F800000 == 0x52800000:  # MOVZ
            regs[rd] = ((w >> 5) & 0xFFFF) << (((w >> 21) & 3) * 16)
        elif w & 0x7F800000 == 0x72800000:  # MOVK
            shift = ((w >> 21) & 3) * 16
            old = regs.get(rd)
            regs[rd] = ((old & ~(0xFFFF << shift)) | (((w >> 5) & 0xFFFF) << shift)) if isinstance(old, int) else None
        elif w & 0x7FE0FFE0 == 0x2A0003E0:  # MOV register
            rm = (w >> 16) & 31
            regs[rd] = 0 if rm == 31 else regs.get(rm)
        elif w & 0xFFC00000 == 0xF9400000:  # LDR X unsigned
            regs[rd] = load(plus(regs.get(rn), ((w >> 10) & 4095) * 8))
        elif w & 0xFFC00000 == 0xF9000000:  # STR X unsigned
            put(plus(regs.get(rn), ((w >> 10) & 4095) * 8), regs.get(rd), pc)
        elif w & 0xFFE00C00 == 0xF8000C00:  # STR X preindexed
            imm = (w >> 12) & 511
            if imm & 256:
                imm -= 512
            addr = plus(regs.get(rn), imm)
            put(addr, regs.get(rd), pc)
            regs[rn] = addr
        elif w & 0xFC000000 == 0x94000000:  # BL
            imm = w & 0x3FFFFFF
            if imm & (1 << 25):
                imm -= 1 << 26
            target = pc + imm*4
            size = regs.get(1)
            for reg in range(19):
                regs.pop(reg, None)
            if target == 0x55FF50 and isinstance(size, int) and 1 <= size <= 1_000_000:
                current = len(arrays)
                arrays.append({'pc': pc, 'size': size, 'values': {}})
                regs[0] = 'arr', current, 0
        elif w & 0xFFFFFC1F == 0xD65F0000:  # RET
            regs.clear()
    return arrays


def main():
    root = Path(sys.argv[1])
    strings = literals((root/'global-metadata.dat').read_bytes())
    mem = memory_image((root/'main').read_bytes())
    arrays = extract_arrays(mem, strings)
    (root/'native_array_summary.json').write_text(json.dumps([{'pc':a['pc'],'size':a['size'],'filled':len(a['values']),'head': [strings[v] for i,v in sorted(a['values'].items())[:8]]} for a in arrays if a['values']],ensure_ascii=False,indent=2),encoding='utf-8')
    (root/'native_all_arrays.json').write_text(json.dumps([{'pc':a['pc'],'size':a['size'],'filled':len(a['values']),'values':{str(i):strings[v] for i,v in a['values'].items()}} for a in arrays if a['values']],ensure_ascii=False),encoding='utf-8')
    candidates = []
    for a in arrays:
        vals = a['values']
        keys = [(i, strings[v]) for i, v in vals.items() if re.fullmatch(r'(?:EV\d+_\d+|\d{2}_\d{4,}|[A-Z]+\d*[_-][0-9_]+)', strings[v])]
        if len(keys) > 1 and a['size'] % 3 == 0:
            a['text_values'] = {str(i): strings[v] for i, v in vals.items()}
            candidates.append(a)
            print(hex(a['pc']), 'length', a['size'], 'filled', len(vals), 'keys', len(keys), 'sample', keys[:2])
    (root/'native_string_arrays.json').write_text(json.dumps(candidates,ensure_ascii=False,indent=2),encoding='utf-8')
    print('all arrays',len(arrays),'candidate tables',len(candidates))


if __name__ == '__main__':
    main()
