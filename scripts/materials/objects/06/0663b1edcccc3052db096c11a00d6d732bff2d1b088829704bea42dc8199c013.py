raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_b3f87c1cc0'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_cb887a8b81'))

def get(i):
    raw = c.raw(i)
    return zlib.decompress(raw) if raw[0] == 120 else raw
b = get(1840)
open(_ptp_config.value('input_d573fbf395'), 'wb').write(b)
print('size', len(b))
print('head 64B:', b[:64].hex())
n = len(b) // 2
vv = struct.unpack_from('<%dH' % n, b, 0)
print('first 60 u16:', [hex(v) for v in vv[:60]])
d179 = open(_ptp_config.value('input_260f814ab1'), 'rb').read()
m179 = len(d179) // 2
cs = set(struct.unpack_from('<%dH' % m179, d179, 0))

def dec_seq(vv, limit=200):
    out = []
    for v in vv[:limit]:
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
                out.append(f'<{v - 57344:04x}>')
        elif 32 <= v < 127:
            out.append(chr(v))
        else:
            out.append(f'?{v:04x}?')
    return ''.join(out)
print(dec_seq(vv))
