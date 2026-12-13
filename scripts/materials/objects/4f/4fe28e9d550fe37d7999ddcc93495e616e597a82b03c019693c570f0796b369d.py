raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_a77c69ec70'))
from cdar import CDAR
from haruka_extract import decode_text
c = CDAR(_ptp_config.value('input_c0f90f951f'))
for idx in (4004, 6003):
    raw = c.raw(idx)
    data = zlib.decompress(raw) if raw[0] == 120 else raw
    open(f"{_ptp_config.value('input_d2ecf7ce90')}{idx}.bin", 'wb').write(data)
    print(f'=== entry {idx}: {len(data)}B')
    k = data.find('鎌倉'.encode('cp932'))
    print('鎌倉 at', [hex(i) for i in range(len(data) - 3) if data[i:i + 4] == k.encode()][:8] if isinstance(k, bytes) else '')
    kk = '鎌倉'.encode('cp932')
    pos = data.find(kk)
    lo = max(0, pos - 160)
    hi = min(len(data), pos + 160)
    print('hex:', data[lo:hi].hex())
    print('dec:', decode_text(data[lo:hi]))
