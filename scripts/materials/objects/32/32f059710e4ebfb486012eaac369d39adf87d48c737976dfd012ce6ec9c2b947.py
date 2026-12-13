raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
for e in (305, 464, 37, 181, 33, 502):
    dd = c.data(e)
    print(f'=== entry {e} len={len(dd)} ===')
    for o in range(0, len(dd), 16):
        r = dd[o:o + 16]
        print(f'{o:#06x}: ' + ' '.join((f'{b:02x}' for b in r)) + '  ' + ''.join((chr(b) if 32 <= b < 127 else '.' for b in r)))
    print()
