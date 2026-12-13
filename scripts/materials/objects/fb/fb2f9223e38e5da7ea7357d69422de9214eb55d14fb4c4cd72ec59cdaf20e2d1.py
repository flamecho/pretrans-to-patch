raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, os, sys
from collections import Counter, defaultdict

def ops_of(d):
    end = struct.unpack_from('<I', d, 32)[0]
    i = d.find(b'CODE_START')
    off = i + 24
    out = []
    while off + 4 <= end:
        sz = struct.unpack_from('<I', d, off)[0]
        if sz < 4 or off + sz > len(d):
            break
        out.append(d[off + 4:off + sz])
        off += sz
    return out

def split(p):
    s = 0
    while len(p) - 12 * (s + 1) >= 12:
        w = struct.unpack_from('<III', p, 12 * s)
        if w[1] == 4278190080 and w[2] == 4278190080:
            s += 1
        else:
            break
    rest = p[12 * s:]
    if len(rest) < 12:
        return (s, [], None, rest)
    for cut in (12, 8):
        tail = rest[-cut:]
        mid = rest[:-cut]
        j = 0
        recs = []
        while j + 16 <= len(mid):
            a, b, c, L = struct.unpack_from('<IIII', mid, j)
            if a == 0 and b == L // 4 and (c == 1) and (4 <= L <= 20000) and (j + 16 + L <= len(mid)):
                recs.append(mid[j + 16:j + 16 + L].split(b'\x00')[0].decode('cp932', 'replace'))
                j += 16 + L
            else:
                break
        if j == len(mid) and len(tail) >= 8:
            t = struct.unpack_from('<II', tail, len(tail) - 8) if cut == 8 else struct.unpack_from('<II', tail, 4)
            return (s, recs, t, rest)
    return (s, [], None, rest)
cnt = Counter()
samp = defaultdict(list)
tot = 0
closed = 0
for n in sorted(os.listdir(_ptp_config.value('input_8581cf0796'))):
    d = open(_ptp_config.value('input_e2879c22ee') + n, 'rb').read()
    for p in ops_of(d):
        tot += 1
        s, recs, t, rest = split(p)
        if t is None:
            continue
        closed += 1
        cmd = t[0] if False else t[0]
        cnt[cmd, s, len(recs)] += 1
        if recs and len(samp[cmd, s]) < 2:
            samp[cmd, s].append(recs[0][:30])
print('ops', tot, 'closed', closed)
for k, v in cnt.most_common(18):
    print(k, v, samp.get((k[0], k[1])))
