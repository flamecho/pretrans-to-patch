"""结构定位版：仅按 op 位置定位，字符层面只做最小合法性检查。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
d = open(_ptp_config.value('input_2472457761'), 'rb').read()
N = len(d)

def clean_ok(s):
    if not s:
        return False
    for c in s:
        o = ord(c)
        if o < 32 and c != '\n':
            return False
        if 57344 <= o <= 63743 or o == 65533 or o == 65279:
            return False
    return True
ms, ch = ([], [])
for p in range(656, N - 4):
    n = struct.unpack('<H', d[p:p + 2])[0]
    if not 1 <= n <= 600 or p + 2 + 2 * n + 2 > N:
        continue
    if d[p + 2 + 2 * n:p + 4 + 2 * n] != b'\x00\x00':
        continue
    ts = p + 2
    try:
        s = d[ts:ts + 2 * n].decode('utf-16le')
    except Exception:
        continue
    if not clean_ok(s):
        continue
    if ts >= 10 and d[ts - 10:ts - 8] == b'!\x03':
        A, B, C = struct.unpack('<3H', d[ts - 8:ts - 2])
        ms.append((ts, A, B, C, n, s))
    elif ts >= 14 and d[ts - 14:ts - 12] == b'$\x01' and (d[ts - 10:ts - 8] == b'v\x17'):
        ch.append((ts, n, s))
print('msgs', len(ms), 'choices_rec', len(ch))
print('choices all have $d', all(('$d' in x[2] for x in ch)))
print('opts', sum((len(x[2].split('$d')) for x in ch)))
c = collections.Counter((chr(ord(c)) for x in ms for c in x[5] if ord(c) < 32 or ord(c) > 65279 or 65520 <= ord(c)))
print('odd chars', c.most_common(10))
bad = [x for x in ms if any((not (32 <= ord(c) <= 126 or 12288 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 or (65281 <= ord(c) <= 65439) or (8208 <= ord(c) <= 8240) or (c in '…─―・「」『』、。！？ー～')) for c in x[5]))]
print('non-standard chars msgs', len(bad))
for x in bad[:8]:
    print('  ', hex(x[0]), repr(x[5][:50]))
print('maxlen', max((x[4] for x in ms)))
print('first/last', hex(ms[0][0]), hex(ms[-1][0]))
