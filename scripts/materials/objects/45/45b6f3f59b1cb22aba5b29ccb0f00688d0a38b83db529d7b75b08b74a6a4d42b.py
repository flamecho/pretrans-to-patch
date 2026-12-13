raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, collections, sys
JIS = []
for k1 in range(33, 127):
    for k2 in range(33, 127):
        try:
            JIS.append(bytes([k1 + 128, k2 + 128]).decode('euc_jp'))
        except Exception:
            pass
EXC = {24: '々', 39: '“', 40: '”', 3456: '！', 3457: '咳', 3464: '刹', 3465: '緩', 3467: '鳴', 3470: '見', 3471: '喩', 3475: '笑', 3478: '囁', 3479: '菓', 3495: '屈', 3498: '曖', 3514: '痍', 3526: '綺', 3529: '間', 3548: '♪'}

def ch(code):
    if code == 65534:
        return '\n'
    if code >= 65280:
        return ''
    if code in EXC:
        return EXC[code]
    off = 1 if code < 496 else 33
    i = code + off
    return JIS[i] if 0 <= i < len(JIS) else ''

def scan(d):
    """Yield (offset, flag, text) for each 0xff95 text record."""
    out = []
    i = 0
    n = len(d)
    while i < n - 8:
        if d[i] == 149 and d[i + 1] == 255:
            ln = struct.unpack_from('<H', d, i + 2)[0]
            flag = struct.unpack_from('<H', d, i + 4)[0]
            c = struct.unpack_from('<H', d, i + 6)[0]
            end = i + 8 + c * 2
            if 0 < c <= 400 and end + 2 <= n:
                if d[end] == 254 and d[end + 1] == 255 and (c <= ln <= c + 4):
                    codes = [struct.unpack_from('<H', d, i + 8 + k * 2)[0] for k in range(c)]
                    out.append((i, flag, codes))
                    i = end + 2
                    continue
        i += 1
    return out
if __name__ == '__main__':
    total = 0
    for f in sorted(glob.glob(_ptp_config.value('input_6ac00ace84'))):
        d = open(f, 'rb').read()
        recs = scan(d)
        total += len(recs)
        print(f.split('\\')[-1], len(recs))
    print('TOTAL', total)
