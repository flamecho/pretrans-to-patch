"""在 ORG 全文件中搜索一张表：第 i 项 == 已知锚点的 descEntryIdx。
同时在 e914 内部按多种 stride/offset/宽度暴力匹配。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
MANUAL = {1: 305, 2: 464, 17: 37, 22: 181, 48: 92, 210: 153, 224: 157, 268: 169, 277: 33, 279: 502, 282: 274, 381: 221, 386: 137}
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)
print('e914 len =', len(d), hex(len(d)))
print('term table: base=0x18fc0, 393 terms, end=0x%x' % (102336 + 393 * 64))

def check(dat, off, stride, width, name):
    hits = 0
    for tid, di in MANUAL.items():
        p = off + (tid - 1) * stride
        if p < 0 or p + width > len(dat):
            break
        if width == 1:
            v = dat[p]
        elif width == 2:
            v = struct.unpack_from('<H', dat, p)[0]
        else:
            v = struct.unpack_from('<I', dat, p)[0]
        if v == di:
            hits += 1
    return hits
best = []
for stride in (1, 2, 4, 8):
    for width in (1, 2, 4):
        if stride < width:
            continue
        for off in range(0, len(d) - 64 * 400 - 4, 2):
            h = check(d, off, stride, width, 'e914')
            if h >= 6:
                best.append((h, off, stride, width))
best.sort(reverse=True)
print('=== e914 internal hits (>=6) ===')
for h, off, stride, width in best[:40]:
    print(f'  hits={h} off=0x{off:x} stride={stride} width={width}')
