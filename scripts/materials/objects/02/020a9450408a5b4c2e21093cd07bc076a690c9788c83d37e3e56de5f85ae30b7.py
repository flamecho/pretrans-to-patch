raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_22107b0853'), 'rb').read()
print('size', len(d))
for name, off in [('e0', 64), ('e1', 448448)]:
    print(f'=== {name} at {off:#x}')
    print(d[off:off + 128].hex())
    print(''.join((chr(b) if 32 <= b < 127 else '.' for b in d[off:off + 64])))
