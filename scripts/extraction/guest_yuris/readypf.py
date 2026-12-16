import hashlib,struct,zlib,zipfile,json,re,collections
from pathlib import Path
title='[PC-JP]迷い込んだゲストは？'
import os
source=Path(os.environ['GUEST_YURIS_INPUT'])
def sha(data):return hashlib.sha256(data).hexdigest()
def unpack(filename):
    path=source/filename
    with zipfile.ZipFile(path,metadata_encoding='cp932') as archive:
        files=[dict(name=item.filename,size=item.file_size,crc=item.CRC) for item in archive.infolist()]
        blob=archive.read(next(name for name in archive.namelist() if name.endswith('ysbin.ypf')))
    version,count,end=struct.unpack_from('<III',blob,4)
    cursor=32
    members=[]
    output={}
    for index in range(count):
        choices=[]
        for length in [{237:18,236:13,240:15}[blob[cursor+4]]]:
            pos=cursor+5+length
            if blob[pos:pos+2] not in (b'\0\1',b'\0\0'):continue
            size,stored,offset,check=struct.unpack_from('<IIII',blob,pos+2)
            if end<=offset and offset+stored<=len(blob) and stored>0:choices.append((length,pos,size,stored,offset,check))
        assert len(choices)==1,(cursor,choices,blob[cursor:cursor+50].hex())
        length,pos,size,stored,offset,check=choices[0]
        name=bytes(byte^255 for byte in blob[cursor+5:pos]).decode('cp932')
        packed=blob[offset:offset+stored]
        data=packed
        if blob[pos+1]:
            stream=zlib.decompressobj();data=stream.decompress(packed);assert stream.eof and not stream.unused_data
        assert len(data)==size and name not in output
        output[name]=data
        members.append(dict(name=name,offset=offset,size=size,stored=stored,check=check,sha256=sha(data),magic=data[:4].hex()))
        cursor=pos+18
    extents=sorted(set((item['offset'],item['offset']+item['stored']) for item in members))
    assert cursor==end==extents[0][0] and extents[-1][1]<=len(blob) and all(left[1]<=right[0] for left,right in zip(extents,extents[1:]))
    return output,dict(zip=filename,sha256=sha(path.read_bytes()),files=files,ypf_sha256=sha(blob),version=version,members=members)
base,original=unpack('mayo_1.00.zip')
full,patched=unpack('mayo_syu.zip')
if __name__=='__main__':
    print([name for name in full if full[name]!=base.get(name)])
    for name,data in sorted(full.items()):
        if data[:4]!=b'YSTB' or name.endswith('00000.ybn'):print(name,len(data),data[:65].hex())
    print(collections.Counter(data[:8] for data in full.values()).most_common(4))
