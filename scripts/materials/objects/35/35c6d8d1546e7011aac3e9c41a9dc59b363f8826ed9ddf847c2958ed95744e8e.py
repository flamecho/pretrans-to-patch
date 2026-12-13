import struct
from swfedit import Bits, parse_tags

def iter_tags(d, pos, end):
    while pos + 2 <= end:
        th = struct.unpack_from('<H', d, pos)[0]
        pos += 2
        code = th >> 6
        ln = th & 63
        if ln == 63:
            ln = struct.unpack_from('<I', d, pos)[0]
            pos += 4
        yield (code, pos, ln)
        pos += ln

def walk(d, pos, end, sprites):
    """Parse a tag stream; return (frames, labels). Frames = list of (dict depth->charId, label)."""
    frames = []
    cur = {}
    label = None
    for code, off, ln in iter_tags(d, pos, end):
        if code == 1:
            frames.append((dict(cur), label))
            label = None
        elif code == 26:
            b = Bits(d, off)
            fl = b.u8()
            depth = b.u16()
            ch = b.u16() if fl & 2 else None
            cur[depth] = ch if ch is not None else cur.get(depth)
        elif code == 70:
            b = Bits(d, off)
            fl = b.u8()
            fl2 = b.u8()
            depth = b.u16()
            if fl2 & 16:
                b.string()
            b.u16()
            b.u16()
            ch = b.u16() if fl & 2 else None
            cur[depth] = ch if ch is not None else cur.get(depth)
        elif code == 28:
            depth = struct.unpack_from('<H', d, off)[0]
            cur.pop(depth, None)
        elif code == 43:
            label = d[off:off + ln].split(b'\x00')[0].decode('utf8', 'replace')
        elif code == 39:
            sid, nframes = struct.unpack_from('<HH', d, off)
            f2, l2 = walk(d, off + 4, off + ln, sprites)
            sprites[sid] = f2
    frames.append((dict(cur), label))
    return (frames, None)

def load(fn='main.swf'):
    d, tags = parse_tags(fn)
    sprites = {}
    frames, _ = walk(d, 0, 0, sprites)
    start = tags[0][1] - 2 if tags else 0
    root, _ = walk(d, start, len(d), sprites)
    return (d, tags, sprites, root)
if __name__ == '__main__':
    d, tags, sprites, root = load()
    print('sprites', len(sprites), 'root frames', len(root))
    for i, (fr, lb) in enumerate(root[:8]):
        print(i, lb, len(fr), sorted((v for v in fr.values() if v))[:8])
