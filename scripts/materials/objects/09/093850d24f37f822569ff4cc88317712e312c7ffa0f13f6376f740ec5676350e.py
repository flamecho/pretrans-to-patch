"""完整解析 table1 的 393 槽位并打印。"""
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
slots = []
empty = 0
for r in range(400):
    off = 102336 + r * 64
    if off + 64 > len(d):
        break
    rec = d[off:off + 64]
    hdr = struct.unpack('<I', rec[0:4])[0]
    term = dec(rec[4:24].split(b'\x00')[0]) if hdr == 16777216 else ''
    slots.append((r + 1, hdr, term))
    if hdr != 16777216:
        empty += 1
print('total slots =', len(slots), 'non-header =', empty)
for tid, hdr, term in slots:
    if hdr != 16777216:
        print(f'  {tid:3d} [HDR {hdr:#010x}]')
    else:
        print(f'  {tid:3d} {term}')
