"""Encode a Japanese string to the game's mixed encoding, find it in an entry,
and dump the surrounding bytecode."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_0a874ad2d1'))
from cdar2 import CDAR
from h3l_extract import decode_text, HW2KANA
REV = {}
for b, ch in HW2KANA.items():
    if 12449 <= ord(ch) <= 12534:
        REV[chr(ord(ch) - 96)] = b
    REV[ch] = b
REV['…'] = 160

def encode_text(s):
    out = bytearray()
    for ch in s:
        if ch in REV:
            out.append(REV[ch])
        else:
            try:
                out.extend(ch.encode('cp932'))
            except Exception:
                pass
    return bytes(out)
idx = int(sys.argv[1])
query = sys.argv[2]
back = int(sys.argv[3], 0) if len(sys.argv) > 3 else 64
fwd = int(sys.argv[4], 0) if len(sys.argv) > 4 else 320
a = CDAR('DATA.BIN')
blob = a.data(idx)
nb = encode_text(query)
print('query bytes:', nb.hex(' '))
pos = 0
while True:
    k = blob.find(nb, pos)
    if k < 0:
        break
    print('--- found at 0x%x (ctx 0x%x..0x%x)' % (k, k - back, k + fwd))
    seg = blob[k - back:k + fwd]
    i = 0
    n = len(seg)
    while i < n:
        c = seg[i]
        p = k - back + i
        tag = ''
        if c == 32 and i + 2 <= n:
            L = seg[i + 1]
            if 1 <= L <= 600 and i + 2 + L <= n:
                tag = 'TXT(%d) %s | %s' % (L, seg[i + 2:i + 2 + L].hex(' '), decode_text(seg[i + 2:i + 2 + L]))
                i += 2 + L
                print('%08x %02x %s' % (p, c, tag))
                continue
        if c == 93 and i + 2 < n:
            tag = '5d %02x %02x' % (seg[i + 1], seg[i + 2])
        elif c == 71 and i + 2 < n:
            tag = '47 %02x %02x' % (seg[i + 1], seg[i + 2])
        elif c == 91 and i + 2 < n:
            tag = '5b %02x %02x' % (seg[i + 1], seg[i + 2])
        print('%08x %02x %s' % (p, c, tag))
        i += 1
    pos = k + 1
    break
