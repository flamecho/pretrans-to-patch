raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, os
sys.path.insert(0, _ptp_config.value('input_afbaab6a6f'))
from cdar import CDAR
b = open(_ptp_config.value('input_278a4d4e53'), 'rb').read()
assets = {}
for l in b.decode('latin1').splitlines():
    if ',"' in l:
        h, n = l.split(',"', 1)
        try:
            assets[int(h.rstrip('U'), 16)] = n.replace('\\\\', '\\').rstrip('"')
        except:
            pass
c = CDAR(_ptp_config.value('input_190d9fea26'))
os.makedirs(_ptp_config.value('input_1f3f599c4f'), exist_ok=True)
got = 0
for i in range(c.count):
    n = assets.get(c.hashes[i])
    if not n:
        continue
    e = n.split('.')[-1].lower()
    if e in ('bin', 'dat') and (n.startswith('d\\') or n in ('EVENT.DAT', 'OMSG.DAT', 'BTLMSG.DAT', 'defont16.bin', 'palette.bin')):
        raw = c.raw(i)
        data = zlib.decompress(raw) if raw[0] == 120 else raw
        fn = _ptp_config.value('input_49970fde8f') + n.replace('\\', '_')
        open(fn, 'wb').write(data)
        print(f'{n}: entry {i}, {len(data)}B, head {data[:24].hex()}')
        got += 1
print('got', got)
