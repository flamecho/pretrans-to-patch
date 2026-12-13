raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
for e in (1228, 1229):
    dd = c.data(e)
    print(f'=== entry {e} len={len(dd)} ===')
    for o in range(0, len(dd), 16):
        r = dd[o:o + 16]
        print(f'{o:#06x}: ' + ' '.join((f'{b:02x}' for b in r)))
    ins = walk_safe(dd)
    print('  instrs:')
    for o, op, v, t in ins:
        if t is not None:
            print(f"    @{o:#x} op={op:#x} TEXT {t.rstrip(chr(0).encode()).decode('cp932', 'replace')!r}")
        else:
            print(f'    @{o:#x} op={op:#x} v={v:#x}')
    print()
