raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)

def hexrow(off, n=16):
    r = d[off:off + n]
    return f'{off:#08x}: ' + ' '.join((f'{b:02x}' for b in r)) + '  ' + ''.join((chr(b) if 32 <= b < 127 else '.' for b in r))
print('=== raw 0x1F1F0 - 0x1F340 ===')
for o in range(127472, 127808, 16):
    print(hexrow(o))
print()
print('=== raw 0x1F250 - 0x1F2A0 ===')
for o in range(127568, 127648, 16):
    print(hexrow(o))
print()
print('=== raw 0x21500 - 0x21560 (end of dense part) ===')
for o in range(136448, 136544, 16):
    print(hexrow(o))
