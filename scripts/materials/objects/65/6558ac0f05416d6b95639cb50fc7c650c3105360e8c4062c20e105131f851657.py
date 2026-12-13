raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
sys.path.insert(0, _ptp_config.value('input_7b5c9595e4'))
from dump import load, rec
f = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_bf5ba2a901')
d, ins = load(f)
tx = [i for i, x in enumerate(ins) if x[2] in (84584, 84616, 84648)]
print('total ins', len(ins), 'text ins', len(tx), 'first', tx[0])
a = int(sys.argv[2]) if len(sys.argv) > 2 else tx[0] - 10
b = int(sys.argv[3]) if len(sys.argv) > 3 else a + 60
for i in range(max(0, a), min(b, len(ins))):
    p, ic, op, np_, ln = ins[i]
    ss = [rec(d, p, k, ln) for k in range(np_)]
    ss = [s for s in ss if s]
    print('%4d %-4s %-8s %s' % (i, 'call' if ic else 'bi', hex(op), str([s[:60] for s in ss])[:150]))
