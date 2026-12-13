raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, io, re, sys

def mzx0(data, inlen, exlen, xorff=True):
    key = 255
    out = bytearray()
    ring = [b'\xff\xff'] * 64 if xorff else [b'\x00\x00'] * 64
    rw = 0
    f = io.BytesIO(data)
    cl = 0
    last = b'\xff\xff' if xorff else b'\x00\x00'
    while len(out) < exlen:
        if f.tell() >= inlen:
            break
        if cl <= 0:
            cl = 4096
            last = b'\xff\xff' if xorff else b'\x00\x00'
        fl = f.read(1)[0]
        cl -= 1 if fl & 3 == 2 else fl // 4 + 1
        if fl & 3 == 0:
            out += last * (fl // 4 + 1)
        elif fl & 3 == 1:
            k = 2 * (f.read(1)[0] + 1)
            for _ in range(fl // 4 + 1):
                last = bytes(out[len(out) - k:len(out) - k + 2])
                out += last
        elif fl & 3 == 2:
            last = ring[fl // 4]
            out += last
        else:
            for _ in range(fl // 4 + 1):
                b = f.read(2)
                b = bytes((x ^ key for x in b)) if xorff else b
                last = bytes(b)
                ring[rw] = last
                rw = (rw + 1) % 64
                out += last
    del out[exlen:]
    return bytes(out)
jp = re.compile('[ぁ-んァ-ヶー一-龠]')

def report(buf, tag):
    try:
        txt = buf.decode('cp932')
    except Exception:
        return None
    if jp.search(txt):
        return txt
    return None
D = open(_ptp_config.value('input_902650f7ec'), 'rb').read()

def parse(buf, base):
    if buf[base:base + 6] != b'mrgd00':
        return None
    cnt = struct.unpack('<H', buf[base + 6:base + 8])[0]
    ds = 6 + 2 + cnt * 8
    return [(base + ds + struct.unpack('<HHHH', buf[base + 8 + j * 8:base + 16 + j * 8])[0] * 2048 + struct.unpack('<HHHH', buf[base + 8 + j * 8:base + 16 + j * 8])[1],) for j in range(cnt)]

def leaves(buf, base, d, path, out):
    if d > 4:
        return
    e = parse(buf, base)
    if e is None:
        out.append((path, base, None))
        return
    for j, (ro,) in enumerate(e):
        leaves(buf, ro, d + 1, path + '/m%d' % j, out)
out = []
leaves(D, 0, 0, 'D', out)
print('DICTIONARY leaves', len(out))
nonmrg = 0
texts = 0
for path, base, _ in out:
    head = D[base:base + 4]
    if head == b'MZX0':
        sig, exlen = struct.unpack('<LL', D[base:base + 8])
        if 0 < exlen < 2097152:
            dec = mzx0(D[base + 8:base + 8 + (len(D) - base - 8)], len(D) - base - 8, exlen, True)
            t = report(dec, path)
            if t:
                texts += 1
                if texts <= 12:
                    print('  TEXT', path, exlen, repr(t[:120]))
    else:
        nonmrg += 1
print('dict: leaves=%d, jp-text-leaves=%d, non-MZX0=%d' % (len(out), texts, nonmrg))
