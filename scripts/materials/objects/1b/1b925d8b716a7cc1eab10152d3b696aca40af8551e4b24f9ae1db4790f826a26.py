"""覆盖率审计：文件内所有「含假名的 NUL 串」是否都被 pool1/pool2 覆盖"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct, re
SPT = _ptp_config.value('input_7c07b85cbf')
POOL1 = {'kyoutuu_1_1': (100616, 336), 'kyoutuu_1_2': (430784, 1526), 'map': (663068, 1797), 'route_1': (381136, 1577), 'route_2': (372772, 1595), 'route_3': (287548, 1520), 'route_4': (34476, 123), 'route_5': (44796, 181), 'route_6': (30560, 98)}
KANA = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff]')
for name, (st, n) in POOL1.items():
    D = bytes((b ^ 255 for b in open(os.path.join(SPT, name + '.spt'), 'rb').read()))
    g = [struct.unpack_from('<2I', D, 16 + 8 * i) for i in range(4)]
    o = st
    for _ in range(n):
        j = o
        while D[j]:
            j += 1
        o = (j + 4) // 4 * 4
    e1 = o
    p2 = e1 + 16 + 4 * g[1][0]
    o2 = p2
    for _ in range(g[2][0]):
        j = o2
        while D[j]:
            j += 1
        o2 = (j + 4) // 4 * 4
    covered = [(st, e1), (p2, o2)]
    out = []
    i = 0
    while i < len(D):
        j = i
        while j < len(D) and D[j] != 0:
            j += 1
        if j - i >= 8:
            try:
                t = D[i:j].decode('cp932')
            except UnicodeDecodeError:
                t = None
            if t and KANA.search(t):
                if not any((a <= i < b for a, b in covered)):
                    out.append((i, t))
        i = j + 1
    print('%-14s 未覆盖假名串 %d 条' % (name, len(out)))
    for a, t in out[:12]:
        print('    %06x %r' % (a, t[:70]))
