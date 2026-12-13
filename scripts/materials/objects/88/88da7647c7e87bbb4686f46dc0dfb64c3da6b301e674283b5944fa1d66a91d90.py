raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, io, re, time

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
D = open('dec/PCSG00520/data/allpac.mrg', 'rb').read()
t0 = time.time()
n = 0
found = 0
for m in re.finditer(re.escape(b'MZX0'), D):
    p = m.start()
    if p + 8 > len(D):
        continue
    exlen = struct.unpack('<L', D[p + 4:p + 8])[0]
    if not 0 < exlen <= 32768:
        continue
    n += 1
    try:
        dec = mzx0(D[p + 8:p + 8 + exlen * 2 + 32], min(len(D) - p - 8, exlen * 2 + 32), exlen, True)
    except Exception:
        continue
    if len(dec) != exlen:
        continue
    try:
        t = dec.decode('cp932')
    except:
        continue
    if any((k in t for k in ['サドフ', 'カレイドイヴ', '葉山製薬', 'セーブデータです'])):
        print('HIT @0x%X exlen=%d %r' % (p, exlen, t[:150]))
        found += 1
    if time.time() - t0 > 150:
        print('timeout at n=%d' % n)
        break
print('scanned small MZX0:', n, 'hits', found, 'elapsed %.0fs' % (time.time() - t0))
