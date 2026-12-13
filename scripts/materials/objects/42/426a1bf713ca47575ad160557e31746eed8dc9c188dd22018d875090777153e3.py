raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_5f9f85dc10'))
from cdar import CDAR
b = open(_ptp_config.value('input_d2df9c2a5e'), 'rb').read()
lines = b.decode('latin1').splitlines()
assets = {}
for l in lines:
    if ',"' in l:
        h, n = l.split(',"', 1)
        n = n.replace('\\\\', '\\')
        try:
            hv = int(h.rstrip('U'), 16)
        except:
            continue
        assets[hv] = n
print('assets parsed:', len(assets))
c = CDAR(_ptp_config.value('input_f0b08d5089'))
matched = 0
msg_entries = []
for i in range(c.count):
    hv = c.hashes[i]
    if hv in assets:
        matched += 1
        n = assets[hv]
        if n.lower().endswith('.msg'):
            msg_entries.append((i, n))
print('hash-matched:', matched, '/', c.count)
print('MSG entries:')
import os
os.makedirs(_ptp_config.value('input_33df9b1d36'), exist_ok=True)
for i, n in msg_entries:
    raw = c.raw(i)
    data = zlib.decompress(raw) if raw[0] == 120 else raw
    fn = _ptp_config.value('input_a940e30727') + n.replace('\\', '_')
    open(fn, 'wb').write(data)
    print(f'  entry {i}: {n} -> {len(data)}B  head {data[:24].hex()}')
