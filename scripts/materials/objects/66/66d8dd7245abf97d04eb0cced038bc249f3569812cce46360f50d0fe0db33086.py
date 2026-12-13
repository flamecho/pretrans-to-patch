raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, sys
root = _ptp_config.value('input_1faf47d5e2')
JP = re.compile('[^\\x00-\\x7f\\uFF61-\\uFF9F]{2,}')

def runs(d, minlen=8):
    out = []
    i = 0
    n = len(d)
    while i < n - 1:
        b = d[i]
        if 129 <= b <= 159 or 224 <= b <= 252:
            j = i
            buf = bytearray()
            while j < n - 1 and (129 <= d[j] <= 159 or 224 <= d[j] <= 252) and (not (129 <= d[j + 1] <= 159 or 224 <= d[j + 1] <= 252)):
                if not 64 <= d[j + 1] <= 252:
                    break
                buf += d[j:j + 2]
                j += 2
            t = buf.decode('cp932', 'ignore')
            if len(t) >= minlen and re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', t):
                out.append((i, t))
            i = max(j, i + 1)
        else:
            i += 1
    return out
for rel in sys.argv[1:]:
    p = os.path.join(root, rel)
    d = open(p, 'rb').read()
    r = runs(d)
    print('==', rel, len(d), 'runs', len(r))
    for off, t in r[:6]:
        print('  ', hex(off), repr(t[:80]))
