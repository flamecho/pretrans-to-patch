raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct, hashlib
sys.path.insert(0, _ptp_config.value('input_560dc62212'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_a90b6718dc'))
b = open(_ptp_config.value('input_26fb51429c'), 'rb').read()
assets = {}
for l in b.decode('latin1').splitlines():
    if ',"' in l:
        h, n = l.split(',"', 1)
        try:
            assets[int(h.rstrip('U'), 16)] = n.replace('\\\\', '\\').rstrip('"')
        except:
            pass
for i in range(c.count):
    n = assets.get(c.hashes[i], '?')
    if n.split('.')[-1].lower() in ('bin', 'dat', 'lst', 'msg') and (not n.endswith(('.tm2', '.efps', '.ftx'))):
        data = c.data(i)
        version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', data, 4)
        u16 = struct.unpack_from('<6H', data, 16)
        print(f'{n}: entry {i} {len(data)}B tex {texCount} fmt {u16[3]:#06x} h {u16[4]} w {u16[5]} p8 {p8c} md5 {hashlib.md5(data).hexdigest()[:8]}')
