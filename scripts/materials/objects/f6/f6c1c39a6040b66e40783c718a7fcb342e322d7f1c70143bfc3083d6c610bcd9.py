raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_01e25ac985'), 'rb').read()
print('file size', len(d))
p = 2304
while p < 4608:
    if d[p] == 8:
        L = struct.unpack_from('<I', d, p + 1)[0]
        if 0 < L <= 8000 and p + 5 + L <= len(d):
            t = d[p + 5:p + 5 + L].decode('cp932', errors='replace')
            print(f'{p:#07x} STR len={L}: {t!r}')
            p += 5 + L
            continue
        print(f'{p:#07x} BAD-STR len={L}')
        p += 1
    elif d[p:p + 4] == b'\x10\x00\x00\x00':
        p += 4
    else:
        p += 1
