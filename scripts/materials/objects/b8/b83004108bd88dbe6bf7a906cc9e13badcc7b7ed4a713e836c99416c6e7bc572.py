import struct, sys, collections
from swfedit import Bits, parse_tags
from swffont2 import read_tag

def define_text(data, off, ln, alpha):
    b = Bits(data, off)
    cid = b.u16()
    b.rect()
    hasScale = b.read(1)
    ns = b.read(5)
    if hasScale:
        b.read(ns)
        b.read(ns)
    hasRot = b.read(1)
    nr = b.read(5)
    if hasRot:
        for _ in range(4):
            b.read(nr)
    nt = b.read(5)
    b.read(nt)
    b.read(nt)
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
            glyphs.append(g)
        recs.append(dict(font=fontid, h=h, glyphs=glyphs, x=xoff, y=yoff))
    return (cid, recs, glyphBits, advBits)
if __name__ == '__main__':
    data, tags = parse_tags(sys.argv[1])
    fonts = {}
    for code, off, ln in tags:
        if code in (48, 62, 75):
            f = read_tag(data, off, ln, code)
            fonts[f['fid']] = f
    stats = collections.Counter()
    maxg = {}
    texts = []
    for code, off, ln in tags:
        if code in (11, 33):
            try:
                cid, recs, gb, ab = define_text(data, off, ln, code == 33)
            except Exception as e:
                print('ERR', off, e)
                continue
            texts.append((off, cid, recs))
            for r in recs:
                if r['font']:
                    stats[r['font']] += len(r['glyphs'])
                    maxg[r['font']] = max(maxg.get(r['font'], 0), max(r['glyphs'], default=0))
    print('texts', len(texts))
    for fid, n in stats.most_common():
        f = fonts.get(fid)
        print(f"font {fid} glyphs {n} max {maxg[fid]} tablelen {(len(f['codes']) if f else None)} name {(f['name'] if f else None)!r}")
