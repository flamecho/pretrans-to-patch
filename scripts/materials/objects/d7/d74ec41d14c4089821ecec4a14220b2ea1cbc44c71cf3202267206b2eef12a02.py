raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_a0d0977f6d'), 'rb').read()
i = 3072
end = 3968
while i < end:
    b = d[i]
    if b == 8:
        L = struct.unpack_from('<I', d, i + 1)[0]
        t = d[i + 5:i + 5 + L]
        print(f"{i:#07x} STR  {L:4d} {t.decode('cp932', errors='replace')!r}")
        i += 5 + L
    elif d[i:i + 4] == b'\x10\x00\x00\x00':
        print(f'{i:#07x} SEP10')
        i += 4
    else:
        print(f'{i:#07x} RAW  {d[i:i + 4].hex()}')
        i += 1
