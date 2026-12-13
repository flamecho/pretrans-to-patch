raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, re, sys
d = open(_ptp_config.value('input_90ed708f85'), 'rb').read()
A4 = lambda n: n + 3 & ~3

def scan(pay):
    res = []
    for k in range(0, len(pay) - 16 + 1, 4):
        if struct.unpack_from('<I', pay, k)[0] != 0:
            continue
        nn = struct.unpack_from('<I', pay, k + 4)[0]
        one = struct.unpack_from('<I', pay, k + 8)[0]
        L = struct.unpack_from('<I', pay, k + 12)[0]
        if one != 1 or L < 4 or L > 4096 or L % 4 or (nn != L // 4):
            continue
        end = k + 16 + L
        if end > len(pay):
            continue
        raw = pay[k + 16:end].rstrip(b'\x00')
        if not raw or A4(len(raw) + 1) != L:
            continue
        try:
            s = raw.decode('cp932')
        except Exception:
            continue
        if not s or any((ord(c) < 32 for c in s)):
            continue
        tail = struct.unpack_from('<III', pay, end)[0:3] if end + 12 <= len(pay) else None
        res.append((k, s, tail))
    return res
n = struct.unpack_from('<I', d, 8)[0]
ents = {struct.unpack_from('<4I', d, 2064 + 16 * i)[0]: struct.unpack_from('<4I', d, 2064 + 16 * i) for i in range(n)}

def recs(fid):
    _, cl, _, _ = ents[fid]
    B = cl * 2048 + 4096
    exp = struct.unpack_from('<I', d, B + 32)[0]
    c = d.find(b'CODE_START_', B, B + exp)
    i = c + 24
    out = []
    while i + 4 <= len(d):
        bs = struct.unpack_from('<I', d, i)[0]
        if bs == 0 or bs % 4 or i + bs > len(d):
            break
        out += scan(d[i + 4:i + bs])
        i += bs
    return out
r = recs(int(sys.argv[1]))
st = int(sys.argv[2])
en = int(sys.argv[3])
for x in r[st:en]:
    print(x[0], repr(x[2]), x[1][:60])
