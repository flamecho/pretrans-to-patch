raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
P = _ptp_config.value('input_c6af693a3a')
D = bytes((b ^ 255 for b in open(P, 'rb').read()))
L = len(D)

def dec(a, b):
    try:
        return D[a:b].decode('cp932')
    except UnicodeDecodeError:
        return None

def walk(start):
    out = []
    o = start
    while o + 4 <= L:
        j = o
        while j < L and D[j] != 0:
            j += 1
        if j >= L:
            break
        out.append((o, j))
        o = (j + 1 + 3) // 4 * 4
        if o <= j:
            o = j + 1
    return out
for st in (122580, 122832):
    w = walk(st)
    ok = [x for x in w if dec(*x) is not None]
    print('start', hex(st), 'records', len(w), 'decodable', len(ok))
    for a, b in w[:6]:
        print('   ', hex(a), repr((dec(a, b) or '??')[:50]))
    print('   ...')
    for a, b in w[-4:]:
        print('   ', hex(a), repr((dec(a, b) or '??')[:50]))
    for i in range(len(w)):
        if all((dec(*w[k]) is None for k in range(i, min(i + 6, len(w))))):
            print('   break at', hex(w[i][0]))
            break
