"""The glossary entry layout is:
    head_part1 0a [0x20*  head_part2] 0a description ...

A 0x0a followed by a run of 0x20 (indent) means the HEADWORD CONTINUES.
List every entry that has such an indent, with the reconstructed headword.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_52e7961009'))
from cdarx import CDAR
import emit_v7 as E
c = CDAR(_ptp_config.value('input_bf606e1518'))
d = c.data(1110)
offs = []
i = 2
while i + 1 < len(d):
    v = struct.unpack_from('<H', d, i)[0]
    if offs and v <= offs[-1]:
        break
    offs.append(v)
    i += 2

def parse(seg):
    parts = seg.split(b'\n')
    head = parts[0]
    k = 1
    while k < len(parts) and parts[k].startswith(b' '):
        head += parts[k].lstrip(b' ')
        k += 1
    rest = b'\n'.join(parts[k:])
    return (head, rest)
n_ind = 0
for k in range(len(offs)):
    a = offs[k]
    b = offs[k + 1] if k + 1 < len(offs) else len(d)
    seg = d[a:b]
    head, rest = parse(seg)
    short = E.decode(seg.split(b'\n')[0])[0]
    full = E.decode(head)[0]
    if full != short:
        n_ind += 1
        print('0x%02X  part1=%-12s full=%-16s  desc=%s' % (k, short, full, E.decode(rest)[0].replace('\n', '')[:44]))
print()
print('entries whose headword continues:', n_ind)
