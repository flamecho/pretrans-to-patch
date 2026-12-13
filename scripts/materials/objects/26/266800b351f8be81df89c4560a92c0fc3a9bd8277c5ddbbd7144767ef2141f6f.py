import struct, sys
from swfedit import Bits, parse_tags

def font_info2(data, off):
    b = Bits(data, off)
    fid = b.u16()
    name = b.string()
    flags = b.u8()
    lang = b.u8()
    nl = b.u8()
    table = [b.u16() for _ in range(nl)]
    return dict(fid=fid, name=name, flags=flags, lang=lang, table=table)

def font2(data, off):
    b = Bits(data, off)
    fid = b.u16()
    flags = b.u8()
    lang = b.u8()
    nlen = b.u8()
    name = data[b.bytepos():b.bytepos() + nlen].decode('utf-8', 'replace')
    b.bitpos += nlen * 8
    nglyphs = b.u16()
    offs = [b.u16() for _ in range(nglyphs)]
    cto = b.u16()
    codes = [b.u16() for _ in range(nglyphs)]
    wide = flags & 8
    return dict(fid=fid, name=name, nglyphs=nglyphs, codes=codes, wide=bool(wide), offs=offs)

def define_text(data, off, ln, alpha=False):
    b = Bits(data, off)
    cid = b.u16()
    b.rect()
    hasAdd = b.read(1)
    hasRot = b.read(1)
    nb = b.read(5)
    if hasRot:
        for _ in range(4):
            b.read(nb)
    nb2 = b.read(5) if hasRot else nb
    for _ in range(2):
        b.read(nb2)
    b.align()
    b.bitpos += (4 if alpha else 3) * 8
    glyphBits = b.u8()
    advBits = b.u8()
    recs = []
    end = off + ln
    while b.bytepos() < end:
        tf = b.u8()
        if tf == 0:
            break
        fontid = b.u16() if tf & 8 else None
        if tf & 4:
            b.bitpos += (4 if alpha else 3) * 8
        yoff = b.s16() if tf & 2 else 0
        xoff = b.s16() if tf & 1 else 0
        h = b.u16()
        cnt = b.u8()
        glyphs = []
        for _ in range(cnt):
            g = b.read(glyphBits)
            a = b.read(advBits)
            glyphs.append((g, a))
        recs.append(dict(font=fontid, y=yoff, x=xoff, h=h, glyphs=glyphs))
    return dict(cid=cid, recs=recs)
if __name__ == '__main__':
    fn = sys.argv[1]
    data, tags = parse_tags(fn)
    fi = {}
    for code, off, ln in tags:
        if code == 62:
            f = font_info2(data, off)
            fi[f['fid']] = f
            print('FontInfo2', f['fid'], repr(f['name']), 'glyphs', len(f['table']), 'sample', f['table'][:24])
        elif code == 48:
            f = font2(data, off)
            print('Font2', f['fid'], repr(f['name']), f['nglyphs'], 'sample', f['codes'][:24])
