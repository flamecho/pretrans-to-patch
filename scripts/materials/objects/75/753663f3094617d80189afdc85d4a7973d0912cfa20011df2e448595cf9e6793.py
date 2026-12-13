raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_d157de04a1'), 'rb').read()
print('size', len(d))
print('head 64B:', d[:64].hex())
recs = []
i = 0
n = len(d)
while i < n - 5:
    if d[i] == 8:
        L = struct.unpack_from('<I', d, i + 1)[0]
        if 0 < L <= 8000 and i + 5 + L <= n:
            t = d[i + 5:i + 5 + L]
            recs.append((i, L))
            i += 5 + L
            continue
    i += 1
print('records found:', len(recs))
prev_end = 0
for pos, L in recs:
    gap = pos - prev_end
    if gap > 32 and prev_end > 0:
        print(f'GAP {gap}B from {prev_end:#x} to {pos:#x}')
    prev_end = pos + 5 + L
print('tail after last rec end:', prev_end, 'file end', n, 'tail bytes:', n - prev_end)
