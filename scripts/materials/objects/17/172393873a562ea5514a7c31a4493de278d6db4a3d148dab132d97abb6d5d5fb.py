raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_2f79380aa8'), 'rb').read()
print('size', len(d))
i = d.find(b'TRAP')
traps = []
while i >= 0:
    traps.append(i)
    i = d.find(b'TRAP', i + 1)
print('traps:', [hex(t) for t in traps])
t_end = traps[-1]
print('t_end', hex(t_end))
for t in traps[:-1]:
    fields = [struct.unpack_from('<I', d, t + 4 + 4 * k)[0] for k in range(min(8, (len(d) - t - 4) // 4))]
    print(f'TRAP @{t:#x}: fields={fields}')
print('tail bytes:', d[t_end:t_end + 16].hex())
