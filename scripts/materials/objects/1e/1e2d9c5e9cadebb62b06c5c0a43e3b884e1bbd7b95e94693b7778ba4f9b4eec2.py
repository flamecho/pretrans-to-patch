raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('upd_romfs/DATA_PK.BIN')
d = c.data(1302)
print('PK e1302 len', hex(len(d)))

def dec(b):
    try:
        return b.decode('cp932')
    except:
        return b.decode('cp932', 'replace')
base = 143484
for o in range(base - 256, base + 288, 16):
    r = d[o:o + 16]
    print(f'{o:#08x}: ' + ' '.join((f'{b:02x}' for b in r)) + '  ' + ''.join((chr(b) if 32 <= b < 127 else '.' for b in r)))
print()
for k in (-1, 0, 1, 2):
    off = base + k * 64
    rec = d[off:off + 64]
    print(f"tid? off {off:#x}: hdr={struct.unpack_from('<I', rec, 0)[0]:#x} term={dec(rec[4:24].split(b'\x00')[0])!r}")
