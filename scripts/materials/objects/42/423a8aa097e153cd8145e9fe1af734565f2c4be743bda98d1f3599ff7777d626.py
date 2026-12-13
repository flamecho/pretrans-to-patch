raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, glob, collections, sys, os
cnt = collections.Counter()
samples = collections.defaultdict(list)
bad = 0
files = glob.glob('story/SCRIPT/*/*.DAT')
for f in files:
    d = open(f, 'rb').read()
    if b'CODE_START_' not in d:
        print('NO CODE', f)
        continue
    export = struct.unpack_from('<I', d, 32)[0]
    p = d.find(b'CODE_START_') + 12
    n = 0
    while p < export:
        ic, op, np_, ln = struct.unpack_from('<4I', d, p)
        if ln < 16 or ln % 4 or p + ln > len(d) or (np_ > 256):
            bad += 1
            break
        for k in range(np_):
            q = struct.unpack_from('<I', d, p + 16 + 12 * k)[0]
            if p < q < p + ln - 16:
                a, b, c, L = struct.unpack_from('<4I', d, q)
                if c == 1 and b == L // 4 and (4 < L <= 32768) and (q + 16 + L <= len(d)):
                    try:
                        s = d[q + 16:q + 16 + L].split(b'\x00')[0].decode('utf-8')
                    except Exception:
                        continue
                    if s.strip():
                        cnt[op] += 1
                        if len(samples[op]) < 6:
                            samples[op].append(s)
        p += ln
        n += 1
    if n == 0:
        print('EMPTY CODE', f)
print('files', len(files), 'badfiles', bad)
for op, n in cnt.most_common(30):
    print('%#08x %-6d %s' % (op, n, samples[op][:4]))
