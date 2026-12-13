raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_edd169ccee'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_f928f98b1f'))

def get(i):
    raw = c.raw(i)
    return zlib.decompress(raw) if raw[0] == 120 else raw
d179 = open(_ptp_config.value('input_ac172cb442'), 'rb').read()
m = len(d179) // 2
cs = frozenset(struct.unpack_from('<%dH' % m, d179, 0))
for idx in (1381,):
    b = get(idx)
    print(f'=== entry {idx}: {len(b)}B head {b[:32].hex()}')
    n = len(b) // 2
    vv = struct.unpack_from('<%dH' % n, b, 0)
    print('u16[0:40]:', [hex(v) for v in vv[:40]])
    out = []
    for v in vv[29:29 + 250]:
        if v == 0:
            out.append('␀')
            continue
        if v in cs:
            if 33088 <= v <= 40956:
                try:
                    out.append(bytes([v >> 8, v & 255]).decode('cp932'))
                except:
                    out.append(f'[{v:04x}]')
            else:
                out.append(f'⟨{v - 57344:x}⟩')
        else:
            out.append(f'?{v:04x}?')
    print('DEC:', ''.join(out))
