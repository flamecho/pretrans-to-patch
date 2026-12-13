raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, struct, sys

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
p = sys.argv[1]
raw = open(p, 'rb').read()
base = raw.find(b'HLZS')
print('HLZS@', base, 'size', len(raw))
m, v, enc, dec = struct.unpack_from('<4I', raw, base)
print('magic', raw[base:base + 4], 'ver %#x enc %#x dec %#x' % (v, enc, dec))
body = hlzs(raw[base + 32:], dec)
print('decoded', len(body), 'head', body[:32].hex())
mg, ver, cnt, dof = struct.unpack_from('<4sIII', body, 0)
print('magic', mg, 'ver', ver, 'count', cnt, 'dataoff', dof)
offs = [struct.unpack_from('<I', body, 16 + 4 * i)[0] for i in range(cnt)]
print('offset range', min(offs), max(offs), 'body len', len(body))

def get(i):
    o = offs[i]
    pp = dof + o
    if pp >= len(body):
        return None
    e = body.find(b'\x00', pp)
    if e < 0:
        e = len(body)
    return body[pp:e]
for i in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]:
    print(i, get(i))
print('--- tail ---')
for i in range(cnt - 3, cnt):
    print(i, get(i))
