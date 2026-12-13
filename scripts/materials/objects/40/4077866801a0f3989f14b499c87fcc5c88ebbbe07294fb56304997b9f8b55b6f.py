"""找出记录体(04 <len> body 00)内含 0x1b 的样例, 以及 0x1b 后随字节分布"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, collections
d = open(sys.argv[1], 'rb').read()
n = len(d)
i = 0
after = collections.Counter()
samples = []
cnt = 0
while True:
    i = d.find(b'\x04', i)
    if i < 0 or i >= n - 3:
        break
    ln = struct.unpack_from('<H', d, i + 1)[0]
    if 2 <= ln <= 4000:
        e = i + 3 + ln
        if e <= n and d[e - 1] == 0 and (b'\x00' not in d[i + 3:e - 1]):
            body = d[i + 3:e - 1]
            if all((x >= 32 or x in (9, 10, 27) for x in body)):
                cnt += 1
                if 27 in body:
                    j = 0
                    while True:
                        j = body.find(b'\x1b', j)
                        if j < 0:
                            break
                        if j + 1 < len(body):
                            after[body[j + 1]] += 1
                        j += 1
                    if len(samples) < 30:
                        samples.append(body)
                i = e
                continue
    i += 1
print('records:', cnt)
print('0x1b next-byte distribution (top 40):')
for b, c in after.most_common(40):
    print(f'  1b {b:02x} x{c}')
print('samples with 0x1b:')
for b in samples[:15]:
    print('  ', b.hex(), repr(b))
