raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
print('count =', c.count)
for e in (2241,):
    dd = c.data(e)
    print(f'entry {e} len={len(dd)} ({len(dd) / 1000000.0:.1f}MB)')
    for off in (511214803, 555292562, 48067956, 227523949):
        if off + 64 > len(dd):
            print(f' off {off} OOB')
            continue
        print(f'--- around {off} (0x{off:x}) ---')
        for o in range(off - 16, off + 48, 16):
            r = dd[o:o + 16]
            print(f'   {o:#x}: ' + ' '.join((f'{b:02x}' for b in r)))
