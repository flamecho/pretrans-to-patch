from pathlib import Path
import collections,struct,hashlib,json,re
import os
base=Path(os.environ['HADAKA_FD_INPUT'])
pack=(base/'GameData.Pack').open('rb')
assert pack.read(8)==struct.pack('<4sI',b'KCAP',8340)
entries={raw.split(b'\0')[0].decode('cp932'):(offset,size,first,second,flag) for raw,first,second,offset,size,flag in struct.iter_unpack('<64s5I',pack.read(8340*84))}
assert len(entries)==8340
def rawdata(name):
    offset,size=entries[name][:2]
    pack.seek(offset)
    return pack.read(size)
blocks=[data[start:start+65536] for name in entries if name.endswith('.TGA') for data in [rawdata(name)] for start in range(0,len(data)-65535,65536)]
mask=bytes(collections.Counter(column).most_common(1)[0][0]^(0 if index%4==1 else 255) for index,column in enumerate(zip(*blocks)))
mask=mask[:18]+bytes(value^(0 if index%4==1 else 255) for index,value in enumerate(rawdata('FONT\\FONT_16.TGA')[18:65536],18))
def read(name):
    data=rawdata(name)
    key=(mask*(len(data)//65536+1))[:len(data)]
    return (int.from_bytes(data,'little')^int.from_bytes(key,'little')).to_bytes(len(data),'little')

def strings(name):
    data=read(name)
    pos=4
    for index in range(int.from_bytes(data[:4],'little')):
        size=struct.unpack_from('<I',data,pos)[0]
        yield pos,data[pos+4:pos+4+size].decode('cp932').rstrip('\r\n')
        pos+=4+size
    assert pos==len(data),(name,pos,len(data))

def messages():
    data=read('MSGFILE.BIN')
    pos=0
    for index in range(int.from_bytes(data[-4:],'little')):
        size=struct.unpack_from('<H',data,pos)[0]
        raw=data[pos+2:pos+2+size]
        assert raw.endswith(b'\r\n'),(pos,size,raw[:30])
        yield pos,raw[:-2].decode('cp932')
        pos+=size+2
    assert pos==len(data)-4
