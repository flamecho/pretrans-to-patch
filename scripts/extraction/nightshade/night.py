from pathlib import Path
import os, struct, re, hashlib, json, collections

import argparse
parser=argparse.ArgumentParser(description='Nightshade JP Unity v17 TextAsset extraction')
parser.add_argument('assets_file',type=Path,nargs='?')
parser.add_argument('--export',type=Path,help='Create a new output directory')
parser.add_argument('--self-test',action='store_true',help='Use synthetic objects in memory')
args=parser.parse_args()
if not __debug__ or args.self_test == bool(args.assets_file) or (args.self_test and args.export):
    parser.error('Use normal Python with one assets file or --self-test alone')
if args.self_test:
    from sample import fixture
    raw=fixture()
else:
    raw=args.assets_file.read_bytes()
if raw[8:12]!=bytes.fromhex('00000011') or raw[20:31]!=b'2017.4.4f1\0' or raw[35]!=0:
    parser.error('Expected Unity 2017.4.4f1 v17 without type tree')
integer = lambda offset: struct.unpack_from('<I',raw,offset)[0]
base = int.from_bytes(raw[12:16],'big')
pos = 40
kinds = []
for index in range(integer(36)):
    kind = integer(pos)
    kinds.append(kind)
    pos += 23+16*(kind==114)
count = integer(pos)
pos = (pos+7)&~3
assets = {}
manifest = []
for index in range(count):
    pid, offset, size, typeid = struct.unpack_from('<qIII',raw,pos+20*index)
    if kinds[typeid]!=49:
        continue
    start = base+offset
    name = raw[start+4:start+4+integer(start)].decode()
    field = (start+7+integer(start))&~3
    payload = raw[field+4:field+4+integer(field)]
    assert 0<=start+size-field-4-len(payload)<4
    try:
        text = payload.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = None
    if text is not None:
        assert name not in assets,name
        assets[name] = text.replace('\r\r\n','\n').replace('\r\n','\n').replace('\r','\n')
    manifest.append(dict(name=name,pathID=pid,offset=field+4,size=len(payload),sha256=hashlib.sha256(payload).hexdigest()))
if __name__=='__main__':
    print(count,len(assets),sorted(name for name in assets if not name.endswith(('_eng','_chn'))))
