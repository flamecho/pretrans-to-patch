raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
dd = c.data(2001)
print('len', hex(len(dd)))
start = 7424
o = start
while o < len(dd):
    n = min(12, (len(dd) - o) // 2)
    vals = struct.unpack_from(f'<{n}H', dd, o)
    print(f'{o:#06x}: ' + ' '.join((f'{v:5d}' for v in vals)))
    o += n * 2
