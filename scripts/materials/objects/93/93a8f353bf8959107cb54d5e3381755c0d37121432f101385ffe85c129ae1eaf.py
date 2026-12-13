raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_e6432e9fc9'))
from nsac import Nsac
a = Nsac(open(_ptp_config.value('input_15435b7330'), 'rb').read())
d = a.read('font_Vita.nmf')
off = 16
zero1, s1, s2, zero2 = struct.unpack_from('<IIII', d, off)
off += 16
pf = d[off]
off += 1
u21 = d[off]
off += 1
u22 = struct.unpack_from('<H', d, off)[0]
off += 2
pal = struct.unpack_from('<H', d, off)[0]
off += 2
w = struct.unpack_from('<H', d, off)[0]
off += 2
h = struct.unpack_from('<H', d, off)[0]
off += 2
tn = struct.unpack_from('<H', d, off)[0]
off += 2
stride = struct.unpack_from('<I', d, off)[0]
off += 4
print('w,h,stride,pf,off', w, h, stride, hex(pf), off)

def write_png(path, width, height, rgb_rows):
    raw = b''.join((b'\x00' + row for row in rgb_rows))
    comp = zlib.compress(raw, 6)

    def chunk(typ, data):
        c = struct.pack('>I', len(data)) + typ + data
        return c + struct.pack('>I', zlib.crc32(typ + data) & 4294967295)
    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', comp)
    png += chunk(b'IEND', b'')
    open(path, 'wb').write(png)
rows = []
for y in range(h):
    base = off + y * w * 4
    row = bytearray()
    for x in range(w):
        av = d[base + x * 4 + 3]
        row += bytes((av, av, av))
    rows.append(bytes(row))
write_png(_ptp_config.value('input_af3f71295d'), w, h, rows)
print('wrote font_Vita.png', w, h)
