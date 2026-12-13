raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, 'tools')
from iso9660 import ISO
iso = ISO('_src_hetalia/hetalia.iso')
BASE = 65696 * 2048

def rd(off, n):
    iso.f.seek(BASE + off)
    return iso.f.read(n)
cnt = struct.unpack_from('<I', rd(0, 16), 8)[0]
tab = rd(16, 32 * cnt)
ents = {}
for i in range(cnt):
    r = tab[i * 32:(i + 1) * 32]
    nm = r[:24].split(b'\x00')[0].decode('latin1')
    sz, off = struct.unpack_from('<II', r, 24)
    ents[nm] = (sz, off)
sz, off = ents['JPN0_A_A.DAT']
d = rd(off, sz)
print('hdr', struct.unpack_from('<III', d, 0), 'len', len(d))
out = b''
p = 12
while p < len(d):
    dobj = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        chunk = dobj.decompress(d[p:])
    except Exception as e:
        print('err at', p, e)
        break
    out += chunk
    used = len(d[p:]) - len(dobj.unused_data)
    print('member at', p, 'used', used, 'out', len(chunk), 'eof', dobj.eof)
    if used <= 0:
        break
    p += used
print('total out', len(out))
open(_ptp_config.value('input_a838fb47c3'), 'wb').write(out)
for i in range(0, 256, 16):
    row = out[i:i + 16]
    print('%06x  %s  %s' % (i, ' '.join(('%02x' % b for b in row)), ''.join((chr(b) if 32 <= b < 127 else '.' for b in row))))
