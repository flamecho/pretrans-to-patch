raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections
sys.path.insert(0, _ptp_config.value('input_060eecad27'))
from cdar import CDAR
b = open(_ptp_config.value('input_8cd7a84e9e'), 'rb').read()
assets = {}
for l in b.decode('latin1').splitlines():
    if ',"' in l:
        h, n = l.split(',"', 1)
        try:
            assets[int(h.rstrip('U'), 16)] = n.replace('\\\\', '\\').rstrip('"')
        except:
            pass
c = CDAR(_ptp_config.value('input_3b039f034a'))
byname = collections.Counter()
rows = []
for i in range(c.count):
    n = assets.get(c.hashes[i], '???')
    byname[n.split('.')[-1].lower()] += 1
    if not n.endswith(('.tm2', '.efps', '.ftx')):
        raw = c.raw(i)
        try:
            data = zlib.decompress(raw) if raw[0] == 120 else raw
        except Exception:
            data = b''
        rows.append((i, n, len(data), data[:8].hex() if data else ''))
print(byname.most_common())
print()
for i, n, sz, h in rows:
    print(f'entry {i}: {n} {sz}B {h}')
