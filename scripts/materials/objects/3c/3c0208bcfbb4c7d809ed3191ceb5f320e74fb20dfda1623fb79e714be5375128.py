raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re
d = open('iso/SYSDIR/BOOT.BIN', 'rb').read()
TARGETS = {1587248: '..\\het\\%02d%04d', 1587284: '..\\het\\CHR', 1587272: '..\\het\\DIC', 1587312: '..\\het\\FLT', 1613084: '..\\het\\HP', 1521472: '..\\alfont.bin', 1639488: 'CDAR'}

def find_xref(va):
    hi = va >> 16 & 65535
    lo = va & 65535
    out = []
    pat = struct.pack('<H', hi)
    for m in re.finditer(re.escape(pat), d):
        o = m.start() - 2
        if o < 0 or o + 4 > len(d):
            continue
        w = struct.unpack_from('<I', d, o)[0]
        if w >> 26 != 15:
            continue
        rt = w >> 16 & 31
        for k in range(1, 9):
            o2 = o + 4 * k
            if o2 + 4 > len(d):
                break
            w2 = struct.unpack_from('<I', d, o2)[0]
            op = w2 >> 26
            if op in (9, 13):
                rs = w2 >> 21 & 31
                if rs == rt and w2 & 65535 == lo:
                    out.append((o, o2))
                    break
    return out
for va, nm in TARGETS.items():
    x = find_xref(va)
    print(nm, hex(va), 'count', len(x), [hex(a) for a, b in x[:8]])
