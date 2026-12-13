raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, io, re, sys
DATA = _ptp_config.value('input_8b91e06966')

def mzx0_decompress(data, inlen, exlen, xorff=True):
    key = 255
    out = bytearray()
    ring = [b'\xff\xff'] * 64 if xorff else [b'\x00\x00'] * 64
    ring_w = 0
    f = io.BytesIO(data)
    clear = 0
    maxpos = inlen
    last = b'\xff\xff' if xorff else b'\x00\x00'
    while len(out) < exlen:
        if f.tell() >= maxpos:
            break
        if clear <= 0:
            clear = 4096
            last = b'\xff\xff' if xorff else b'\x00\x00'
        flags = f.read(1)[0]
        clear -= 1 if flags & 3 == 2 else flags // 4 + 1
        if flags & 3 == 0:
            out += last * (flags // 4 + 1)
        elif flags & 3 == 1:
            k = 2 * (f.read(1)[0] + 1)
            for _ in range(flags // 4 + 1):
                last = bytes(out[len(out) - k:len(out) - k + 2])
                out += last
        elif flags & 3 == 2:
            last = ring[flags // 4]
            out += last
        else:
            for _ in range(flags // 4 + 1):
                b = f.read(2)
                if xorff:
                    b = bytes((x ^ key for x in b))
                last = bytes(b)
                ring[ring_w] = last
                ring_w = (ring_w + 1) % 64
                out += last
    del out[exlen:]
    return bytes(out)

def gen(blk):
    ofs_low, ofs_high, ss, sl = struct.unpack('<HHHH', blk)
    off = 2048 * ((ofs_high & 61440) << 4 | ofs_low)
    size = 2048 * ss if sl == 0 else 2048 * (ss - 1) & 4294901760 | sl
    return (off, size)
h = open(DATA + 'allscr.hed', 'rb').read()
m = open(DATA + 'allscr.mrg', 'rb').read()
n = len(h) // 8
print('allscr.mrg size', len(m), 'hed entries', n)
names = []
i = 0
while i + 32 <= len(m):
    rec = m[i:i + 32]
    if rec[30:32] == b'\r\n':
        names.append(rec[:30].rstrip(b'\x00').decode('cp932', 'replace'))
        i += 32
    else:
        break
print('names', len(names), names[:6], '...', names[-6:])

def kind(b):
    if b[:4] == b'MZX0':
        return 'MZX0'
    if b[:6] == b'mrgd00':
        return 'mrgd00'
    if b[:5] == b'CH00_':
        return 'name'
    return b[:4].decode('latin1')
types = {}
for k in range(n):
    off, size = gen(h[k * 8:k * 8 + 8])
    t = kind(m[off:off + 8])
    types[k] = (off, size, t)
from collections import Counter
c = Counter((v[2] for v in types.values()))
print('magic counter', c)
mzx_entries = [k for k in range(n) if types[k][2] == 'MZX0']
print('MZX0 entries', len(mzx_entries))
ok = 0
for k in mzx_entries:
    off, size, _ = types[k]
    sig, exlen = struct.unpack('<LL', m[off:off + 8])
    try:
        dec = mzx0_decompress(m[off + 8:off + size], size - 8, exlen, xorff=True)
        if len(dec) == exlen:
            ok += 1
    except Exception as e:
        print('fail e%d' % k, e)
print('decompressed ok', ok, '/', len(mzx_entries))
for k in mzx_entries[:1] + mzx_entries[100:101]:
    off, size, _ = types[k]
    sig, exlen = struct.unpack('<LL', m[off:off + 8])
    dec = mzx0_decompress(m[off + 8:off + size], size - 8, exlen, xorff=True)
    txt = dec.decode('cp932', 'replace')
    print('===== e%d exlen=%d =====' % (k, exlen))
    print(txt[:800])
