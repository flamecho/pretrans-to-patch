from pathlib import Path
import json
from collections import Counter
import argparse
import hashlib
parser=argparse.ArgumentParser(description='List the verified WIND Mode 2 Joliet disc without extracting game files.')
parser.add_argument('image',type=Path)
parser.add_argument('--inventory',type=Path,help='New JSON file containing paths, LBAs and sizes')
args=parser.parse_args()
stream=args.image.open('rb')
digest=hashlib.sha256()
for block in iter(lambda:stream.read(1048576),b''):
    digest.update(block)
if digest.hexdigest()!='2cf89c386720bf4fb8dca4cf92f7dc7a79dd028e1a23c80956560a34d3a7e360':
    parser.error('Unsupported image version')
def read(start,size):
    stream.seek(start*2352)
    sectors=stream.read((size+2047)//2048*2352)
    assert len(sectors)==(size+2047)//2048*2352
    return b''.join(sectors[offset+24:offset+2072] for offset in range(0,len(sectors),2352))[:size]
files={}
def walk(record,path):
    start=int.from_bytes(record[2:6],'little')
    size=int.from_bytes(record[10:14],'little')
    if not record[25]&2:
        files[path]=(start,size)
        return
    block=read(start,size)
    offset=0
    while offset<size:
        length=block[offset]
        if not length:
            offset=(offset//2048+1)*2048
            continue
        item=block[offset:offset+length]
        offset+=length
        if item[32]>1:
            walk(item,path+'/'+item[33:33+item[32]].decode('utf-16be').split(';')[0])
with stream:
    walk(read(17,2048)[156:190],'')
if len(files)!=39:
    parser.error('Unexpected inventory')
if args.inventory:
    with args.inventory.open('x',encoding='utf8',newline='\n') as output:
        json.dump(files,output,ensure_ascii=False,indent=1)
print(len(files),Counter(Path(key).suffix for key in files).most_common(20))
