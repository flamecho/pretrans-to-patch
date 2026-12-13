raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_3d4a4a1834'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_a5d5eb38e4'))

def get(i):
    raw = c.raw(i)
    return zlib.decompress(raw) if raw[0] == 120 else raw

def scan_zlib(b, label):
    found = []
    i = 0
    while True:
        i = b.find(b'x', i)
        if i < 0:
            break
        if i + 1 < len(b) and b[i + 1] in (1, 156, 218, 94):
            try:
                d = zlib.decompressobj()
                out = d.decompress(b[i:i + 400000])
                if len(out) > 200:
                    found.append((i, len(out), out[:32]))
            except Exception:
                pass
        i += 1
    print(label, 'embedded zlib:', len(found))
    for i, n, head in found[:10]:
        s16 = head.decode('utf-16-le', errors='ignore')
        print(f'   @{i:#x}: {n}B head {head[:16].hex()} utf16 {s16[:16]!r}')
    return found
for idx in (728, 1428, 25, 1167):
    b = get(idx)
    scan_zlib(b, f'entry {idx}')
