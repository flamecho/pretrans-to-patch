raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('upd_romfs/DATA_PK.BIN')
d = c.data(1302)

def dec(b):
    try:
        return b.decode('cp932')
    except:
        return b.decode('cp932', 'replace')
base = 143484
n = 0
terms = []
for r in range(1200):
    off = base + (r - 1) * 64 if r >= 1 else 143420
    if off + 64 > len(d):
        break
    rec = d[off:off + 64]
    hdr = struct.unpack_from('<I', rec, 0)[0]
    term = dec(rec[4:24].split(b'\x00')[0])
    if r >= 1 and hdr != 16777216:
        print(f'  tid {r}: hdr break {hdr:#x} term={term!r}')
        break
    if term:
        terms.append((r, term))
    n += 1
print('PK term slots =', n, 'with term =', len(terms))
print('last 10:', terms[-10:])
