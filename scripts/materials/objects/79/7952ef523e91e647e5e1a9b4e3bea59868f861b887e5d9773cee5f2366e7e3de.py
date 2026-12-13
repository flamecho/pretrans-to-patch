"""池定位（快版）：先线性切「正文记录跑」，再对每个跑首走 g0 条并校验 16 字节桩；
   池2 = e + 16 + 4*g1。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct
SPT = _ptp_config.value('input_a6c7bfd2c2')
OUT = _ptp_config.value('input_9adc04baca')
os.makedirs(OUT, exist_ok=True)
ORDER = ['sys', 'kyoutuu_1_1', 'kyoutuu_1_2', 'map', 'route_1', 'route_2', 'route_3', 'route_4', 'route_5', 'route_6', 'tosho_backscript']

def texty(t):
    if not t:
        return False
    jp = any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in t))
    ctl = any((ord(c) < 32 and c not in '\r\n\t' for c in t))
    return jp and (not ctl)

def run_starts(D, minlen=8):
    L = len(D)
    starts = []
    o = 64
    while o + 4 <= L:
        if D[o] == 0:
            o += 4
            continue
        j = o
        while j < L and D[j] != 0:
            j += 1
        try:
            t = D[o:j].decode('cp932')
        except UnicodeDecodeError:
            o += 4
            continue
        if not texty(t):
            o += 4
            continue
        cur = 1
        k = (j + 4) // 4 * 4
        while k + 4 <= L:
            m = k
            while m < L and D[m] != 0:
                m += 1
            try:
                tt = D[k:m].decode('cp932')
            except UnicodeDecodeError:
                break
            if not texty(tt):
                break
            cur += 1
            k = (m + 4) // 4 * 4
        if cur >= minlen:
            starts.append(o)
        o = k
    return starts

def read(D, o, n):
    L = len(D)
    out = []
    for _ in range(n):
        j = o
        while j < L and D[j] != 0:
            j += 1
        try:
            out.append(D[o:j].decode('cp932'))
        except UnicodeDecodeError:
            out.append(None)
        o = (j + 4) // 4 * 4
    return (out, o)

def main():
    for name in ORDER:
        p = os.path.join(SPT, name + '.spt')
        if not os.path.exists(p):
            continue
        D = bytes((b ^ 255 for b in open(p, 'rb').read()))
        g = [struct.unpack_from('<2I', D, 16 + 8 * i) for i in range(4)]
        n0 = g[0][0]
        if n0 == 0:
            print('%-18s g0=0 (无正文池)' % name)
            continue
        found = None
        for s in run_starts(D):
            recs, e = read(D, s, n0)
            if any((r is None for r in recs)):
                continue
            if D[e + 4:e + 8] == b'\x01\x00ff' and D[e + 8:e + 12] == b'\x02\x00UU' and (D[e + 14:e + 16] == b'DD'):
                found = (s, e, recs)
                break
        if not found:
            print('%-18s g0=%d  POOL1 not found' % (name, n0))
            continue
        s1, e1, recs1 = found
        p2 = e1 + 16 + 4 * g[1][0]
        recs2, _ = read(D, p2, g[2][0])
        with open(os.path.join(OUT, name + '.pool1.txt'), 'w', encoding='utf-8', newline='\n') as f:
            for r in recs1:
                f.write(r.replace('\r\n', '\\n') + '\n')
        with open(os.path.join(OUT, name + '.pool2.txt'), 'w', encoding='utf-8', newline='\n') as f:
            for r in recs2:
                f.write((r if r is not None else '<UNDEC>').replace('\r\n', '\\n') + '\n')
        print('%-18s pool1 @%06x..%06x n=%d undec=%d | pool2 @%06x n=%d undec=%d' % (name, s1, e1, len(recs1), sum((1 for r in recs1 if r is None)), p2, len(recs2), sum((1 for r in recs2 if r is None))))
main()
