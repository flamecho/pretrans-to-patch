raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, io, re
DATA = _ptp_config.value('input_5b5f91559f')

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

def gen(b):
    ol, oh, ss, sl = struct.unpack('<HHHH', b)
    off = 2048 * ((oh & 61440) << 4 | ol)
    size = 2048 * ss if sl == 0 else 2048 * (ss - 1) & 4294901760 | sl
    return (off, size)
h = open(DATA + 'allscr.hed', 'rb').read()
m = open(DATA + 'allscr.mrg', 'rb').read()
names = []
i = 0
while i + 32 <= len(m):
    r = m[i:i + 32]
    if r[30:32] == b'\r\n':
        names.append(r[:30].rstrip(b'\x00').decode('cp932', 'replace'))
        i += 32
    else:
        break
scrs = {}
for k in range(len(h) // 8):
    off, size = gen(h[k * 8:k * 8 + 8])
    if m[off:off + 4] == b'MZX0':
        sig, exlen = struct.unpack('<LL', m[off:off + 8])
        scrs[names[len(scrs)]] = mzx0(m[off + 8:off + size], size - 8, exlen).decode('cp932', 'replace')
for key in ['CH01_00', 'CH04_01']:
    tx = scrs[key]
    print('##### %s len=%d' % (key, len(tx)))
    p = tx.find('_MSAD')
    if p < 0:
        p = 0
    print(repr(tx[max(0, p - 300):p + 500]))
    print()
    p = tx.find('_SELR')
    print('--- SELR region ---')
    print(repr(tx[max(0, p - 400):p + 400]))
