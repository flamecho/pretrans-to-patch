"""Aligned byte parse of the script: show every occurrence of specific SJIS pairs
in full decoded context (no misalignment artifacts)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_6b0c107e99'))
sys.path.insert(0, _ptp_config.value('input_4cc20447a3'))
from cdarx import CDAR
import emit_v3 as E
TARGETS = [bytes.fromhex(h) for h in (sys.argv[1].split(',') if len(sys.argv) > 1 else ['8483'])]
LIM = int(sys.argv[2]) if len(sys.argv) > 2 else 40
c = CDAR(_ptp_config.value('input_afc18308ea'))
d = c.data(2087)

def parse(b):
    """yield (pos, kind, value) - kind: 'C' char, 'X' raw byte."""
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x) and m + 1 < n:
            try:
                ch = b[m:m + 2].decode('cp932')
                yield (m, 'C', ch, 2)
                m += 2
                continue
            except Exception:
                pass
        yield (m, 'X', x, 1)
        m += 1

def render(b):
    out = []
    for pos, kind, val, ln in parse(b):
        if kind == 'C':
            out.append(val)
        else:
            x = val
            if x == 126:
                out.append('§')
            elif x in E.TABLE and E.TABLE[x]:
                out.append(E.TABLE[x])
            elif x in E.SPECIAL:
                out.append(E.SPECIAL[x])
            else:
                out.append('‹%02x›' % x)
    return ''.join(out)
for t in TARGETS:
    print('#' * 72)
    print('### target', t.hex())
    n = 0
    for pos, kind, val, ln in parse(d):
        if kind != 'C' or ln != 2:
            continue
        if d[pos:pos + 2] != t:
            continue
        seg = d[max(0, pos - 20):pos + 26]
        print('  @%-7d %s' % (pos, render(seg)))
        n += 1
        if n >= LIM:
            break
    print('  shown', n)
