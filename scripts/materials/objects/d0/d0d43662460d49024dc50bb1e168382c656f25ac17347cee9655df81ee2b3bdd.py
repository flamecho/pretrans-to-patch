"""候选解码模型对比。文本单元:
  R1: SJIS 双字节
  K : 单字节假名 0x82? -> chr
找出每个模型下「连续文本段」的长度分布 + 可读性"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, json
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252

def sjis(a, b):
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        return bytes([a, b]).decode('cp932')
    except:
        return None
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])
ALL = b''.join(E)

def runmodel(kanarange, name):
    """kanarange: set of bytes 视为单字节假名"""
    units = []
    i = 0
    n = len(ALL)
    cur = []
    segs = []
    while i < n:
        a = ALL[i]
        b = ALL[i + 1] if i + 1 < n else 0
        ch = sjis(a, b)
        if ch is not None and ch not in '\x00':
            cur.append(ch)
            i += 2
            continue
        if a in kanarange:
            c2 = 33280 + a
            try:
                k = bytes([130, a]).decode('cp932')
            except:
                k = None
            if k:
                cur.append(k)
                i += 1
                continue
        if len(cur) >= 1:
            segs.append(''.join(cur))
            cur = []
        i += 1
    if cur:
        segs.append(''.join(cur))
    segs = [s for s in segs if len(s) >= 2]
    return segs
models = {'A0-DF': set(range(160, 224)), 'A1-DF': set(range(161, 224)), '9F-DF': set(range(159, 224)), '40-91(map)': None, 'none': set()}
for nm, kr in models.items():
    if nm == '40-91(map)':
        i = 0
        cur = []
        segs = []
        while i < len(ALL) - 1:
            a = ALL[i]
            b = ALL[i + 1]
            ch = sjis(a, b)
            if ch:
                cur.append(ch)
                i += 2
                continue
            if a == 130 and 64 <= b <= 145:
                try:
                    cur.append(bytes([130, b + 96]).decode('cp932'))
                    i += 2
                    continue
                except:
                    pass
            if cur:
                segs.append(''.join(cur))
                cur = []
            i += 1
        segs = [s for s in segs if len(s) >= 2]
    else:
        segs = runmodel(kr, nm)
    import statistics
    L = [len(s) for s in segs]
    print('%-12s 段数=%6d 平均长=%.2f  最长=%d  样例:' % (nm, len(segs), sum(L) / max(1, len(L)), max(L) if L else 0))
    for s in segs[:6]:
        print('      ', s)
