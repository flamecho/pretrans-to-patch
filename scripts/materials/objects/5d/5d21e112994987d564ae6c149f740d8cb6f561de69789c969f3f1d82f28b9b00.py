raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_5bac3c233b'), 'rb').read()
px = d[64 + 64:446592]
W = 512

def unsw(data, w, h):
    out = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            out[y * w + x] = data[(y // 8 * (w // 16) + x // 16) * 128 + y % 8 * 16 + x % 16]
    return out
lin = unsw(d[128:446592], 512, 872)
for y in range(16, 24):
    row = lin[y * 512:(y + 1) * 512]
    s = ''.join(('#' if v >= 128 else '+' if v >= 64 else '.' for v in row[:200]))
    print(f'{y:3d} {s}')
