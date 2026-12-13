raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)

def hexrow(off, n=16):
    r = d[off:off + n]
    return f'{off:#08x}: ' + ' '.join((f'{b:02x}' for b in r)) + '  ' + ''.join((chr(b) if 32 <= b < 127 else '.' for b in r))
print('=== 0x1D9C0 - 0x1DC00 ===')
for o in range(121280, 121856, 16):
    print(hexrow(o))
print()
print('=== u16 array candidates in 0x1D9C0-0x1F200 ===')
import collections
for base in range(121280, 121856, 2):
    vals = struct.unpack_from('<20H', d, base)
    if all((v < 420 for v in vals)) and max(vals) > 20:
        print(f'base {base:#x}: {vals}')
