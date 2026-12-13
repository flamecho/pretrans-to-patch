raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_3c7f0a46f7'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_0f2d3ed695'))
b = open(_ptp_config.value('input_65f95067b2'), 'rb').read()
assets = {}
for l in b.decode('latin1').splitlines():
    if ',"' in l:
        h, n = l.split(',"', 1)
        try:
            assets[int(h.rstrip('U'), 16)] = n.replace('\\\\', '\\').rstrip('"')
        except:
            pass
targets = {}
for i in range(c.count):
    n = assets.get(c.hashes[i])
    if n and len(n) > 0:
        raw = c.raw(i)
        data = zlib.decompress(raw) if raw[0] == 120 else raw
        if len(data) == 731200:
            targets[n] = (i, data)
for n, (i, data) in targets.items():
    version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', data, 4)
    row = data[32:64]
    eo, eds = struct.unpack_from('<ii', row, 0)
    u16 = struct.unpack_from('<6H', row, 16)
    print(f'{n}: entry {i} tex {texCount} fmt {u16[3]:#06x} h {u16[4]} w {u16[5]} eds {eds} p8 {p8c}')
import hashlib
h0 = None
for n, (i, data) in targets.items():
    h = hashlib.md5(data).hexdigest()[:8]
    print(n, h)
