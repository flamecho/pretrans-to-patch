import argparse
from pathlib import Path
parser = argparse.ArgumentParser(description='Use a fresh project with the effective files in input/.')
parser.add_argument('project', type=Path)
options = parser.parse_args()
if not __debug__:
    parser.error('Python assertions are required')
work = options.project.resolve(strict=True)
if not (work/'input').is_dir():
    parser.error('Missing input directory')
import sys,json,hashlib,collections,io
from pathlib import Path
import UnityPy,msgpack,lz4.block

def unpack(blob):
    value=msgpack.unpackb(blob,strict_map_key=False)
    if isinstance(value,list) and value and isinstance(value[0],msgpack.ExtType) and value[0].code==98:
        sizes=msgpack.Unpacker(io.BytesIO(value[0].data))
        return unpack(b''.join(lz4.block.decompress(block,uncompressed_size=size) for block,size in zip(value[1:],sizes,strict=True)))
    if isinstance(value,msgpack.ExtType) and value.code==99:
        stream=msgpack.Unpacker(io.BytesIO(value.data))
        size=next(stream)
        return unpack(lz4.block.decompress(value.data[stream.tell():],uncompressed_size=size))
    return value

def read(path):
    env=UnityPy.load(str(path))
    asset,=[obj.read() for obj in env.objects if obj.type.name=='TextAsset']
    return asset.m_Name,asset.m_Script.encode('utf8','surrogateescape')

if __name__=='__main__':
    scripts={}
    for path in sorted((work/'input').glob('advscripts-*.bundle')):
        name,blob=read(path)
        assert name not in scripts
        scripts[name]=dict(bundle=path.name,sha256=hashlib.sha256(blob).hexdigest(),**unpack(blob))
    (work/'decoded.json').write_text(json.dumps(scripts,ensure_ascii=False),encoding='utf8')
    name,blob=read(next((work/'input').glob('defaultlocalgroup_assets*')))
    stream=msgpack.Unpacker(io.BytesIO(blob));index=next(stream);begin=stream.tell()
    print(index)
    tables={}
    for key,(offset,size) in index.items():
        tables[key]=unpack(blob[begin+offset:begin+offset+size]);print(key,str(tables[key])[:90])
    (work/'tables.json').write_text(json.dumps(tables,ensure_ascii=False),encoding='utf8')
