raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
exec(open(_ptp_config.value('input_215b93a13a')).read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR(_ptp_config.value('input_6f79ca2852'))
dd = c.data(1153)
print('=== raw 0x1870 - 0x19A0 (entry 1153) ===')
for o in range(6256, 6560, 16):
    r = dd[o:o + 16]
    print(f'{o:#06x}: ' + ' '.join((f'{b:02x}' for b in r)) + '  ' + ''.join((chr(b) if 32 <= b < 127 else '.' for b in r)))
