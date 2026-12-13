raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_8b2ff43bb1'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_271fafc740'))
p1 = bytes.fromhex('82a082a282a482a682a8')
p2 = bytes.fromhex('83418343834583478349')
hits = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    a = data.find(p1)
    bq = data.find(p2)
    if a >= 0 or bq >= 0:
        hits.append((i, len(data), a, bq))
print('SJIS kana-run hits:', len(hits))
for i, sz, a, bq in hits[:20]:
    print(f'entry {i}: {sz}B hira@{a} kata@{bq}')
    d = None
    raw = c.raw(i)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    pos = a if a >= 0 else bq
    print('   ctx:', d[max(0, pos - 20):pos + 80].decode('cp932', errors='replace')[:90])
