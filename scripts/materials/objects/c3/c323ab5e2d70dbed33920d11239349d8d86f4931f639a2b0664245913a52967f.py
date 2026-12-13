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
    return JIS[i] if 0 <= i < len(JIS) else None

def scan(d):
    """Return list of (offset, text) for each text block."""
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

def main(indir, outpath, keep_breaks=False):
    files = sorted(glob.glob(os.path.join(indir, '*')))
    lines = []
    for f in files:
        d = open(f, 'rb').read()
        for off, txt in scan(d):
            t = txt.strip('\n')
            if not t:
                continue
            if not keep_breaks:
                t = t.replace('\n', '')
            lines.append(t)
    with open(outpath, 'w', encoding='utf-8-sig', newline='\n') as fp:
        fp.write('\n'.join(lines) + '\n')
    print('files:', len(files), 'lines:', len(lines), '->', outpath)
if __name__ == '__main__':
    indir = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_a5104ca3e4')
    outpath = sys.argv[2] if len(sys.argv) > 2 else _ptp_config.value('input_a1eb5f5619')
    main(indir, outpath)
