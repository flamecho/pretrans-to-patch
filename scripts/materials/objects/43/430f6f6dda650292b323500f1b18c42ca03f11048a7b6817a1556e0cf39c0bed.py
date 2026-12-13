"""終遠のヴィルシュ STCM2L（2014 版 SW 变体）指令流探针：
在若干候选起点/格式假设下走查，看哪一种能一路走到文件尾（自证），并统计 op 直方图。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections
FILES = sys.argv[1:] or []

def walk(d, start, order):
    o, n, ops = (start, len(d), collections.Counter())
    cnt = 0
    while o + 12 <= n:
        a, b, c = struct.unpack_from('<3I', d, o)
        if order == 'fac':
            op, argc, ln = (a, b, c)
        elif order == 'flc':
            op, ln, argc = (a, b, c)
        elif order == 'lfc':
            ln, op, argc = (a, b, c)
        else:
            ln, op, argc = (a, b, c)
        if ln < 12 or ln % 4 or o + ln > n or (argc > 400) or (12 + argc * 12 > ln):
            break
        ops[op] += 1
        cnt += 1
        o += ln
    return (o, cnt, ops)
for f in FILES:
    d = open(f, 'rb').read()
    cs = d.find(b'CODE_START_')
    print('== %s len=%#x CODE_START_=%#x' % (f.split('/')[-1], len(d), cs))
    best = None
    for start in range(cs + 12, cs + 40, 4):
        for order in ('fac', 'flc'):
            end, cnt, ops = walk(d, start, order)
            if cnt < 3:
                continue
            if best is None or end > best[0]:
                best = (end, start, order, cnt, ops)
    if best:
        end, start, order, cnt, ops = best
        print('  最佳 %s 起点%#x 指令%d 终止于%#x (文件%#x, 余%#x)' % (order, start, cnt, end, len(d), len(d) - end))
        print('  top ops:', [(hex(k), v) for k, v in ops.most_common(12)])
