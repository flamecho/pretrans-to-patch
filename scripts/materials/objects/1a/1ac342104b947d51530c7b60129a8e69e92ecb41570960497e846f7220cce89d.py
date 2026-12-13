raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, 'tools')
from iso9660 import ISO
iso = ISO('_src_hetalia/hetalia.iso')
BASE = 65696 * 2048

def rd(off, n):
    iso.f.seek(BASE + off)
    return iso.f.read(n)
cnt = struct.unpack_from('<I', rd(0, 16), 8)[0]
tab = rd(16, 32 * cnt)
ents = []
for i in range(cnt):
    r = tab[i * 32:(i + 1) * 32]
    nm = r[:24].split(b'\x00')[0].decode('latin1')
    sz, off = struct.unpack_from('<II', r, 24)
    ents.append((nm, sz, off))
print('count', cnt, 'table_end', 16 + 32 * cnt)
print('last', ents[-3:])
mx = max((o + s for _, s, o in ents))
print('max end', mx, 'filesize', 884342784)
for nm, sz, off in ents:
    if nm == 'JPN.MPB':
        d = rd(off, sz)
        open(_ptp_config.value('input_552fad5e61'), 'wb').write(d)
        print('JPN', off, sz, d[:64])
    if nm == 'FRA.MPB':
        d = rd(off, sz)
        open(_ptp_config.value('input_00054ed0f2'), 'wb').write(d)
        print('FRA', off, sz, d[:64])
