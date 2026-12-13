"""以 (tid=1 -> 305) 与 (tid=2 -> 464) 定位候选数组：步长=p2-p1。
用全部 13 个锚点验证。stride 试 2/4/8。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
ANCH = {1: 305, 2: 464, 17: 37, 22: 181, 48: 92, 210: 153, 224: 157, 268: 169, 277: 33, 279: 502, 282: 274, 381: 221, 386: 137}
c = CDAR('romfs/DATA_ORG.BIN')

def positions(dd, v, width):
    p = struct.pack('<H' if width == 2 else '<I', v)
    out = []
    st = 0
    while True:
        j = dd.find(p, st)
        if j < 0:
            break
        out.append(j)
        st = j + 1
    return out
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    if len(dd) < 2000:
        continue
    for width in (2, 4):
        p1s = positions(dd, 305, width)
        p2s = positions(dd, 464, width)
        if not p1s or not p2s:
            continue
        for p1 in p1s:
            for p2 in p2s:
                stride = p2 - p1
                if stride not in (2, 4, 8):
                    continue

                def gv(tid):
                    q = p1 + (tid - 1) * stride
                    if q + width > len(dd):
                        return None
                    return struct.unpack_from('<H' if width == 2 else '<I', dd, q)[0]
                hits = sum((1 for tid, d in ANCH.items() if gv(tid) == d))
                if hits >= 10:
                    print(f'entry {i} width={width} base=0x{p1:x} stride={stride} hits={hits}')
                    print('   vals:', [gv(t) for t in sorted(ANCH)])
print('done')
