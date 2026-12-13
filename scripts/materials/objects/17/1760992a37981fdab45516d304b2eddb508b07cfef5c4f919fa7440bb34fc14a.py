raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, unicodedata

def _build_hw():
    m = {}
    m[161] = '。'
    m[162] = '「'
    m[163] = '」'
    m[164] = '、'
    m[165] = '・'
    m[176] = 'ー'
    for b in range(166, 222):
        ch = bytes([b]).decode('cp932')
        fw = unicodedata.normalize('NFKC', ch)
        if len(fw) == 1 and 12449 <= ord(fw) <= 12534:
            m[b] = chr(ord(fw) - 96)
        else:
            m[b] = fw
    m[222] = '゙'
    m[223] = '゚'
    return m
HW = _build_hw()

def decode(data, keep_unknown=False):
    """Decode mixed encoding: cp932 double-byte kanji + half-width kana single byte."""
    out = []
    i = 0
    n = len(data)
    while i < n:
        c = data[i]
        if 129 <= c <= 159 or 224 <= c <= 252:
            if i + 1 < n:
                out.append(data[i:i + 2].decode('cp932', errors='replace'))
                i += 2
            else:
                out.append('�')
                i += 1
        elif c in HW:
            out.append(HW[c])
            i += 1
        elif 32 <= c < 127:
            out.append(chr(c))
            i += 1
        else:
            if keep_unknown:
                out.append('<%02x>' % c)
            i += 1
    return ''.join(out)

def strip_ruby_marks(s):
    return s
if __name__ == '__main__':
    import sys
    d = open(sys.argv[1], 'rb').read()
    print(decode(d[:400]))
