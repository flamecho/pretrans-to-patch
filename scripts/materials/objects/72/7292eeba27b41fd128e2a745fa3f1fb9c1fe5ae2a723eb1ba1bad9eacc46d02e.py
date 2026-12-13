"""Free-form Otomate-VM text walker: decode any u16 code stream, no 0x95ff anchor."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, os, glob
JIS = []
for k1 in range(33, 127):
    for k2 in range(33, 127):
        try:
            JIS.append(bytes([k1 + 128, k2 + 128]).decode('euc_jp'))
        except Exception:
            pass
LOWSHIFT = 143
EXC = {3456: '―', 3457: '咳', 3464: '刹', 3465: '緩', 3467: '鳴', 3470: '見', 3471: '喩', 3475: '笑', 3478: '囁', 3479: '菓', 3495: '屈', 3498: '曖', 3503: '淹', 3514: '痍', 3526: '綺', 3529: '間', 3548: '♪'}

def ch(code):
    if code == 65534:
        return '\n'
    if code == 65510:
        return '<N>'
    if code >= 65280:
        return None
    if code in EXC:
        return EXC[code]
    i = code if code < LOWSHIFT else code + 1
    if code >= 491:
        i = code + 33
    return JIS[i] if 0 <= i < len(JIS) else None

def plausible(c):
    if c in ('\n', '<N>'):
        return True
    o = ord(c[0]) if c != '<N>' else 0
    if 12288 <= o <= 12543:
        return True
    if 19968 <= o <= 40959:
        return True
    if 65281 <= o <= 65376:
        return True
    if 8208 <= o <= 8251:
        return True
    if 9312 <= o <= 9471:
        return True
    if 8544 <= o <= 8575:
        return True
    if 9632 <= o <= 9727:
        return True
    if 9728 <= o <= 9983:
        return True
    if o == 160:
        return True
    if 33 <= o <= 126:
        return True
    return False

def runs(b, minlen=4):
    n = len(b)
    out = []
    i = 0
    cur = []
    start = None
    while i + 2 <= n:
        v = struct.unpack_from('<H', b, i)[0]
        c = ch(v)
        if c is not None and plausible(c):
            if start is None:
                start = i
            cur.append(c)
            i += 2
            continue
        if len(cur) >= minlen:
            out.append((start, ''.join(cur)))
        cur = []
        start = None
        i += 2
    if len(cur) >= minlen:
        out.append((start, ''.join(cur)))
    return out
if __name__ == '__main__':
    tot = 0
    for d in sys.argv[1:]:
        s = 0
        cnt = 0
        for f in sorted(glob.glob(d + '/*')):
            b = open(f, 'rb').read()
            r = runs(b)
            s += sum((len(t) for _, t in r))
            cnt += len(r)
        print('%-12s runs=%6d chars=%8d' % (d, cnt, s))
        tot += s
    print('TOTAL chars', tot)
