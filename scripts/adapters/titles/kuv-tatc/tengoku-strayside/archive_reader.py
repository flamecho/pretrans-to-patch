"""Read the title-verified RSON/RZ memory archive; no filesystem extraction."""
import struct, re, zlib

def archive(index, body):
    d=index.read_bytes();data=body.read_bytes()
    assert d[:4]==b'RSON' and struct.unpack_from('<I',d,4)[0]==len(d)
    entries=[];pos=0x15
    while d[pos:pos+2]==b'\xc8\x02':
        kind=d[pos+2]
        assert kind in (0x20,0x30)
        fmt='<II' if kind==0x20 else '<HH'
        off,size=struct.unpack_from(fmt,d,pos+3)
        entries.append((off,size));pos+=3+struct.calcsize(fmt)
        if d[pos]==0:pos+=1
        else:break
    names=[]
    for m in re.finditer(b'\x88',d[pos:]):
        p=pos+m.start();length=d[p+1]
        try:s=d[p+2:p+2+length].decode('utf-16-le')
        except UnicodeError:continue
        if s.startswith('/'):names.append(s.lstrip('/'))
    assert len(entries)==len(names) and len(set(names))==len(names)
    spans=sorted((off,off+size) for off,size in entries)
    assert spans[0][0]==0 and spans[-1][1]==len(data)
    assert all(a[1]==b[0] for a,b in zip(spans,spans[1:]))
    result={}
    for name,(off,size) in zip(names,entries):
        raw=data[off:off+size]
        if raw[:2]==b'RZ':
            z=zlib.decompressobj();raw=z.decompress(raw[6:])+z.flush()
            assert z.eof and not z.unused_data and not z.unconsumed_tail
        result[name]=raw
    return result
