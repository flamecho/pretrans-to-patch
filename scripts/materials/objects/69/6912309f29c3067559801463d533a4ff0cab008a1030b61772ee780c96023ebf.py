"""解析 .l 字体表: 每条记录的第一个 u16 = Unicode。
验证: 记录下标 i -> 字符, 打印若干下标确认。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys

def parse(path, reclen=12, hdr=8):
    d = open(path, 'rb').read()
    cnt0 = struct.unpack('<H', d[0:2])[0]
    h = struct.unpack('<4H', d[0:8])
    print('=== %s size=%d  hdr4=%s (count=%d) ===' % (path, len(d), h, h[0]))
    recs = []
    off = hdr
    while off + reclen <= len(d):
        vals = struct.unpack('<6H', d[off:off + reclen])
        recs.append(vals)
        off += reclen
    print('  记录数: %d (预计 %d)  剩余字节 %d' % (len(recs), cnt0, len(d) - off))
    return recs
for p in ['out1/FontData.l', 'out1/FullFontData.l', 'out1/IndDivFontData.l']:
    recs = parse(p)
    print('  前 20 条 (idx: unicode chr | 其余字段):')
    for i, r in enumerate(recs[:20]):
        try:
            ch = chr(r[0])
        except:
            ch = '?'
        print('    %4d: U+%04X %r   %s' % (i, r[0], ch, r[1:]))
    print('  下标 130-230:')
    for i in range(130, min(230, len(recs))):
        r = recs[i]
        try:
            ch = chr(r[0])
        except:
            ch = '?'
        print('    %4d: U+%04X %r   %s' % (i, r[0], ch, r[1:]))
    print('  下标 295-310:')
    for i in range(295, min(310, len(recs))):
        r = recs[i]
        try:
            ch = chr(r[0])
        except:
            ch = '?'
        print('    %4d: U+%04X %r' % (i, r[0], ch))
    print()
