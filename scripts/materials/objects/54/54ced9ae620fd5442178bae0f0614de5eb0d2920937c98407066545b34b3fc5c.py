raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_d89d7e622f'), 'rb').read()
p = 0
recs = []
while p < len(d) - 5:
    if d[p] == 8:
        L = struct.unpack_from('<I', d, p + 1)[0]
        if 0 < L <= 8000 and p + 5 + L <= len(d):
            t = d[p + 5:p + 5 + L].decode('cp932', errors='replace')
            recs.append((p, 'STR', t))
            p += 5 + L
            continue
    elif d[p:p + 4] == b'\x10\x00\x00\x00':
        recs.append((p, 'SEP', ''))
        p += 4
        continue
    else:
        recs.append((p, 'RAW', d[p:p + 4].hex()))
        p += 1
for pp, k, t in recs:
    if 3072 <= pp <= 4352:
        print(f'{pp:#07x} {k}: {t!r}')
