import struct

def fixture():
    def field(value):
        data=value.encode()
        return struct.pack('<I',len(data))+data+bytes(-len(data)%4)
    objects=[]
    for index in range(111):
        name=f'00_test_{index:03}'
        text=''
        if index==0:
            name='01_gek_10'
            text='''[player 槐_照れ]【player】
「[春'はる]
　だ」

[next target=*name22]
*name21|
不要
*name22|
[next target=*name01 eval="!(f.isDefaultName)"]
【人/？？？】
「風」
[next target=*name02]
*name01|
不要
*name02|
[seladd text="進む " target=*go]
[select]
*go|
[主人公]'''.replace('\n','\r\r\n')
        for suffix in ('','_eng','_chn'):
            objects.append(field(name+suffix)+field(text if not suffix else 'foreign'))
    header=bytearray(8192)
    header[20:31]=b'2017.4.4f1\0'
    struct.pack_into('>II',header,8,17,len(header))
    struct.pack_into('<II',header,36,1,49)
    struct.pack_into('<I',header,63,len(objects))
    offset=0
    for index,data in enumerate(objects):
        struct.pack_into('<qIII',header,68+20*index,index+1,offset,len(data),0)
        offset+=len(data)
    return bytes(header)+b''.join(objects)
