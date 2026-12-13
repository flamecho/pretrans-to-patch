"""把 G1T 的所有贴图拼成总览图 (黑底白字, 按亮度)"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, zlib, struct, sys
spec = importlib.util.spec_from_file_location('g', _ptp_config.value('input_b36268770b'))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
ents = dict(g.gen(open(g.PATH, 'rb').read(), 'root'))

def png_write(path, W, H, raw_gray):

    def ch(t, dd):
        return struct.pack('>I', len(dd)) + t + dd + struct.pack('>I', zlib.crc32(t + dd) & 4294967295)
    png = b'\x89PNG\r\n\x1a\n'
    png += ch(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 0, 0, 0, 0))
    png += ch(b'IDAT', zlib.compress(bytes(raw_gray), 9))
    png += ch(b'IEND', b'')
    open(path, 'wb').write(png)

def sheet(name, out, cols=None, scale=1):
    d = ents[name]
    _, cnt, texs = g.parse_g1t(d)
    Wt = Ht = 128
    cols = cols or max(1, int(cnt ** 0.5))
    rows = (cnt + cols - 1) // cols
    CW = Wt * scale
    CH = Ht * scale
    W = cols * CW
    H = rows * CH
    tiles = []
    for i in range(cols * rows):
        buf = bytearray(b'\x00' * (CW * CH))
        if i < len(texs):
            fmt, w, h, data, swz = texs[i]
            if data:
                rgba = g.decode_dxt(data, w, h, bc3=fmt in (8, 18))
                for y in range(CH):
                    sy = min(y // scale, h - 1)
                    base = sy * w * 4
                    o = y * CW
                    for x in range(CW):
                        sx = min(x // scale, w - 1)
                        v = rgba[base + sx * 4]
                        buf[o + x] = v
        tiles.append(buf)
    raw = bytearray()
    for ry in range(rows):
        rowsel = tiles[ry * cols:(ry + 1) * cols]
        for y in range(CH):
            raw.append(0)
            for t in rowsel:
                raw += t[y * CW:(y + 1) * CW]
    png_write(out, W, H, raw)
    print('wrote', out, W, H)
if __name__ == '__main__':
    sheet('root#02428', _ptp_config.value('input_35752db62a'), cols=9, scale=2)
    sheet('root#00102', _ptp_config.value('input_b6aca958b3'), cols=2, scale=3)
