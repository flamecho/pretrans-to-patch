raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct, hashlib
sys.path.insert(0, _ptp_config.value('input_0c4b84eee1'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_7559293432'))
b = open(_ptp_config.value('input_d0e186e06d'), 'rb').read()
assets = {}
for l in b.decode('latin1').splitlines():
    if ',"' in l:
        h, n = l.split(',"', 1)
        try:
            assets[int(h.rstrip('U'), 16)] = n.replace('\\\\', '\\').rstrip('"')
        except:
            pass
res = {}
for i in range(c.count):
    o, d, s = c.entries[i]
    if s != 731200:
        continue
    n = assets.get(c.hashes[i], '?')
    data = c.data(i)
    version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', data, 4)
    u16 = struct.unpack_from('<6H', data, 16)
    print(f'{n}: entry {i} tex {texCount} fmt {u16[3]:#06x} h {u16[4]} w {u16[5]} p8 {p8c} md5 {hashlib.md5(data).hexdigest()[:8]}')
