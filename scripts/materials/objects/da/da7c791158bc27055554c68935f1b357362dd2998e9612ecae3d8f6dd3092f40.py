raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, re
P = _ptp_config.value('input_5389960825')
D = bytes((b ^ 255 for b in open(P, 'rb').read()))
print('len', hex(len(D)))

def walk(start, end):
    out = []
    o = start
    while o + 4 <= end:
        j = o
        while j < end and D[j] != 0:
            j += 1
        if j >= end:
            break
        if j > o:
            out.append((o, j))
        o = (j + 1 + 3) // 4 * 4
        if o <= j:
            o = j + 1
    return out
w = walk(100612, len(D))
print('strings from 0x18904:', len(w))
bad = 0
show = 0
for a, b in w:
    try:
        t = D[a:b].decode('cp932')
    except UnicodeDecodeError:
        bad += 1
        if show < 8:
            print('  BAD', hex(a), D[a:b][:40].hex())
        show += 1
print('undecodable:', bad)
for a, b in w[:3]:
    print(hex(a), D[a:b].decode('cp932', 'replace')[:70].replace('\r\n', '\\n'))
for a, b in w[-3:]:
    print(hex(a), D[a:b].decode('cp932', 'replace')[:70].replace('\r\n', '\\n'))
