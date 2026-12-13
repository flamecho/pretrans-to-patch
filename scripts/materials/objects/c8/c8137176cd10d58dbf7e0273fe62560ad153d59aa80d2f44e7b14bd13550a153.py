raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
for fn in ('Bgm.dat', 'Senbd.dat', 'Senhd.dat', 'Voice.dat'):
    p = '/d/_Trans/tmp10/pfsout/bgm/' + fn
    b = open(p, 'rb').read()
    print(f'=== {fn}: {len(b)}B')
    print('  head 64B:', b[:64].hex())
    print('  ascii:', ''.join((chr(x) if 32 <= x < 127 else '.' for x in b[:48])))
