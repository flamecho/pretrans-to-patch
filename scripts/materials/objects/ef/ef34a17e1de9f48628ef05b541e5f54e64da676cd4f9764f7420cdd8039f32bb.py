import struct, sys
from swfedit import Bits, parse_tags

def read_tag(data, off, ln, code):
    if code in (48, 75):
        b = Bits(data, off)
        fid = b.u16()
        flags = b.u8()
        lang = b.u8()
        nlen = b.u8()
        name = data[b.bytepos():b.bytepos() + nlen].decode('utf-8', 'replace')
        b.bitpos += nlen * 8
        ng = b.u16()
        offs = [b.u16() for _ in range(ng)]
        cto = b.u16()
        wide = bool(flags & 8)
        cpos = off + cto
        codes = []
        if wide:
            codes = list(struct.unpack_from('<%dH' % ng, data, cpos))
        else:
            codes = list(data[cpos:cpos + ng])
        return dict(fid=fid, name=name, ng=ng, codes=codes, wide=wide, flags=flags, kind=code)
    if code == 62:
        b = Bits(data, off)
        fid = b.u16()
        nlen = b.u8()
        name = data[b.bytepos():b.bytepos() + nlen].decode('utf-8', 'replace')
        b.bitpos += nlen * 8
        flags = b.u8()
        lang = b.u8()
        ng = b.u8()
        wide = bool(flags & 8)
        w = 2 if wide else 1
        avail = ln - (b.bytepos() - off)
        n = min(ng, avail // w)
        codes = []
        for i in range(n):
            if wide:
                codes.append(b.u16())
            else:
                codes.append(b.u8())
        return dict(fid=fid, name=name, ng=ng, codes=codes, wide=wide, flags=flags, kind=code, extra=avail - n * w)
    return None
if __name__ == '__main__':
    data, tags = parse_tags(sys.argv[1])
    for code, off, ln in tags:
        if code in (48, 62, 75):
            f = read_tag(data, off, ln, code)
            print(f"tag{code} id={f['fid']} {f['name']!r} ng={f['ng']} wide={f['wide']} got={len(f['codes'])} extra={f.get('extra')}")
            print('   ', ''.join((chr(c) if 32 <= c < 127 else f'\\u{c:04x}' for c in f['codes'][:70])))
