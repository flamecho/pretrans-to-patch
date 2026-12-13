"""分析 DATA.BIN 内的插入块(INS)操作数与 04 记录内联控制码"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, collections
INS = b'\x1e\xcf\x02\x1e\n'

def main():
    d = open(sys.argv[1], 'rb').read()
    vals = collections.Counter()
    shapes = collections.Counter()
    pos = 0
    while True:
        k = d.find(INS, pos)
        if k < 0:
            break
        p = k + len(INS)
        parts = []
        while p + 5 <= len(d) and d[p] in (2, 30):
            op = d[p]
            v = struct.unpack_from('<I', d, p + 1)[0]
            parts.append((op, v))
            p += 5
        shapes[tuple((op for op, _ in parts))] += 1
        if len(parts) == 1:
            vals[parts[0][1]] += 1
        pos = p if p > k else k + 1
    print('=== INS shapes (top 20) ===')
    for s, n in shapes.most_common(20):
        print('  ', [hex(x) for x in s], n)
    print('=== INS single-operand values (top 40) ===')
    for v, n in vals.most_common(40):
        print(f'  0x{v:08x} x{n}')
    print('=== inline 1b XX (top 30) ===')
    c = collections.Counter()
    pos = 0
    while True:
        k = d.find(b'\x1b', pos)
        if k < 0:
            break
        if k + 2 <= len(d):
            c[d[k + 1]] += 1
        pos = k + 1
    for v, n in c.most_common(30):
        print(f'  1b {v:02x} x{n}')
main()
