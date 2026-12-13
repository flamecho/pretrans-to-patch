"""池探测：所有 4 字节网格上的「正文记录」极大跑，并与头部 4 组 count 对照"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, sys, struct
SPT = _ptp_config.value('input_8742ec68bc')

def is_texty(t):
    if not t:
        return False
    jp = any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in t))
    ctl = any((ord(c) < 32 and c not in '\r\n\t' for c in t))
    return jp and (not ctl)

def runs_of(D, minlen=8):
    L = len(D)
    ok = {}
    res = []
    o = 64
    while o + 4 <= L:
        if o % 4:
            o += 1
            continue
        if D[o] == 0:
            o += 4
            continue
        j = o
        while j < L and D[j] != 0:
            j += 1
        try:
            t = D[o:j].decode('cp932')
        except UnicodeDecodeError:
            t = None
        if is_texty(t):
            cur = [(o, j)]
            k = (j + 4) // 4 * 4
            while k + 4 <= L:
                m = k
                while m < L and D[m] != 0:
                    m += 1
                try:
                    tt = D[k:m].decode('cp932')
                except UnicodeDecodeError:
                    tt = None
                if not is_texty(tt):
                    break
                cur.append((k, m))
                k = (m + 4) // 4 * 4
            if len(cur) >= minlen:
                res.append(cur)
                o = k
                continue
            o += 4
            continue
        o += 4
    return res

def main():
    for fn in sorted(os.listdir(SPT)):
        if not fn.endswith('.spt'):
            continue
        D = bytes((b ^ 255 for b in open(os.path.join(SPT, fn), 'rb').read()))
        g = [struct.unpack_from('<2I', D, 16 + 8 * i) for i in range(4)]
        rs = runs_of(D)
        print('%-22s size=%6d  counts=%s' % (fn, len(D), [c for c, b in g]))
        for r in rs:
            crlf = sum((1 for a, b in r if b'\r\n' in D[a:b]))
            print('    run %06x..%06x n=%4d crlf=%4d first=%r' % (r[0][0], r[-1][1], len(r), crlf, D[r[0][0]:r[0][1]].decode('cp932', 'replace')[:30]))
main()
