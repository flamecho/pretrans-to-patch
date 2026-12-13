raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_d411fa6e5b'), 'rb').read()
W = 1024

def unsw_bytes(data, w512, h):
    out = bytearray(w512 * h)
    for y in range(h):
        for x in range(w512):
            out[y * w512 + x] = data[(y // 8 * (w512 // 16) + x // 16) * 128 + y % 8 * 16 + x % 16]
    return out
rows = unsw_bytes(d[128:446592], 512, 872)
for y in range(16, 24):
    row = rows[y * 512:(y + 1) * 512]
    tex = []
    for b in row:
        tex.append(b >> 4)
        tex.append(b & 15)
    s = ''.join(('#' if v >= 8 else '.' for v in tex[:300]))
    print(f'{y:3d} {s}')
