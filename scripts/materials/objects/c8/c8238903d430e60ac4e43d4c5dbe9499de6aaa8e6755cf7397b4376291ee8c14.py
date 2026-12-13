raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_d65d03defa'), 'rb').read()
for val in (196, 197, 198, 199, 200, 201, 202, 203):
    v = bytes([val])
    for pat, name in [(b'<\x00\x03\x04' + v + b'\x00\x00\x00', '3c00..idx'), (b'\x04\x03\x04' + v, '0403idx'), (v + b'\x00\x00\x00\x04\x03\x04', 'idx..0403')]:
        c = d.count(pat)
        if c:
            print(f'lit[{val}] pattern {name}: {c} hits')
    print()
