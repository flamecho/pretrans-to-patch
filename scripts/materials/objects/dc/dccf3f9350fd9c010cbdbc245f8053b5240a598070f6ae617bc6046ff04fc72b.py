raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
d = open(sys.argv[1], 'rb').read()
export = struct.unpack_from('<I', d, 32)[0]

def strp(p, npx, ln, k):
    if k >= npx:
        return None
    q = struct.unpack_from('<I', d, p + 16 + 12 * k)[0]
    if p < q < p + ln - 16:
        a, b, c, L = struct.unpack_from('<4I', d, q)
        if c == 1 and b == L // 4 and (0 < L < 16384):
            try:
                return d[q + 16:q + 16 + L].split(b'\x00')[0].decode('utf-8')
            except Exception:
                return None
    return None
lo = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0
hi = int(sys.argv[3], 16) if len(sys.argv) > 3 else 1 << 40
p = d.find(b'CODE_START_') + 12
out = []
while p < export:
    ic, op, np_, ln = struct.unpack_from('<4I', d, p)
    if ln < 16 or ln % 4 or p + ln > len(d) or (np_ > 256):
        out.append('BAD %#x' % p)
        break
    if lo <= p < hi:
        ss = [strp(p, np_, ln, k) for k in range(min(np_, 6))]
        out.append('%#x ic=%d op=%#x np=%d len=%d %s' % (p, ic, op, np_, ln, [s for s in ss if s and s.strip()]))
    p += ln
sys.stdout.write('\n'.join(out) + '\n')
