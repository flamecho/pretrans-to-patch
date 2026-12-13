raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_10ccb5329d'), 'rb').read()
lit = []
i = 97
end = 11824
while i < end - 8:
    if d[i] == 16 and d[i + 1] == 0 and (d[i + 2] == 0) and (d[i + 3] == 8):
        L = struct.unpack_from('<I', d, i + 4)[0]
        if L > 8000 or i + 8 + L > end:
            break
        lit.append(d[i + 8:i + 8 + L].decode('cp932', errors='replace'))
        i = i + 8 + L
    else:
        print('frame mismatch at', hex(i), d[i:i + 8].hex())
        break
print('true literals:', len(lit), '(header said 470)')
for j in [0, 1, 2, 3, 6, 7, 28, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 190, 191, 192, 193, 194, 195, 196, 197, 198, 199, 200, 201, 202, 203]:
    print(f'lit[{j}] = {lit[j]!r}')
