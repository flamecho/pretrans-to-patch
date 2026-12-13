raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tables import LOWIDX, EXC, NAME, LOWSHIFT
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
        return NAME
    if code >= 65280:
        return ''
    if code in EXC:
        return EXC[code]
    if code in LOWIDX:
        return JIS[LOWIDX[code]]
    i = (code if code < LOWSHIFT else code + 1) if code < 491 else code + 33
    return JIS[i] if 0 <= i < len(JIS) else ''

def scan(d):
    """Yield (offset, text) for each text block.  Text = glyphs until 0xfffb."""
    out = []
    i = 0
    n = len(d)
    while i < n - 8:
        if d[i] == 149 and d[i + 1] == 255:
            codes = []
            j = i + 8
            ok = False
            while j + 2 <= n and len(codes) < 400:
                v = struct.unpack_from('<H', d, j)[0]
                if v == 65531:
                    ok = True
                    break
                codes.append(v)
                j += 2
            if ok and codes:
                txt = ''.join((ch(x) for x in codes))
                if '?' not in txt:
                    out.append((i, txt))
                    i = j + 2
                    continue
        i += 1
    return out
if __name__ == '__main__':
    tot = 0
    for f in sorted(glob.glob(_ptp_config.value('input_e2ebc7afb5'))):
        d = open(f, 'rb').read()
        tot += len(scan(d))
    print('TOTAL text blocks:', tot)
