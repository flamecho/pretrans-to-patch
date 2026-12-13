raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)

def dec(b):
    try:
        return b.decode('cp932')
    except:
        return b.decode('cp932', 'replace')
t1 = []
brk = None
for r in range(500):
    off = 102336 + r * 64
    rec = d[off:off + 64]
    if len(rec) < 64:
        brk = ('len', r, off)
        break
    if struct.unpack('<I', rec[0:4])[0] != 16777216:
        brk = ('hdr', r, off, rec[:8].hex())
        break
    t1.append(dec(rec[4:24].split(b'\x00')[0]))
print('table1 count =', len(t1), 'break=', brk)
print('t1[280:300]:', t1[280:300])
print('t1[380:393]:', t1[380:393] if len(t1) > 380 else 'N/A')
print()
print('=== raw 0x20F70 - 0x21010 ===')
for o in range(135024, 135184, 16):
    r = d[o:o + 16]
    print(f'{o:#08x}: ' + ' '.join((f'{b:02x}' for b in r)) + '  ' + ''.join((chr(b) if 32 <= b < 127 else '.' for b in r)))
