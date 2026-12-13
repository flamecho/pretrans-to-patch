raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_7401b58806'), 'rb').read()
i = d.find('勝てます'.encode('cp932'))
lo = max(0, i - 100)
hi = i + 40
p = lo
while p < hi:
    b = d[p]
    if b == 93:
        print(f'{p:#x} 5d {d[p + 1]:02x}{d[p + 2]:02x}')
        p += 3
    elif b == 91:
        print(f'{p:#x} 5b {d[p + 1]:02x}{d[p + 2]:02x}')
        p += 3
    elif b == 71:
        print(f'{p:#x} 47 {d[p + 1]:02x}{d[p + 2]:02x}')
        p += 3
    elif b == 32:
        L = d[p + 1]
        t = d[p + 2:p + 2 + L].decode('cp932', errors='replace')
        print(f'{p:#x} 20 [{t!r}]')
        p += 2 + L
    elif b == 35:
        print(f'{p:#x} 23 {d[p + 1]:02x}{d[p + 2]:02x}')
        p += 3
    elif b == 37:
        print(f'{p:#x} 25 {d[p + 1]:02x}{d[p + 2]:02x}')
        p += 3
    else:
        print(f'{p:#x} {b:02x}')
        p += 1
