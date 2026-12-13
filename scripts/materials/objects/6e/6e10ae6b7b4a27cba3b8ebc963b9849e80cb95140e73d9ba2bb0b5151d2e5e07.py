raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_6785789750'), 'rb').read()
i = d.find('キシャアアア'.encode('cp932'))
print('キシャアアア @', hex(i))
lo = max(0, i - 140)
hi = i + 30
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
    elif b == 68 or b == 64 or b == 92:
        print(f'{p:#x} {b:02x} {d[p + 1]:02x}{d[p + 2]:02x}')
        p += 3
    else:
        print(f'{p:#x} {b:02x}')
        p += 1
s = open(_ptp_config.value('input_18b4f15951'), encoding='utf-8-sig').read()
import re
for m in re.finditer('おい、', s):
    print('OUT:', repr(s[m.start():m.start() + 30]))
