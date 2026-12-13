raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re
d = open('iso/SYSDIR/BOOT.BIN', 'rb').read()
BASE = 142622720
SEGOFF = 84
TARGETS = {1587332: '..\\het\\%02d%04d', 1587368: '..\\het\\CHR', 1587356: '..\\het\\DIC', 1587396: '..\\het\\FLT', 1613168: '..\\het\\HP', 1521556: '..\\alfont.bin', 1639572: 'CDAR'}

def find_xref(va):
    lo = va & 65535
    hi = va >> 16 & 65535
    variants = [(hi, lo)]
    if lo >= 32768:
        variants.append((hi + 1 & 65535, lo - 65536 & 65535))
    else:
        variants.append((hi - 1 & 65535, lo + 65536 & 65535))
    out = []
    for hi2, lo2 in variants:
        pat = struct.pack('<H', hi2)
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
                    if w2 >> 21 & 31 == rt and w2 & 65535 == lo2:
                        out.append((o, o2, hi2, lo2))
                        break
    return out
for off, nm in TARGETS.items():
    va = BASE + (off - SEGOFF)
    x = find_xref(va)
    print('%-18s va %08x  count %d  %s' % (nm, va, len(x), [hex(a) for a, b, h, l in x[:8]]))
