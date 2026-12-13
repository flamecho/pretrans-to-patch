raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_eac2da6880'), 'rb').read()
lit = []
i = 100
end = 11824
while i < end - 5:
    if d[i] == 8:
        L = struct.unpack_from('<I', d, i + 1)[0]
        if 0 < L <= 8000 and i + 5 + L <= end:
            lit.append(d[i + 5:i + 5 + L].decode('cp932', errors='replace'))
            i += 5 + L
            continue
    i += 1
print('total literals:', len(lit))
for j in list(range(0, 10)) + [28, 56, 57, 58, 59, 60, 61, 62, 63, 73, 191, 192, 193, 194, 195]:
    print(f'lit[{j}] = {lit[j]!r}')
