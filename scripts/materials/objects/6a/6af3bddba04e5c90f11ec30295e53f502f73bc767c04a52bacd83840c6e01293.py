raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_544b013f5b'), 'rb').read()
vals = []
o = 4
while o < 320:
    vals.append(struct.unpack_from('<I', d, o)[0])
    o += 4
print('header u32 count', len(vals))
for i in range(0, len(vals), 2):
    a = vals[i]
    b = vals[i + 1] if i + 1 < len(vals) else 0
    print(f'{i:3d}: {a:#010x} {b:#010x}')
e0 = d[320:320 + 128]
print('entry0 first 128 bytes:', e0.hex())
for k in range(0, 32, 2):
    w = struct.unpack_from('<H', e0, k)[0]
    h = struct.unpack_from('<H', e0, k + 2)[0]
    if 4 <= w <= 512 and 4 <= h <= 512:
        print('possible wh at', k, w, h)
