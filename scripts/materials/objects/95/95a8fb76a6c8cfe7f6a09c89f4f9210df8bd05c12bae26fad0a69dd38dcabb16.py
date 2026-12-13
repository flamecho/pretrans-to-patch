"""Search all entries for kana readings of character names + list offset-table entries."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_1f6acc29d3'))
sys.path.insert(0, _ptp_config.value('input_e341e12509'))
from cdarx import CDAR
import emit_final as E
INV = {}
for c_, ch in E.TABLE.items():
    if ch:
        INV.setdefault(ch, bytes([c_]))
for c_, ch in E.SPECIAL.items():
    INV.setdefault(ch, bytes([c_]))

def enc(s):
    return b''.join((INV.get(ch) or ch.encode('cp932') for ch in s))
NAMES = ['てんま', 'よりひさ', 'いのり', 'しもん', 'たかみち', 'ともまさ', 'えいせん', 'やすあき', 'ふじひめ', 'あかね', 'みなもとのよりひさ', 'あべのやすあき', 'ふじわらのたかみち', 'たちばなのともまさ', 'ながれやましもん', 'もりむらてんま', 'あくらむ', 'いくてぃだーる']
PAT = [(n, enc(n)) for n in NAMES]
hits = {n: [] for n in NAMES}
c = CDAR(_ptp_config.value('input_734944afaf'))
tables = []
for i in range(c.count):
    try:
        d = c.data(i)
    except Exception:
        continue
    if len(d) < 8:
        continue
    for n, p in PAT:
        if p in d:
            hits[n].append((i, d.count(p)))
    offs = []
    k = 0
    while k + 1 < len(d):
        v = struct.unpack_from('<H', d, k)[0]
        if offs and v <= offs[-1]:
            break
        offs.append(v)
        k += 2
        if len(offs) > 800:
            break
    if 20 <= len(offs) <= 800 and offs and (offs[0] in (len(offs) * 2, len(offs) * 2 + 2)):
        tables.append((i, len(d), len(offs)))
print('--- name-kana hits ---')
for n, p in PAT:
    print('%-18s %-24s %s' % (n, p.hex(), hits[n][:8]))
print()
print('--- offset-table entries (%d) ---' % len(tables))
for t in tables[:40]:
    print('   entry %-5d len=%-9d n=%d' % t)
