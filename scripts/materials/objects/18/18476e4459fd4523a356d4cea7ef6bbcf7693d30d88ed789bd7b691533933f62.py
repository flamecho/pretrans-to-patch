raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_91b6a1b671'), 'rb').read()
start = 11824
hits = {}
for val in (198, 199, 200, 201, 202, 203):
    b = struct.pack('<I', val)
    i = start
    occ = []
    while True:
        i = d.find(b, i)
        if i < 0:
            break
        occ.append(i)
        i += 1
    hits[val] = occ
    print(f'val {val}: {len(occ)} u32-hits at {[hex(x) for x in occ[:12]]}')
