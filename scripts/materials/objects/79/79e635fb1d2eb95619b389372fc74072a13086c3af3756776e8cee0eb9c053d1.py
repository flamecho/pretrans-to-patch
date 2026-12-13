raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib
d = open(_ptp_config.value('input_c988f90a60'), 'rb').read()
import sys
sys.path.insert(0, _ptp_config.value('input_e1b7be162d'))
from nsac import Nsac
a = Nsac(open(_ptp_config.value('input_fc3901245e'), 'rb').read())
f = a.read('font_Vita.nmf')
w, h, off = (1024, 3456, 48)

def write_png(path, width, height, rows):
    raw = b''.join((b'\x00' + row for row in rows))
    comp = zlib.compress(raw, 6)

    def chunk(typ, data):
        c = struct.pack('>I', len(data)) + typ + data
        return c + struct.pack('>I', zlib.crc32(typ + data) & 4294967295)
    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', comp)
    png += chunk(b'IEND', b'')
    open(path, 'wb').write(png)

def crop(y0, y1, x0, x1, path):
    rows = []
    for y in range(y0, y1):
        base = off + y * w * 4
        row = bytearray()
        for x in range(x0, x1):
            av = f[base + x * 4 + 3]
            row += bytes((av, av, av))
        rows.append(bytes(row))
    write_png(path, x1 - x0, y1 - y0, rows)
    print('wrote', path, x1 - x0, y1 - y0)
crop(0, 160, 0, 512, _ptp_config.value('input_fcb4cb4da7'))
crop(0, 160, 512, 1024, _ptp_config.value('input_765d96451e'))
