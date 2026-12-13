# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Recover compiled string arrays in Unity 6.3 NSO (IL2CPP metadata 39)."""
from array import array
from pathlib import Path
import json
import re
import struct
import sys

def literals(metadata):
    h = struct.unpack_from('<11I', metadata)
    assert h[0] == 4205910959 and h[1] == 39
    off, size, count, start, length, entries = h[2:8]
    assert size == count * 4 and count == entries + 1
    offsets = struct.unpack_from(f'<{count}I', metadata, off)
    assert offsets[0] == 0 and offsets[-1] == length
    assert all((a <= b for a, b in zip(offsets, offsets[1:])))
    return [metadata[start + a:start + b].decode('utf-8') for a, b in zip(offsets, offsets[1:])]

def memory_image(nso):
    import lz4.block
    assert nso[:4] == b'NSO0'
    flags, = struct.unpack_from('<I', nso, 12)
    out = bytearray()
    for i, at in enumerate((16, 32, 48)):
        fileoff, mem, size = struct.unpack_from('<III', nso, at)
        compressed, = struct.unpack_from('<I', nso, 96 + i * 4)
        part = nso[fileoff:fileoff + (compressed if flags & 1 << i else size)]
        if flags & 1 << i:
            part = lz4.block.decompress(part, uncompressed_size=size)
        assert len(part) == size
        if len(out) < mem:
            out.extend(bytes(mem - len(out)))
        out[mem:mem + size] = part
    return out

def extract_arrays(mem, texts, start=25165824, end=41943040):
    words = array('I')
    words.frombytes(mem[start:end])
    regs = {}
    arrays = []
    current = None

    def put(addr, value, pc):
        if isinstance(addr, tuple) and addr[0] == 'arr' and isinstance(value, tuple) and (value[0] == 'str'):
            n, off = addr[1:]
            idx = (off - 32) // 8
            if off >= 32 and (off - 32) % 8 == 0:
                if idx in arrays[n]['values']:
                    assert arrays[n]['values'][idx] == value[1], (hex(pc), idx)
                arrays[n]['values'][idx] = value[1]

    def plus(value, offset):
        if isinstance(value, int):
            return value + offset
        if isinstance(value, tuple) and value[0] == 'arr':
            return (value[0], value[1], value[2] + offset)
        return None

    def load(addr):
        if isinstance(addr, int) and 0 <= addr <= len(mem) - 8:
            value = struct.unpack_from('<Q', mem, addr)[0]
            if value & 18446744073172680705 == 2684354561:
                idx = (value & 536870911) >> 1
                if idx < len(texts):
                    return ('str', idx)
            return value
        return None
    for i, w in enumerate(words):
        pc = start + i * 4
        rd, rn = (w & 31, w >> 5 & 31)
        if w & 2667577344 == 2415919104:
            imm = (w >> 5 & 524287) * 4 + (w >> 29 & 3)
            if imm & 1 << 20:
                imm -= 1 << 21
            regs[rd] = (pc & ~4095) + (imm << 12)
        elif w & 2130706432 == 285212672:
            imm = w >> 10 & 4095
            if w & 1 << 22:
                imm <<= 12
            regs[rd] = plus(regs.get(rn), imm)
        elif w & 2139095040 == 1384120320:
            regs[rd] = (w >> 5 & 65535) << (w >> 21 & 3) * 16
        elif w & 2139095040 == 1920991232:
            shift = (w >> 21 & 3) * 16
            old = regs.get(rd)
            regs[rd] = old & ~(65535 << shift) | (w >> 5 & 65535) << shift if isinstance(old, int) else None
        elif w & 2145452000 == 704644064:
            rm = w >> 16 & 31
            regs[rd] = 0 if rm == 31 else regs.get(rm)
        elif w & 4290772992 == 4181721088:
            regs[rd] = load(plus(regs.get(rn), (w >> 10 & 4095) * 8))
        elif w & 4290772992 == 4177526784:
            put(plus(regs.get(rn), (w >> 10 & 4095) * 8), regs.get(rd), pc)
        elif w & 4292873216 == 4160752640:
            imm = w >> 12 & 511
            if imm & 256:
                imm -= 512
            addr = plus(regs.get(rn), imm)
            put(addr, regs.get(rd), pc)
            regs[rn] = addr
        elif w & 4227858432 == 2483027968:
            imm = w & 67108863
            if imm & 1 << 25:
                imm -= 1 << 26
            target = pc + imm * 4
            size = regs.get(1)
            for reg in range(19):
                regs.pop(reg, None)
            if target == 5635920 and isinstance(size, int) and (1 <= size <= 1000000):
                current = len(arrays)
                arrays.append({'pc': pc, 'size': size, 'values': {}})
                regs[0] = ('arr', current, 0)
        elif w & 4294966303 == 3596550144:
            regs.clear()
    return arrays

def main():
    root = Path(sys.argv[1])
    strings = literals((root / 'global-metadata.dat').read_bytes())
    mem = memory_image((root / 'main').read_bytes())
    arrays = extract_arrays(mem, strings)
    (root / 'native_array_summary.json').write_text(json.dumps([{'pc': a['pc'], 'size': a['size'], 'filled': len(a['values']), 'head': [strings[v] for i, v in sorted(a['values'].items())[:8]]} for a in arrays if a['values']], ensure_ascii=False, indent=2), encoding='utf-8')
    (root / 'native_all_arrays.json').write_text(json.dumps([{'pc': a['pc'], 'size': a['size'], 'filled': len(a['values']), 'values': {str(i): strings[v] for i, v in a['values'].items()}} for a in arrays if a['values']], ensure_ascii=False), encoding='utf-8')
    candidates = []
    for a in arrays:
        vals = a['values']
        keys = [(i, strings[v]) for i, v in vals.items() if re.fullmatch('(?:EV\\d+_\\d+|\\d{2}_\\d{4,}|[A-Z]+\\d*[_-][0-9_]+)', strings[v])]
        if len(keys) > 1 and a['size'] % 3 == 0:
            a['text_values'] = {str(i): strings[v] for i, v in vals.items()}
            candidates.append(a)
            print(hex(a['pc']), 'length', a['size'], 'filled', len(vals), 'keys', len(keys), 'sample', keys[:2])
    (root / 'native_string_arrays.json').write_text(json.dumps(candidates, ensure_ascii=False, indent=2), encoding='utf-8')
    print('all arrays', len(arrays), 'candidate tables', len(candidates))
if __name__ == '__main__':
    main()
