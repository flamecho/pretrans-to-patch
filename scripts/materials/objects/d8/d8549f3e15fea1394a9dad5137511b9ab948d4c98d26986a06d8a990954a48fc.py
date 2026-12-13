"""GXT(Koei) 8bpp 位图渲染 -> PNG (用于辨认字体)"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, zlib, struct, sys
spec = importlib.util.spec_from_file_location('g', _ptp_config.value('input_a00a5bb043'))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
ents = dict(g.gen(open(g.PATH, 'rb').read(), 'root'))

def png_gray(path, W, H, buf):

    def ch(t, dd):
        return struct.pack('>I', len(dd)) + t + dd + struct.pack('>I', zlib.crc32(t + dd) & 4294967295)
    png = b'\x89PNG\r\n\x1a\n'
    png += ch(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 0, 0, 0, 0))
    png += ch(b'IDAT', zlib.compress(bytes(buf), 9))
    png += ch(b'IEND', b'')
    open(path, 'wb').write(png)

def render_gxt(name, off, rows, W, scale, out, invert=True):
    d = ents[name]
    raw = bytearray()
    for y in range(rows * scale):
        raw.append(0)
        sy = y // scale
        row = d[off + sy * W:off + (sy + 1) * W]
        for x in range(W * scale):
            v = row[min(x // scale, W - 1)]
            if invert:
                v = 255 - v
            raw.append(v)
    png_gray(out, W * scale, rows * scale, raw)
    print('wrote', out, W * scale, rows * scale)
if __name__ == '__main__':
    name = sys.argv[1]
    off = int(sys.argv[2])
    rows = int(sys.argv[3])
    W = int(sys.argv[4])
    scale = int(sys.argv[5])
    out = sys.argv[6]
    render_gxt(name, off, rows, W, scale, out)
