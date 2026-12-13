"""Artemis Engine PFS (pf8/pf6/pf2) 解包器
格式:
 0x00 3B magic "pf8"
 0x03 u32 index_size
 0x07 u32 file_count
 0x0B   entries: {u32 namelen, name, u32 sep=0, u32 offset, u32 size}
 after entries: u32 size_count; size_count*8 offsets; 8B pad; u32 index_end
加密: key = SHA1(index_bytes = file[0x07 : 0x07+index_size]); 每个文件前20字节 XOR key (mp4除外)
"""
import _ptp_source_config_e4007157ff as _ptp_config
import struct, hashlib, sys, os, io

def parse(path):
    f = open(path, 'rb')
    magic = f.read(3)
    assert magic == b'pf8' or magic == b'pf6' or magic == b'pf2', magic
    index_size = struct.unpack('<I', f.read(4))[0]
    file_count = struct.unpack('<I', f.read(4))[0]
    entries = []
    for i in range(file_count):
        nl = struct.unpack('<I', f.read(4))[0]
        name = f.read(nl)
        sep = f.read(4)
        off = struct.unpack('<I', f.read(4))[0]
        size = struct.unpack('<I', f.read(4))[0]
        entries.append((name.decode('utf-8', 'replace'), off, size))
    f.seek(7)
    idx = f.read(index_size)
    key = hashlib.sha1(idx).digest()
    return (f, entries, key, index_size, file_count)

def read_file(f, key, off, size, name):
    f.seek(off)
    data = bytearray(f.read(size))
    if not name.lower().endswith('.mp4'):
        for i in range(min(20, len(data))):
            data[i] ^= key[i]
    return bytes(data)
if __name__ == '__main__':
    base = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_9fe3c9c0fb')
    import collections
    for fn in sorted(os.listdir(base)):
        if not fn.startswith('root.pfs'):
            continue
        p = os.path.join(base, fn)
        f, entries, key, isz, fc = parse(p)
        print('== %s ==  files=%d index_size=%d key=%s' % (fn, fc, isz, key.hex()))
        ext = collections.Counter((os.path.splitext(n)[1].lower() for n, o, s in entries))
        print('   ext:', dict(ext.most_common(30)))
