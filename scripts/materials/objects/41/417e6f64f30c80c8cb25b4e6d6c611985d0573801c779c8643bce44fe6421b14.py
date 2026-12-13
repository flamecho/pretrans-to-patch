"""Dump full 0x40-byte term records for known anchors, look for a desc-index field."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
MANUAL = {1: 305, 2: 464, 17: 37, 22: 181, 48: 92, 210: 153, 224: 157, 268: 169, 277: 33, 279: 502, 282: 274, 381: 221, 386: 137}

def dump_table(binpath, base, count):
    c = CDAR(binpath)
    d = c.data(914 if base == 102336 else None)
    return (c, d)
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)
base = 102336
print('=== full record dump (termID known anchors) ===')
for tid in sorted(MANUAL):
    off = base + (tid - 1) * 64
    rec = d[off:off + 64]
    print(f'--- termID={tid}  descEntry={MANUAL[tid]}  @0x{off:x} ---')
    for r in range(0, 64, 16):
        chunk = rec[r:r + 16]
        hexs = ' '.join((f'{b:02x}' for b in chunk))
        asc = ''.join((chr(b) if 32 <= b < 127 else '.' for b in chunk))
        print(f'  {r:02x}: {hexs}  {asc}')
    hdr = struct.unpack('<I', rec[0:4])[0]
    print(f'  hdr={hdr:#x}')
    u16 = [struct.unpack('<H', rec[i:i + 2])[0] for i in range(0, 62, 2)]
    u32 = [struct.unpack('<I', rec[i:i + 4])[0] for i in range(0, 60, 4)]
    print(f'  u16: {u16}')
    print(f'  u32: {u32}')
