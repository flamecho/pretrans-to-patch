"""Extract the 遥か Ultimate variable table (CDAR entry 1110) and verify against known contexts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, io
sys.path.insert(0, _ptp_config.value('input_eae20f14dc'))
sys.path.insert(0, _ptp_config.value('input_ae0a708327'))
from cdarx import CDAR
import emit_final as E
c = CDAR(_ptp_config.value('input_546a61e333'))
d = c.data(1110)
N = struct.unpack_from('<H', d, 0)[0]
offs = []
i = 2
while i + 1 < len(d):
    v = struct.unpack_from('<H', d, i)[0]
    if offs and v <= offs[-1]:
        break
    offs.append(v)
    i += 2
print('N(first u16) =', N, ' offsets parsed =', len(offs), ' data starts at', offs[0] if offs else None)
terms = []
for k in range(len(offs) - 1):
    seg = d[offs[k]:offs[k + 1]]
    terms.append(E.decode(seg)[0])
tail = d[offs[-1]:]
tail = tail.rstrip(b'\x00')
terms.append(E.decode(tail)[0])
print('total terms =', len(terms))
print('term[0]  =', terms[0][:40])
print('term[3]  =', terms[3][:40])
print('term[145]=', terms[145][:40] if len(terms) > 145 else None)
VERIFY = _ptp_config.value('verify_f1a55d250e')
print('\n--- verify ---')
ok = bad = 0
for code, expect in sorted(VERIFY.items()):
    got = terms[code].split('、')[0] if code < len(terms) else '<out of range>'
    flag = 'OK ' if got == expect else '?? ' if expect == '？' else 'XX '
    if flag == 'OK ':
        ok += 1
    elif flag == 'XX ':
        bad += 1
    print('%s 0x%02X  expect=%-10s got=%s' % (flag, code, expect, got))
print('ok=%d mismatch=%d' % (ok, bad))
out = _ptp_config.value('input_ac508f9a7a')
with io.open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
    for k, t in enumerate(terms):
        head = t.split('、')[0]
        desc = t[len(head) + 1:] if len(t) > len(head) else ''
        f.write('%3d\t0x%02X\t%s\t%s\n' % (k, k, head, desc))
print('wrote', out)
