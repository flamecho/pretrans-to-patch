"""交叉对照: 找同时出现在 TextData.bin(SJIS) 与 event.enc 的字符串。
若 event.enc 里同一句含 1 字节码, 就能直接拿到 码->假名 映射。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct

def textdata_records(path):
    d = open(path, 'rb').read()
    cnt = struct.unpack('<I', d[:4])[0]
    offs = []
    for k in range(cnt):
        base = 16 + 16 * k
        if base + 4 > len(d):
            break
        offs.append(struct.unpack('<I', d[base:base + 4])[0])
    recs = []
    for k, o in enumerate(offs):
        nxt = offs[k + 1] if k + 1 < len(offs) else len(d)
        seg = d[o:nxt].rstrip(b'\x00')
        try:
            recs.append(seg.decode('cp932'))
        except:
            recs.append(None)
    return recs
recs = textdata_records('out1/text/TextData.bin')
cand = [r for r in recs if r and len(r) >= 6]
print('TextData 候选串:', len(cand))
blob = open('out1/event.enc', 'rb').read()
hits = 0
for r in cand[:4000]:
    pat = r.encode('cp932')
    f = blob.find(pat)
    if f >= 0:
        hits += 1
        if hits <= 25:
            print('  命中 %-24r @%d' % (r, f))
print('总命中:', hits)
