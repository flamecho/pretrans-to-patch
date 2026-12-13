"""STCM2L：按偏移区间打印指令序列（op/argc/args/串），用于判点击边界。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
A4 = lambda n: n + 3 & ~3

def readrec(d, off):
    if off < 0 or off + 16 > len(d) or off % 4:
        return None
    a, l4, one, L = struct.unpack_from('<4I', d, off)
    if a != 0 or one != 1 or L != l4 * 4 or (not 4 <= L <= 8000) or (off + 16 + L > len(d)):
        return None
    t = d[off + 16:off + 16 + L].rstrip(b'\x00')
    if A4(len(t) + 1) != L:
        return None
    try:
        s = t.decode('utf-8')
    except Exception:
        return None
    return s if all((ord(c) >= 32 for c in s)) else None
d = open(sys.argv[1], 'rb').read()
o = int(sys.argv[2], 0)
lim = int(sys.argv[3]) if len(sys.argv) > 3 else 40
for _ in range(lim):
    if o + 12 > len(d):
        break
    op, argc, ln = struct.unpack_from('<3I', d, o)
    if ln < 12 or ln % 4 or o + ln > len(d) or (argc > 64):
        print(' %06x BROKEN op=%x argc=%d ln=%x' % (o, op, argc, ln))
        break
    args = struct.unpack_from('<%dI' % (argc * 3), d, o + 12) if argc else ()
    ss = [readrec(d, args[i * 3]) for i in range(argc)]
    ss = [s for s in ss if s is not None]
    print(' %06x op=0x%04X argc=%d ln=%3d args=%s %s' % (o, op, argc, ln, ' '.join(('%x' % args[i * 3] for i in range(argc))), ' << ' + ' / '.join((s[:40] for s in ss)) if ss else ''))
    o += ln
