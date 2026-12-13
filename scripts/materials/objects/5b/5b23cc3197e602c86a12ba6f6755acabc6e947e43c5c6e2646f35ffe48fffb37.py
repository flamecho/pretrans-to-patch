raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, os, struct, collections
spec = importlib.util.spec_from_file_location('mx', _ptp_config.value('input_e9238f8972'))
mx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mx)
REG = _ptp_config.value('input_1f154b6764')
reg = open(REG, 'rb').read()
P = mx.parse_exec(reg[3160:])
msgs, gs = mx.walk_script(P)
print('messages:', len(msgs))

def vis(s):
    out = []
    for ch in s:
        o = ord(ch)
        if o < 32:
            out.append(f'<{o:02X}>')
        else:
            out.append(ch)
    return ''.join(out)
hits = [i for i, m in enumerate(msgs) if '月も見えない闇夜' in m]
print('prologue msg indices:', hits)
for i in hits[:2]:
    m = msgs[i]
    print(f'=== msg[{i}] len={len(m)} ===')
    print(vis(m)[:3000])
    print()
    print('NUL count:', m.count('\x00'), ' 07/06 count:', m.count('\x07\x06'), ' 07/08:', m.count('\x07\x08'))
c_nul = sum((1 for m in msgs if '\x00' in m))
c_76 = sum((1 for m in msgs if '\x07\x06' in m))
print('messages containing NUL:', c_nul, ' containing 07/06:', c_76)
lens = sorted((len(m) for m in msgs))
print('len min/med/max:', lens[0], lens[len(lens) // 2], lens[-1])
