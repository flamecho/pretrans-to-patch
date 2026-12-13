import sys

def make_pass(pw):
    if pw == '':
        pw = ' '
    pb = pw.encode('ascii')
    out = bytearray(32)
    out[:len(pb)] = pb
    cnt = len(pb)
    if cnt < 32:
        out[cnt] = 27
        cnt += 1
        for i in range(cnt, 32):
            out[i] = out[i % cnt] + out[i - 1] & 255
    return bytes(out[:32])

def decrypt(data, pw):
    pas = make_pass(pw)
    n = len(pas)
    out = bytearray(len(data))
    pos = 0
    for base in range(0, len(data) - 31, 32):
        sb = data[base:base + 32]
        buf = [0] * 32
        mask = [0] * 32
        ipos = pos % n
        pos += 1
        ibit = 0
        for i in range(256):
            ibit = ibit + pas[ipos] & 255
            ipos = (ipos + 1) % n
            off = ibit >> 3
            m = 128 >> (ibit & 7)
            while mask[off] == 255:
                ibit = ibit + 8 & 255
                off = ibit >> 3
            while mask[off] & m:
                ibit += 1
                m >>= 1
                if m == 0:
                    ibit = ibit + 8 & 255
                    off = ibit >> 3
                    m = 128
            mask[off] |= m
            if sb[i >> 3] & 128 >> (i & 7):
                buf[off] |= m
        out[base:base + 32] = bytes(buf)
    rem = len(data) % 32
    if rem:
        out[len(data) - rem:] = data[len(data) - rem:]
    return bytes(out)
if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    o = decrypt(d, sys.argv[2])
    open(sys.argv[3], 'wb').write(o)
    print(o[:32])
