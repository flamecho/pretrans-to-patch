raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_931625f8e0'))
from cdar import CDAR
path = _ptp_config.value('input_961beb985f')
c = CDAR(path)
print('entries', c.count)

def jp_ratio(bs):
    n = len(bs)
    if n == 0:
        return 0
    good = 0
    i = 0
    while i < n:
        b = bs[i]
        if 129 <= b <= 159 or 224 <= b <= 239:
            good += 2
            i += 2
        elif 161 <= b <= 223 or 32 <= b < 127:
            good += 1
            i += 1
        else:
            i += 1
    return good / max(n, 1)
cands = []
for i in range(c.count):
    o, d, s = c.entries[i]
    if s == 0 or s > 400000 or s < 2000:
        continue
    c.f.seek(o)
    blob = c.f.read(s)
    if not (len(blob) >= 2 and blob[0] == 120):
        continue
    try:
        data = zlib.decompress(blob)
    except Exception:
        continue
    parts = [p for p in data.split(b'\x00') if p]
    if len(parts) < 150:
        continue
    ok = 0
    for p in parts[:400]:
        if 0 < len(p) <= 40 and jp_ratio(p) > 0.6:
            ok += 1
    if ok > 100:
        cands.append((i, len(data), len(parts), ok))
        print('CAND', i, 'decomp', len(data), 'parts', len(parts), 'ok', ok, flush=True)
print('total cands', len(cands))
