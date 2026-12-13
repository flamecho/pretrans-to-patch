raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_52d934b8e2'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_8e8d2fa19e'))

def raw(i):
    o, d, s = c.entries[i]
    c.f.seek(o)
    b = c.f.read(s)
    if b[:1] == b'x':
        try:
            return zlib.decompress(b)
        except Exception:
            return b
    return b

def sj(bs):
    out = []
    i = 0
    n = len(bs)
    while i < n:
        b = bs[i]
        if 129 <= b <= 159 or 224 <= b <= 239:
            if i + 1 < n:
                try:
                    out.append(bs[i:i + 2].decode('cp932'))
                except:
                    out.append('?')
                i += 2
            else:
                i += 1
        elif 161 <= b <= 223:
            out.append(bytes([b]).decode('cp932'))
            i += 1
        elif 32 <= b < 127:
            out.append(chr(b))
            i += 1
        else:
            out.append('[%02x]' % b)
            i += 1
    return ''.join(out)
for idx in (348, 403, 1134, 1632, 1908, 2387, 2603, 1022):
    d = raw(idx)
    cnt = struct.unpack_from('<H', d, 0)[0]
    offs = struct.unpack_from('<%dH' % cnt, d, 2)
    print('=== entry', idx, 'count', cnt, 'size', len(d))
    ok = 0
    for k, off in enumerate(offs[:60]):
        if off >= len(d):
            break
        e = d.find(b'\x00', off)
        if e < 0:
            e = len(d)
        s = sj(d[off:e])
        if s:
            ok += 1
        if k < 25:
            print('  %3d %s' % (k, s))
    print('  nonempty', ok)
