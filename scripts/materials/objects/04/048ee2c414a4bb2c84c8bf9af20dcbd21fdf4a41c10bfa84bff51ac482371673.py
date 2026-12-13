"""统计"长文本段"(>=6字, 必为真文本) 前后的字节指纹, 找消息终止符/起始指令"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, os, collections
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
KANA = set((b for b in range(160, 224) if b & 15 not in (12, 13)))

def sjis(a, b):
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        ch = bytes([a, b]).decode('cp932')
        return ch if ch != '\x00' else None
    except Exception:
        return None

def runs(e):
    n = len(e)
    out = []
    i = 0
    while i < n - 1:
        ch = sjis(e[i], e[i + 1])
        if ch:
            j = i
            s = [ch]
            i += 2
            while i < n:
                c2 = sjis(e[i], e[i + 1]) if i + 1 < n else None
                if c2:
                    s.append(c2)
                    i += 2
                    continue
                if e[i] in KANA:
                    try:
                        s.append(bytes([130, e[i]]).decode('cp932'))
                        i += 1
                        continue
                    except Exception:
                        pass
                break
            out.append((j, i, ''.join(s)))
        elif e[i] in KANA:
            try:
                k = bytes([130, e[i]]).decode('cp932')
            except Exception:
                k = None
            if not k:
                i += 1
                continue
            j = i
            s = [k]
            i += 1
            while i < n:
                c2 = sjis(e[i], e[i + 1]) if i + 1 < n else None
                if c2:
                    s.append(c2)
                    i += 2
                    continue
                if e[i] in KANA:
                    try:
                        s.append(bytes([130, e[i]]).decode('cp932'))
                        i += 1
                        continue
                    except Exception:
                        pass
                break
            out.append((j, i, ''.join(s)))
        else:
            i += 1
    return out
base = sys.argv[1]
d = open(os.path.join(base, 'event.enc'), 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
pre1 = collections.Counter()
pre2 = collections.Counter()
post1 = collections.Counter()
post2 = collections.Counter()
post3 = collections.Counter()
pre_pairs = collections.Counter()
samples = []
N = 0
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    size = a & 2147483647
    if size < 24:
        continue
    e = d[c:c + size]
    R = runs(e)
    for k, (st, en, t) in enumerate(R):
        if len(t) < 6:
            continue
        N += 1
        if st >= 2:
            pre2[bytes(e[st - 2:st]).hex()] += 1
        if st >= 1:
            pre1[e[st - 1]] += 1
        if en <= len(e) - 1:
            post1[e[en]] += 1
        if en <= len(e) - 2:
            post2[bytes(e[en:en + 2]).hex()] += 1
        if en <= len(e) - 3:
            post3[bytes(e[en:en + 3]).hex()] += 1
        if len(samples) < 12 and k > 0:
            samples.append((i, t, bytes(e[max(0, st - 6):st]).hex(), bytes(e[en:en + 8]).hex()))
print('长段总数', N)
print('\n-- 段前1字节 top20 --')
for b, c in pre1.most_common(20):
    print('  %02x %d' % (b, c))
print('\n-- 段前2字节 top20 --')
for b, c in pre2.most_common(20):
    print('  %s %d' % (b, c))
print('\n-- 段后1字节 top20 --')
for b, c in post1.most_common(20):
    print('  %02x %d' % (b, c))
print('\n-- 段后2字节 top20 --')
for b, c in post2.most_common(20):
    print('  %s %d' % (b, c))
print('\n-- 段后3字节 top20 --')
for b, c in post3.most_common(20):
    print('  %s %d' % (b, c))
print('\n-- 样本 --')
for i, t, pre, post in samples:
    print('  ent%-4d | 前:%s | %s | 后:%s' % (i, pre, t, post))
