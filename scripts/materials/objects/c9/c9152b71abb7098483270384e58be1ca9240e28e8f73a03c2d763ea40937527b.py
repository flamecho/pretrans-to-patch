"""提取 TextData.bin / TextDataEx.bin 的字符串表。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
for path, outp in [('out1/text/TextData.bin', 'textdata1.txt'), ('out1/text/TextDataEx.bin', 'textdata2.txt')]:
    d = open(path, 'rb').read()
    cnt = struct.unpack('<I', d[:4])[0]
    print('=== %s count=%d size=%d ===' % (path, cnt, len(d)))
    recs = []
    for k in range(cnt):
        base = 16 + 16 * k
        if base + 4 > len(d):
            break
        off = struct.unpack('<I', d[base:base + 4])[0]
        recs.append(off)
    print('  偏移范围: %#x .. %#x (文件 %#x)' % (min(recs), max(recs), len(d)))
    lines = []
    for k, off in enumerate(recs):
        nxt = recs[k + 1] if k + 1 < len(recs) else len(d)
        seg = d[off:nxt]
        seg = seg.rstrip(b'\x00')
        try:
            t = seg.decode('cp932')
        except:
            t = seg.decode('cp932', 'replace')
        lines.append(t)
    with open(outp, 'w', encoding='utf-8') as f:
        for i, t in enumerate(lines):
            f.write('%4d\t%s\n' % (i, t))
    print('  写出 %d 行 -> %s' % (len(lines), outp))
    print('  样例:')
    for i in range(min(25, len(lines))):
        print('    %3d %r' % (i, lines[i]))
    print()
