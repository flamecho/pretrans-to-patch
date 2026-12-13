"""验证 pool2 起点公式：align4(pool1_end) + 16 + 4*g1"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct
SPT = _ptp_config.value('input_befeff7ce4')
POOL1 = {'kyoutuu_1_1': (100616, 336), 'kyoutuu_1_2': (430784, 1526), 'map': (663068, 1797), 'route_1': (381136, 1577), 'route_2': (372772, 1595), 'route_3': (287548, 1519), 'route_4': (34476, 123), 'route_5': (44796, 181), 'route_6': (30560, 98)}

def walk_end(D, o, n):
    L = len(D)
    for _ in range(n):
        j = o
        while j < L and D[j] != 0:
            j += 1
        o = (j + 4) // 4 * 4
    return o
for name, (st, n) in POOL1.items():
    D = bytes((b ^ 255 for b in open(os.path.join(SPT, name + '.spt'), 'rb').read()))
    g = [struct.unpack_from('<2I', D, 16 + 8 * i) for i in range(4)]
    e = walk_end(D, st, n)
    stub = D[e:e + 4]
    print('%-12s pool1_end=%06x tail=%s  g1=%d g2=%d' % (name, e, D[e - 4:e + 20].hex(' '), g[1][0], g[2][0]))
    p2 = e + 16 + 4 * g[1][0]
    print('     candidate pool2 @%06x : %r' % (p2, D[p2:p2 + 40].decode('cp932', 'replace')))
