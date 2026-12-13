"""v15: 纯 cp932 + 白名单 + 可调切分; 支持 "00 00 强制边界" 开关"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, os, io, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_v14 as V

def runs_of(d, wl, minwl_freq):
    out = []
    n = len(d)
    i = 0
    while i < n - 1:
        c = V.dec2(d, i)
        if c and wl.get(c, 0) >= minwl_freq:
            j = i
            s = []
            while j < n - 1:
                c2 = V.dec2(d, j)
                if not c2 or wl.get(c2, 0) < minwl_freq:
                    break
                s.append(c2)
                j += 2
            if s:
                out.append((i, j, ''.join(s)))
            i = j if j > i else i + 1
        else:
            i += 1
    return out

def split_lines(d, runs, maxgap, use00):
    lines = []
    cur = ''
    prev = None
    for st, en, t in runs:
        brk = False
        if prev is not None:
            gap = d[prev:st]
            if use00 and b'\x00\x00' in gap:
                brk = True
            if st - prev >= maxgap:
                brk = True
        if brk and cur:
            lines.append(cur)
            cur = ''
        cur += t
        prev = en
    if cur:
        lines.append(cur)
    return lines

def build_wl(base, ents, minlong):
    wl = collections.Counter()
    for e in ents:
        for st, en, t in V.clean_runs(e, minlong):
            wl.update(t)
    for fn in V.CLEAN_FILES:
        p = os.path.join(base, fn)
        if not os.path.exists(p):
            continue
        for st, en, t in V.clean_runs(open(p, 'rb').read(), 4):
            wl.update(t)
    return wl

def run(base, maxgap, minlong, minfreq, use00, quiet=False):
    ents = V.entries(base)
    wl = build_wl(base, ents, minlong)
    lines = []
    for e in ents:
        for t in split_lines(e, runs_of(e, wl, minfreq), maxgap, use00):
            t = t.strip()
            if len(t) < 2:
                continue
            if not any((12352 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 for c in t)):
                continue
            lines.append(t)
    if not quiet:
        print('  白名单 %d 字(频次>=%d) -> %d 行 / %d 字' % (len(wl), minfreq, len(lines), sum((len(x) for x in lines))))
    return lines
if __name__ == '__main__':
    print('=== maxgap 扫描 (minlong=8, minfreq=1, use00=True) ===')
    for mg in (6, 12, 20, 40, 80, 10 ** 9):
        run('out1', mg, 8, 1, True)
    print()
    print('=== minfreq 扫描 (maxgap=40, use00=True) ===')
    for mf in (1, 2, 3, 5):
        run('out1', 40, 8, mf, True)
    print()
    print('=== use00 对比 ===')
    run('out1', 10 ** 9, 8, 1, True)
    run('out1', 10 ** 9, 8, 1, False)
