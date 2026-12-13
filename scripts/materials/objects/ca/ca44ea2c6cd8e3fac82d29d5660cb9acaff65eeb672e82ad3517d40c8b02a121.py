raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_1755a35c23'), 'rb').read()
i = 93
found = []
while i < 11824 - 4:
    if d[i] == 16 and d[i + 1] == 0 and (d[i + 2] == 0):
        tag = d[i + 3]
        if tag != 8:
            v = struct.unpack_from('<I', d, i + 4)[0]
            found.append((i, tag, v))
    i += 1
print('non-string entries:', [(hex(a), hex(b), c) for a, b, c in found[:20]])
print('bytes 0x5d..0x90:', d[93:144].hex())
