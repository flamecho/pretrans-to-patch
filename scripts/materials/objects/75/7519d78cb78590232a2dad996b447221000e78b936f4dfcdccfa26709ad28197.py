raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, re
p = _ptp_config.value('input_166d7d686e')
d = open(p, 'rb').read()
print('size', len(d))

def u16le_scan(data, minrun=4):
    runs = []
    i = 0
    n = len(data)
    cur_start = None
    chars = []

    def flush(end):
        nonlocal cur_start, chars
        if cur_start is not None and len(chars) >= minrun:
            runs.append((cur_start, end, ''.join(chars)))
        cur_start = None
        chars = []
    while i + 1 < n:
        lo = data[i]
        hi = data[i + 1]
        cp = lo | hi << 8
        ch = chr(cp)
        ok = False
        if 12352 <= cp <= 12447 or 12448 <= cp <= 12543 or 19968 <= cp <= 40959 or (12288 <= cp <= 12351):
            ok = True
        elif cp in (12293, 12294, 12540):
            ok = True
        elif 9312 <= cp <= 9471:
            ok = True
        elif 65280 <= cp <= 65519:
            ok = True
        elif cp in (9829, 9824, 9827, 9830, 9825, 9826, 9734, 9733, 9679, 9675, 9632, 9633, 8594, 8592, 9786, 9834, 9835, 8251, 8230, 8213, 8216, 8217, 8220, 8221):
            ok = True
        elif 32 <= cp <= 126 or cp in (10, 13):
            ok = True
        if ok:
            if cur_start is None:
                cur_start = i
                chars = []
            chars.append(ch)
            i += 2
        else:
            flush(i)
            i += 2
    flush(n)
    return runs
runs = u16le_scan(d, 4)
print('runs:', len(runs))
tot = sum((len(r[2]) for r in runs))
print('total chars:', tot)
for s, e, t in runs[:40]:
    print(f'{s:08x} len={len(t):3d}  {t[:80]}')
