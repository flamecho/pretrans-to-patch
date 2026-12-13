"""Dump all 146 glossary entries: index, kana headword, and the full description."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_499757cb03'))
sys.path.insert(0, _ptp_config.value('input_23c744e00e'))
from cdarx import CDAR
import emit_v7 as E
c = CDAR(_ptp_config.value('input_946d01fc6e'))
d = c.data(1110)
offs = []
i = 2
while i + 1 < len(d):
    v = struct.unpack_from('<H', d, i)[0]
    if offs and v <= offs[-1]:
        break
    offs.append(v)
    i += 2
for k in range(len(offs)):
    a = offs[k]
    b = offs[k + 1] if k + 1 < len(offs) else len(d)
    s = E.decode(d[a:b])[0].replace('\n', '')
    head = E.VT[k]
    body = s[len(head):].lstrip(' ')
    print('0x%02X|%s|%s' % (k, head, body))
