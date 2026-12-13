"""Otomate-VM scenario block parser (フォルティッシモ / PCSG01131).

Block = [.. header ..][optional name][0xffff][text: glyph codes with 0xfffe line breaks][0xfffb]
0xffe6 = protagonist-name insertion ; 0xffff = name/text separator ; 0xfffe = line break
0xfffb = end of message box (= one click)
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from walker import ch

def u16(b, i):
    return struct.unpack_from('<H', b, i)[0]

def dec(vals):
    """decode a code list that must contain only glyph codes / 0xfffe / 0xffe6."""
    parts = []
    for v in vals:
        if v == 65534:
            parts.append('\n')
            continue
        if v == 65510:
            parts.append('<N>')
            continue
        if v >= 65280:
            return None
        c = ch(v)
        if c is None:
            return None
        parts.append(c)
    return ''.join(parts)

def block_texts(b):
    """Yield (offset, text) for each message box."""
    out = []
    start = 0
    i = 0
    n = len(b)
    while i + 2 <= n:
        if u16(b, i) == 65531:
            seg = [u16(b, k) for k in range(start, i, 2)]
            while seg and seg[-1] == 65534:
                seg.pop()
            idx = None
            for k in range(len(seg) - 1, -1, -1):
                if seg[k] == 65535:
                    idx = k
                    break
            tail = seg[idx + 1:] if idx is not None else seg
            a = 0
            while a < len(tail) and tail[a] >= 65280:
                a += 1
            t = dec(tail[a:])
            if t:
                out.append((start, t))
            start = i + 2
        i += 2
    return out
if __name__ == '__main__':
    tot = 0
    for d in sys.argv[1:]:
        if os.path.isdir(d):
            files = sorted(glob.glob(d + '/*'))
        else:
            files = [d]
        s = 0
        for f in files:
            b = open(f, 'rb').read()
            r = block_texts(b)
            s += len(r)
        print('%-12s boxes=%6d' % (d, s))
        tot += s
    print('TOTAL boxes', tot)
