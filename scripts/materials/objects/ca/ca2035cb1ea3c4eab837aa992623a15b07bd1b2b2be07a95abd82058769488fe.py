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
res = []
for r in range(900):
    off = 143420 if r == 0 else base + (r - 1) * 64
    if off + 64 > len(d):
        break
    rec = d[off:off + 64]
    term = dec(rec[4:24].split(b'\x00')[0])
    res.append((r, term))
nonempty = [(r, t) for r, t in res if t]
print('slots scanned', len(res), 'nonempty', len(nonempty))
print('max slot', max((r for r, t in nonempty)))
print()
for r, t in res:
    if r % 1 == 0:
        print(f'{r:4d} {t}')
