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
jp = re.compile('[ぁ-んァ-ヶー一-龠]{4,}')
D = open(_ptp_config.value('input_8a046a29af'), 'rb').read()
print('size', len(D))
hits = 0
texts = []
for m in re.finditer(re.escape(b'MZX0'), D):
    p = m.start()
    if p + 8 > len(D):
        continue
    sig, exlen = struct.unpack('<LL', D[p:p + 8])
    if not 0 < exlen < 4194304:
        continue
    try:
        dec = mzx0(D[p + 8:p + 8 + min(len(D) - p - 8, exlen * 3 + 64)], min(len(D) - p - 8, exlen * 3 + 64), exlen, True)
    except Exception:
        continue
    if len(dec) != exlen:
        continue
    try:
        t = dec.decode('cp932')
    except Exception:
        continue
    ms = jp.findall(t)
    if len(ms) >= 3:
        hits += 1
        texts.append((p, exlen, t))
        if len(texts) <= 30:
            print('  @0x%X exlen=%d %r' % (p, exlen, t[:100]))
print('MZX0-with-jp count:', len(texts))
