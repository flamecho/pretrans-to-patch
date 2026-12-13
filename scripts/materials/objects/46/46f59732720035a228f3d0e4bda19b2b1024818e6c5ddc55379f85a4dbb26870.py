raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, os
JIS = []
for k1 in range(33, 127):
    for k2 in range(33, 127):
        try:
            JIS.append(bytes([k1 + 128, k2 + 128]).decode('euc_jp'))
        except Exception:
            pass

def ch(code):
    if code == 65534:
        return '\n'
    if code == 65510:
        return '<NAME>'
    if code >= 65280:
        return ''
    if code < 491:
        i = code if code < 143 else code + 1
    else:
        i = code + 33
    return JIS[i] if 0 <= i < len(JIS) else None

def scan(d, maxcodes=400):
    out = []
    i = 0
    n = len(d)
    while i < n - 8:
        if d[i] == 149 and d[i + 1] == 255:
            j = i + 8
            codes = []
            ok = False
            while j + 2 <= n and len(codes) < maxcodes:
                v = struct.unpack_from('<H', d, j)[0]
                if v == 65531:
                    ok = True
                    break
                codes.append(v)
                j += 2
            if ok and codes:
                parts = []
                bad = False
                for x in codes:
                    c = ch(x)
                    if c is None:
                        bad = True
                        break
                    parts.append(c)
                if not bad:
                    out.append((i, ''.join(parts)))
                    i = j + 2
                    continue
        i += 1
    return out
if __name__ == '__main__':
    for p in sys.argv[1:]:
        d = open(p, 'rb').read()
        bl = scan(d)
        tot = sum((len(t) for _, t in bl))
        print('%-40s size=%9d blocks=%6d chars=%8d' % (os.path.basename(p), len(d), len(bl), tot))
        for off, t in bl[:5]:
            print('     @%08x  %s' % (off, t.replace('\n', '\\n')[:70]))
