raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_59c29f18c4'), 'rb').read()
i = d.find('チャイム'.encode('cp932'))
lo = i - 120
hi = i + 20
print(d[lo:hi].hex())
print()
p = lo
while p < hi:
    if d[p] == 93:
        print(f'{p:#x}: 5d {d[p + 1]:02x} {d[p + 2]:02x}')
        p += 3
    elif d[p] == 91:
        print(f'{p:#x}: 5b {d[p + 1]:02x} {d[p + 2]:02x}')
        p += 3
    elif d[p] == 71:
        print(f'{p:#x}: 47 {d[p + 1]:02x} {d[p + 2]:02x}')
        p += 3
    elif d[p] == 32:
        L = d[p + 1]
        t = d[p + 2:p + 2 + L].decode('cp932', errors='replace')
        print(f'{p:#x}: 20 len={L} {t!r}')
        p += 2 + L
    elif d[p] == 35:
        print(f'{p:#x}: 23 {d[p + 1]:02x} {d[p + 2]:02x}')
        p += 3
    elif d[p] == 37:
        print(f'{p:#x}: 25 {d[p + 1]:02x} {d[p + 2]:02x}')
        p += 3
    else:
        print(f'{p:#x}: byte {d[p]:02x}')
        p += 1
