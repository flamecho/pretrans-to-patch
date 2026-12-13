"""定位选项显示点并分析插入锚点（steelwood）。

选项条目（block3 内联，12 字节）：
  09 15 <u32 文本指针> 13 10 <u32 optid>
文本指针基数 = 块3 起点(h2)。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, os, sys, glob
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'tools')))
from steelwood_extract import dec_text, nfkc_kana

def blocks(path):
    b = open(path, 'rb').read()
    h = struct.unpack_from('<4I', b, 0)
    return (b, h[2], min(h[3], len(b)))

def scan_records(b, lo, hi):
    out = []
    i = lo
    while True:
        j = b.find(b'\x07', i, hi)
        if j < 0:
            break
        if b[j - 6:j - 2] != b'\x03\x00\x00\x00':
            i = j + 1
            continue
        mid = struct.unpack_from('<H', b, j - 2)[0]
        p = j + 1
        if p < hi and b[p] == 28:
            k = b.find(b'\x11', p + 1, hi)
            if k < 0:
                i = j + 1
                continue
            p = k + 1
            if p < hi and b[p] == 30:
                p += 7
        e = b.find(b'\x00', p, hi)
        if e < 0:
            break
        ls, unk = dec_text(b[p:e])
        out.append((j - 6, e, mid, ls))
        i = e + 1
    return out

def scan_options(b, lo, hi):
    """返回 [(code_off, text_off, text, optid, unk)]"""
    out = []
    i = lo
    while True:
        i = b.find(b'\t\x15', i, hi)
        if i < 0:
            break
        if i + 12 <= hi:
            v = struct.unpack_from('<I', b, i + 2)[0]
            t = lo + v
            if lo <= t < hi and b[i + 6:i + 8] == b'\x13\x10':
                e = b.find(b'\x00', t, hi)
                if e > t:
                    ls, unk = dec_text(b[t:e])
                    s = nfkc_kana(''.join(ls)).strip()
                    oid = struct.unpack_from('<I', b, i + 8)[0]
                    if s or unk:
                        out.append((i, t, s, oid, unk))
        i += 1
    return out

def groups(opts):
    """optid 回到 50 或码位不连续 -> 新组"""
    gs = []
    cur = []
    for o in opts:
        if cur and (not (o[3] == cur[-1][3] + 1 and o[0] == cur[-1][0] + 12)):
            gs.append(cur)
            cur = []
        cur.append(o)
    if cur:
        gs.append(cur)
    return gs

def load(path):
    b, lo, hi = blocks(path)
    return (b, lo, hi, scan_records(b, lo, hi), scan_options(b, lo, hi))
if __name__ == '__main__':
    for f in sorted(glob.glob(_ptp_config.value('input_1a073eefb7'))):
        b, lo, hi, recs, opts = load(f)
        gs = groups(opts)
        print('== %s recs=%d opt entries=%d groups=%d' % (os.path.basename(f), len(recs), len(opts), len(gs)))
        for gi, g in enumerate(gs):
            before = [r for r in recs if r[1] <= g[0][0]]
            a = before[-1] if before else None
            a_text = nfkc_kana(''.join(a[3])) if a else '<none>'
            print('  G%02d off=%05x n=%d anchor=%05x %r' % (gi, g[0][0], len(g), a[0] if a else -1, a_text[-40:]))
            for o in g:
                print('        - %s%s' % (o[2], '  <UNK>' if o[4] else ''))
