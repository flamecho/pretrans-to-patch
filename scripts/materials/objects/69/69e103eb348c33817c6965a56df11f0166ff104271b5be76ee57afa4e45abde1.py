"""Hunt for the macro table: search DATA.BIN entries + eboot for game-encoded strings."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_a93ccf3e60'))
sys.path.insert(0, _ptp_config.value('input_93301a3d9b'))
from cdarx import CDAR
import emit_v3 as E
INV = {}
for c, ch in E.TABLE.items():
    if ch:
        INV.setdefault(ch, bytes([c]))
for c, ch in E.SPECIAL.items():
    INV.setdefault(ch, bytes([c]))
INV['、'] = b'\x06'

def enc(s):
    out = b''
    miss = []
    for ch in s:
        if ch in INV:
            out += INV[ch]
        else:
            try:
                out += ch.encode('cp932')
            except Exception:
                miss.append(ch)
    return (out, miss)
TESTS = ['思い出', '来', '参', '照', '仕', '姿', 'さすが', '居', '明', '困', '始', '聞', '決', 'や']
c = CDAR(_ptp_config.value('input_33fa9babe4'))
print('entries', c.count)
eb = open(_ptp_config.value('input_4d818c1540'), 'rb').read()
for t in TESTS:
    b, miss = enc(t)
    hits = []
    for i in range(c.count):
        try:
            d = c.data(i)
        except Exception:
            continue
        if b in d:
            hits.append(i)
    print('%-6s enc=%-18s missing=%-8s entries=%s  eboot=%d' % (t, b.hex(), miss, hits[:10], eb.count(b)))
