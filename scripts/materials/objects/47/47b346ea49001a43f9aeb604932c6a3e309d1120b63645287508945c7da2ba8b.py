raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_03a8445ec8'), 'rb').read()
lit = []
i = 100
end = 11824
while i < end - 5:
    if d[i] == 8:
        L = struct.unpack_from('<I', d, i + 1)[0]
        if 0 < L <= 8000 and i + 5 + L <= end:
            t = d[i + 5:i + 5 + L].decode('cp932', errors='replace')
            lit.append(t)
            i += 5 + L
            continue
    i += 1
print('literals:', len(lit))
targets = _ptp_config.value('targets_80521a2806')
for idx, t in enumerate(lit):
    if t in targets:
        print(f'lit[{idx}] = {t!r}')
