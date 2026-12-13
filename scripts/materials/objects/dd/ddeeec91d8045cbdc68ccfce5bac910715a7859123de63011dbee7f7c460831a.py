# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export packed WOLF Pro 3.216 text resources through its live DxLib VFS.

Use an isolated copy of this build's GamePro.exe and Game.assets, start the
game normally until its title screen, then pass its PID. No game media is
exported. Arguments: PID OUTPUT_DIRECTORY. Requires frida and wolfrpg reader.
RVA values are build-specific; see 鉄葉のカフネ_解析报告.md.
"""
import argparse
import contextlib
import io
import json
import struct
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / '_lib'))
if not (HERE / '_lib' / 'wolfrpg').exists():
    sys.path.insert(0, str(HERE.parent / 'tools' / 'wolftrans_py'))

def rand_bytes(seed, size, mask, shift=0):
    value = seed & 4294967295
    for _ in range(size):
        value = value * 214013 + 2531011 & 4294967295
        yield ((value >> 16 & 32767) >> shift & mask)

def unprotect(name, raw):
    if raw[0] == 0:
        return (raw, None)
    idx = (0, 8, 6) if name == 'Game.dat' else (0, 3, 9)
    payload = bytearray(raw[10:])
    for seed_idx, interval in zip(idx, (1, 2, 5)):
        for pos, key in zip(range(0, len(payload), interval), rand_bytes(raw[seed_idx], (len(payload) + interval - 1) // interval, 255, 12)):
            payload[pos] ^= key
    decoded = raw[:10] + payload
    keylen = struct.unpack_from('<I', decoded, 15)[0]
    assert 0 < keylen < 1000 and 19 + keylen <= len(decoded)
    seed = struct.unpack_from('<b', decoded, 19)[0]
    header = b'\x00W\x00\x00OLUFM\x00'
    if name == 'CommonEvent.dat':
        header = b'\x00W\x00\x00OLUFC\x00'
    elif name == 'Game.dat':
        header = b'\x00W\x00\x00OL\x00FMU'
    return (header + decoded[19 + keylen:], seed)
AGENT = "\nconst base=Process.mainModule.base;\nconst op=new NativeFunction(base.add(0x144fe0),'int',['pointer','int']);\nconst sz=new NativeFunction(base.add(0x145890),'int64',['pointer']);\nconst rd=new NativeFunction(base.add(0x145530),'int',['pointer','int','int']);\nconst cl=new NativeFunction(base.add(0x1217d0),'int',['int']);\nrpc.exports={dump(path) {\n  const pp=Memory.allocUtf8String(path), h=op(pp,0);\n  if(h===0 || h===-1) throw new Error('Cannot open '+path);\n  try {\n    const n=Number(sz(pp));\n    if(n<=0 || n>64*1024*1024) throw new Error('Invalid size '+n);\n    const buf=Memory.alloc(n+1), got=rd(buf,n,h);\n    if(got!==n) throw new Error('Short read '+got+'/'+n);\n    return buf.readByteArray(n);\n  } finally {cl(h);}\n}};\n"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pid', type=int)
    parser.add_argument('output', type=Path)
    options = parser.parse_args()
    import frida
    import wolfrpg.filecoder as fc
    from wolfrpg.databases import Database
    fc.USE_UTF8_STRINGS = True
    basic = options.output / 'BasicData'
    basic.mkdir(parents=True, exist_ok=True)
    session = frida.attach(options.pid)
    script = session.create_script(AGENT)
    script.load()
    try:
        for name in ('CommonEvent.dat', 'Game.dat', 'MapTree.dat', 'SysDatabase.dat', 'DataBase.dat', 'CDataBase.dat'):
            raw = script.exports_sync.dump('Data/BasicData/' + name)
            plain, seed = unprotect(name, raw)
            (basic / name).write_bytes(plain)
            if name in ('SysDatabase.dat', 'DataBase.dat', 'CDataBase.dat'):
                proj_name = name.replace('.dat', '.project')
                project = script.exports_sync.dump('Data/BasicData/' + proj_name)
                if seed is not None:
                    project = bytes((b ^ k for b, k in zip(project, rand_bytes(seed, len(project), 255))))
                (basic / proj_name).write_bytes(project)
        with contextlib.redirect_stdout(io.StringIO()):
            db = Database(str(basic / 'SysDatabase.project'), str(basic / 'SysDatabase.dat'))
        paths = [s for t in db.types for d in t.data for s in d.string_values if s.lower().endswith('.mps')]
        assert len(paths) == len(set(paths)) == 15
        for path in paths:
            target = options.output / path
            assert target.resolve().is_relative_to(options.output.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(script.exports_sync.dump('Data/' + path.replace('\\', '/')))
        print(json.dumps({'maps': len(paths), 'basic_files': 9, 'output': str(options.output)}, ensure_ascii=False))
    finally:
        session.detach()
if __name__ == '__main__':
    main()
