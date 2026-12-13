"""THEDAT.CAR：按 BOOT.BIN 载入器语义走目录链（首块=文件 0，其后 seek cl*2048）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
d = open(sys.argv[1], 'rb').read()
clusters = len(d) // 2048
BLK = 61440
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 40

def parse(buf, base):
    """-> (files[(id,f2,size)], consumed)  buf 为块内 0xf000 字节"""
    out = []
    off = 0
    while off + 6 <= len(buf):
        i, f2, sz = struct.unpack_from('<HHH', buf, off)
        if f2 == 0:
            break
        out.append((i, f2, sz, base))
        base += sz if sz else f2
        off += 6
    return (out, base)
cur = 0
total = []
print('clusters', clusters)
for n in range(LIMIT):
    buf = d[cur * 2048:cur * 2048 + BLK] if cur else d[0:BLK]
    base = cur + 30
    fs, nxt = parse(buf, base)
    print('dir#%d @cl%d(base %d) files=%d  next=%d' % (n + 1, cur, base, len(fs), nxt))
    if not fs:
        break
    for f in fs[:6]:
        print('    id=%-6d f2=%-6d sz=%-6d cl=%d' % f[:4])
    if len(fs) > 6:
        print('    ... last: id=%-6d f2=%-6d sz=%-6d cl=%d' % fs[-1][:4])
    total.extend(fs)
    if nxt <= cur or nxt >= clusters:
        print('STOP nxt', nxt)
        break
    cur, base = (nxt, nxt)
print('total files', len(total), 'end cluster', nxt)
