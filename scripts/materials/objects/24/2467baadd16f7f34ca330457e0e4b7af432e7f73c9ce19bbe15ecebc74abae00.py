raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_2898b80705'), 'rb').read()
lo, hi = (3532, 3680)
seg = d[lo:hi]
import struct
p = lo
while p < hi:
    b = d[p]
    if b == 8:
        L = struct.unpack_from('<I', d, p + 1)[0]
        if 0 < L <= 8000 and p + 5 + L <= len(d):
            t = d[p + 5:p + 5 + L].decode('cp932', errors='replace')
            print(f'{p:#07x} STR  len={L:3d} {t!r}')
            p += 5 + L
            continue
    if d[p:p + 4] == b'\x10\x00\x00\x00':
        print(f'{p:#07x} SEP')
        p += 4
        continue
    print(f'{p:#07x} BYTE {b:#04x}')
    p += 1
