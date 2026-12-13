raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_7680ae3f7b'))
import haruka_extract as hx
d = open(_ptp_config.value('input_edb2cee697'), 'rb').read()
i = d.find('ずぶ濡れ'.encode('cp932'))
print('ずぶ濡れ @', hex(i))
lo = max(0, i - 120)
hi = i + 20
an = hx.load_addrnames(_ptp_config.value('input_8db49dabab'))
vm = hx.load_varmap(_ptp_config.value('input_338677d334'))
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
print('an[24]=', repr(an[24]))
j = d.find('おい、'.encode('cp932'))
print('おい、 @', hex(j))
