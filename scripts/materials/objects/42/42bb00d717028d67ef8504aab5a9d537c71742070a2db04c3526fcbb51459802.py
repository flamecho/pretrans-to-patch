"""Show messages containing 7e <idx> <follower> with the follower highlighted,
decoded both ways (follower shown vs. follower absorbed)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
sys.path.insert(0, _ptp_config.value('input_1b293b7f6d'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))
TARGET = bytes.fromhex(sys.argv[1]) if len(sys.argv) > 1 else bytes([126, 13, 6])
LIM = int(sys.argv[2]) if len(sys.argv) > 2 else 10

def garbage(b):
    m = 0
    hi = 0
    while m < len(b):
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x == 126:
            m += 2
            continue
        if x >= 160:
            hi += 1
        m += 1
    return hi >= 2
n = 0
for mid, b in msgs:
    if mid in E.NONDIALOG or garbage(b):
        continue
    if TARGET not in b:
        continue
    p = b.find(TARGET)
    lo = max(0, p - 30)
    hi = min(len(b), p + 30)
    a = E.decode(b)[0].strip()
    bb = b[:p] + b[p:p + 2] + b[p + 3:]
    c = E.decode(bb)[0].strip()
    print('mid=%-6d' % mid)
    print('   RAW : %s' % ' '.join(('%02x' % z for z in b[lo:hi])))
    print('   A(2B): %s' % a[:76])
    print('   B(3B): %s' % c[:76])
    print()
    n += 1
    if n >= LIM:
        break
