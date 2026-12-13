import os, struct

def hlzs(buf, dec):
    dic = bytearray(4096)
    out = bytearray()
    flag8 = 1
    ip = 0
    dp = 0
    n = len(buf)
    while ip < n and len(out) < dec:
        if flag8 == 1:
            flag8 = buf[ip] | 256
            ip += 1
        f = flag8 & 1
        flag8 >>= 1
        if f:
            c = buf[ip]
            ip += 1
            out.append(c)
            dic[dp] = c
            dp = dp + 1 & 4095
        else:
            low = buf[ip]
            high = buf[ip + 1]
            ip += 2
            wp = ((high & 240) << 4 | low) + 18
            ws = (high & 15) + 3
            for i in range(ws):
                c = dic[wp + i & 4095]
                out.append(c)
                dic[dp] = c
                dp = dp + 1 & 4095
    return bytes(out)

def load(p):
    raw = open(p, 'rb').read()
    b = raw.find(b'HLZS')
    m, v, enc, dec = struct.unpack_from('<4I', raw, b)
    body = hlzs(raw[b + 32:], dec)
    mg, ver, cnt, dof = struct.unpack_from('<4sIII', body, 0)
    assert mg in (b'HDGL', b'HDLG'), mg
    offs = [struct.unpack_from('<I', body, 16 + 4 * i)[0] for i in range(cnt)]
    out = []
    for o in offs:
        pp = dof + o
        if pp >= len(body):
            out.append(None)
            continue
        e = body.find(b'\x00', pp)
        if e < 0:
            e = len(body)
        out.append(body[pp:e].decode('utf-8', 'replace'))
    return (out, len(body))
