raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, 'tools')
from iso9660 import ISO
iso = ISO('_src_hetalia/hetalia.iso')

def find(rec, path):
    parts = [p.upper() for p in path.strip('/').split('/')]
    cur = rec
    for p in parts:
        for e in iso.entries(cur):
            nm = str(e['name']).rstrip(';1').upper()
            if nm == p:
                cur = e
                break
        else:
            raise SystemExit('not found ' + p)
    return cur
e = find(iso.root, 'PSP_GAME/USRDIR/DATA.DAT')
print(e)
iso.f.seek(e['lba'] * 2048)
d = iso.f.read(65536)
open(_ptp_config.value('input_b105c48015'), 'wb').write(d)
for i in range(0, 512, 16):
    row = d[i:i + 16]
    print('%08x  %s  %s' % (i, ' '.join(('%02x' % b for b in row)), ''.join((chr(b) if 32 <= b < 127 else '.' for b in row))))
