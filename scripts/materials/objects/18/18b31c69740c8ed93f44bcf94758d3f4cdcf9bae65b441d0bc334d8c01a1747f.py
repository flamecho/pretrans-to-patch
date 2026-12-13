raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib
d = open(_ptp_config.value('input_26d556ce0e'), 'rb').read()
N = len(d)

def try_layout(rowbytes, ent_off):
    n = (N - ent_off) // rowbytes
    ok = 0
    zlib_hits = 0
    tot = 0
    for i in range(n):
        o, s = struct.unpack_from('<II', d, ent_off + rowbytes * i)
        if o + s <= N and s > 0 and (s < 2000000):
            ok += 1
            if d[o:o + 1] == b'x':
                zlib_hits += 1
            tot += 1
        if o >= N:
            break
    return (ok, zlib_hits, i)
for rb in (8, 12, 16):
    for eo in (12, 16, 3632, 11376, 10864):
        if eo >= N:
            continue
        ok, zh, i = try_layout(rb, eo)
        print(f'rowbytes={rb} ent_off={eo:#x}: valid={ok} zlibhits={zh} (scanned {i + 1})')
