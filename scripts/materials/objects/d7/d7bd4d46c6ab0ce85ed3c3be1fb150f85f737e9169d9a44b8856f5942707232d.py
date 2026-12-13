"""探查：全区段 NUL 串跑（4 字节网格）划分，用于定位池边界"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
P = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_559ad672f4')
D = bytes((b ^ 255 for b in open(P, 'rb').read()))
L = len(D)

def dec(a, b):
    try:
        return D[a:b].decode('cp932')
    except UnicodeDecodeError:
        return None

def is_texty(t):
    if t is None or len(t) < 1:
        return False
    jp = any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in t))
    ctl = any((ord(c) < 32 and c not in '\r\n\t' for c in t))
    return jp and (not ctl)

def walk(start, end):
    out = []
    o = start
    while o + 4 <= end:
        j = o
        while j < end and D[j] != 0:
            j += 1
        if j >= end:
            break
        out.append((o, j))
        o = j + 1
        o = (o + 3) // 4 * 4
    return out
runs = []
o = 128
while o < L:
    if o % 4 == 0 and D[o] != 0:
        j = o
        while j < L and D[j] != 0:
            j += 1
        t = dec(o, j)
        if is_texty(t):
            cur = [(o, j)]
            k = j + 1
            k = (k + 3) // 4 * 4
            while k + 4 <= L:
                m = k
                while m < L and D[m] != 0:
                    m += 1
                tt = dec(k, m)
                if not is_texty(tt):
                    break
                cur.append((k, m))
                k = (m + 1 + 3) // 4 * 4
            if len(cur) >= 4:
                runs.append(cur)
                o = k
                continue
    o += 1
print('runs:', len(runs))
for r in runs[:20]:
    print('  %s..%s  n=%d  first=%r' % (hex(r[0][0]), hex(r[-1][1]), len(r), dec(*r[0])[:40]))
