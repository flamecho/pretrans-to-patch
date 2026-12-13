raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct, os
sys.path.insert(0, _ptp_config.value('input_9bb389f270'))
from cdar import CDAR
b = open(_ptp_config.value('input_936e799f80'), 'rb').read()
assets = {}
for l in b.decode('latin1').splitlines():
    if ',"' in l:
        h, n = l.split(',"', 1)
        try:
            assets[int(h.rstrip('U'), 16)] = n.replace('\\\\', '\\')
        except:
            pass
c = CDAR(_ptp_config.value('input_f44954353a'))
os.makedirs(_ptp_config.value('input_9c7bbade4e'), exist_ok=True)
want = [n for n in assets.values() if n.split('.')[-1].lower() in ('bin', 'dat') and (n.startswith('d\\') or n in ('EVENT.DAT', 'OMSG.DAT', 'BTLMSG.DAT', 'defont16.bin', 'palette.bin'))]
for i in range(c.count):
    n = assets.get(c.hashes[i])
    if n in want:
        raw = c.raw(i)
        data = zlib.decompress(raw) if raw[0] == 120 else raw
        fn = _ptp_config.value('input_86e042ccd9') + n.replace('\\', '_')
        open(fn, 'wb').write(data)
        print(f'{n}: entry {i}, {len(data)}B, head {data[:32].hex()}')
