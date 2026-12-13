raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, re
path = _ptp_config.value('input_0a8d84b50a')
h = open(path, 'rb').read(16)
u, count, uk = struct.unpack_from('<III', h, 4)
base = 16 + count * 4
et = open(path, 'rb').read(base + 12 * count)
ents = [struct.unpack_from('<III', et, base + 12 * i) for i in range(count)]
f = open(path, 'rb')

def records(b):
    """返回 [(start, end, text)]，end 为记录结束后一字节"""
    out = []
    i = 0
    n = len(b)
    while i + 3 <= n:
        if b[i] == 4:
            ln = struct.unpack_from('<H', b, i + 1)[0]
            e = i + 3 + ln
            if 1 <= ln <= 1500 and e <= n and (b[e - 1] == 0):
                body = b[i + 3:e - 1]
                if b'\x00' not in body:
                    try:
                        t = body.decode('cp932')
                    except Exception:
                        i += 1
                        continue
                    if sum((1 for c in t if c < ' ')) == 0 or '\n' in t:
                        out.append((i, e, t))
                        i = e
                        continue
        i += 1
    return out

def show(i, maxn=60):
    o, ds, s = ents[i]
    f.seek(o)
    b = f.read(s)
    recs = records(b)
    print(f'##### entry {i} size={s} records={len(recs)} #####')
    for k in range(min(len(recs), maxn)):
        st, en, t = recs[k]
        gap = b[en:recs[k + 1][0]] if k + 1 < len(recs) else b''
        gs = gap.hex(' ')
        if len(gs) > 240:
            gs = gs[:240] + '...'
        print(f'[{k:3d}] @{st:#06x} {t!r}')
        print(f'      GAP({len(gap)}): {gs}')
if __name__ == '__main__':
    for a in sys.argv[1:]:
        show(int(a))
