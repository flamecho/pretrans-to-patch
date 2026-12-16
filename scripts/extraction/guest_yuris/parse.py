from readypf import *
data=full[r'ysbin\yst_list.ybn'];paths={};cursor=12
for number in range(124):
    ident,length=struct.unpack_from('<II',data,cursor);cursor+=8
    paths[ident]=data[cursor:cursor+length].decode('cp932');cursor+=length+16
assert cursor==len(data)
blocks={int(name[-9:-4]):blob for name,blob in full.items() if blob[:4]==b'YSTB'}
def phase(blob):
    start=40+struct.unpack_from('<I',blob,12)[0]
    return blob[start:start+4]
mask=collections.Counter(map(phase,blocks.values())).most_common(1)[0][0]
def decode(blob):
    version,count,*sizes=struct.unpack_from('<6I',blob,4)
    assert version==466 and sizes[0]==sizes[3]==count*4 and sum(sizes)+32==len(blob)
    cursor=32;parts=[]
    for length in sizes:
        parts.append(bytes(value^mask[index%4] for index,value in enumerate(blob[cursor:cursor+length])));cursor+=length
    cmds,args,expr,lines=parts;cursor=0;records=[]
    for index,(op,argc,param) in enumerate(struct.iter_unpack('<BBH',cmds)):
        values=[]
        for arg in range(argc):
            key,flag,assign,length,offset=struct.unpack_from('<HBBII',args,cursor);cursor+=12
            if offset+length>len(expr):
                assert op in (11,30,41) and flag==0
                indirect.append((index,op,key,length,offset,len(expr)))
            values.append((key,flag,assign,offset,expr[offset:offset+length]))
        records.append((struct.unpack_from('<I',lines,index*4)[0],op,values))
    assert cursor==len(args)
    return records
indirect=[]
scripts={ident:decode(blob) for ident,blob in sorted(blocks.items())}
if __name__=='__main__':
    for ident,rows in scripts.items():
        texts=[args[0][-1].decode('cp932') for line,op,args in rows if op==91]
        if texts or ident>=109:print(ident,paths[ident],len(texts),texts[:3])
    for line,op,args in scripts[123][:38]:print(line,op,[arg[-1].decode('cp932','replace')[:60] for arg in args][:4])
