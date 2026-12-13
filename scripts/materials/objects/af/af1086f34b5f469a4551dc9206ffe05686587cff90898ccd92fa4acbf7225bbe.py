# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""L7CA (Bandai Namco / Vita resource archive) 解包器。

格式依据 tools/kuriimu2_src/plugins/BandaiNamco/.../L7c*.cs（onepiecefreak）。
压缩：每文件按 0x10000 分块，块头高字节 0x80=TaikoLz80、0x81=TaikoLz81、0=未压缩。

用法：python tools/l7c.py <archive.l7c> <outdir> [--list]

Public preparation: the third-party algorithm/table portions named in catalog.json are omitted; their call sites require a separately acquired compatible provider. No platform/title key database is bundled."""

def _pretrans_external(variable, symbol, *args, **kwargs):
    """Load an explicitly selected adapter; no third-party algorithm is bundled."""
    import os, importlib
    module = os.environ.get(variable)
    if not module:
        raise ImportError('Provide a separately acquired compatible adapter module in ' + variable + '; symbol: ' + symbol)
    return getattr(importlib.import_module(module), symbol)(*args, **kwargs)
import os
import struct
import sys
MASK = 32767

def taiko80(*args, **kwargs):
    return _pretrans_external('PRETRANS_PROVIDER_AFF9911FCBFB', 'taiko80', *args, **kwargs)
COUNTERS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 22, 26, 30, 34, 42, 50, 58, 66, 82, 98, 114, 130, 162, 194, 226, 258, 0, 0]
COUNTER_BITS = [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0, 0, 0]
DISP_RANGES = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577, 0, 0]
DISP_BITS = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13, 0, 0]

def taiko81(*args, **kwargs):
    return _pretrans_external('PRETRANS_PROVIDER_AFF9911FCBFB', 'taiko81', *args, **kwargs)

def read_l7c(path):
    with open(path, 'rb') as f:
        data = f.read()
    magic, unk, arch_size, info_off, info_size, unk2, info_cnt, dir_cnt, file_cnt, chunk_cnt, str_size, unk4 = struct.unpack('<4s11i', data[:48])
    assert magic == b'L7CA', magic
    str_off = len(data) - str_size

    def get_str(off):
        n = data[str_off + off]
        return data[str_off + off + 1:str_off + off + 1 + n].decode('utf-8')
    infos = []
    p = info_off
    for _ in range(info_cnt):
        iid, h, fo, no, ts = struct.unpack('<IiIIq', data[p:p + 24])
        infos.append((iid, h, fo, no, ts))
        p += 24
    files = []
    for _ in range(file_cnt):
        comp, decomp, cidx, ccnt, off, crc = struct.unpack('<5iI', data[p:p + 24])
        files.append(dict(comp=comp, decomp=decomp, chunk=cidx, nchunk=ccnt, off=off, crc=crc))
        p += 24
    chunks = []
    for _ in range(chunk_cnt):
        csize, unk, cid = struct.unpack('<Ihh', data[p:p + 8])
        chunks.append((csize, unk, cid))
        p += 8
    name_by_id = {}
    for iid, h, fo, no, ts in infos:
        if iid < 0:
            continue
        folder = get_str(fo) if fo else ''
        name_by_id[iid] = (folder + '/' + get_str(no)).lstrip('/')
    return (data, files, chunks, name_by_id)

def decode_file(data, f, chunks):
    start = f['off']
    raw = data[start:start + f['comp']]
    out = bytearray()
    p = 0
    for k in range(f['chunk'], f['chunk'] + f['nchunk']):
        csize, _unk, _cid = chunks[k]
        flag = csize >> 24 & 255
        ln = csize & 16777215
        seg = raw[p:p + ln]
        p += ln
        if flag == 128:
            out += taiko80(seg)
        elif flag == 129:
            out += taiko81(seg)
        else:
            out += seg
    return bytes(out[:f['decomp']])

def main():
    arch, outdir = (sys.argv[1], sys.argv[2])
    data, files, chunks, names = read_l7c(arch)
    if '--list' in sys.argv:
        for i, f in enumerate(files[:40]):
            csize = chunks[f['chunk']][0]
            print('%4d %-52s comp=%d decomp=%d chunks=%d flag=%02x' % (i, names.get(i, '?'), f['comp'], f['decomp'], f['nchunk'], csize >> 24 & 255))
        flags = {}
        for f in files:
            for k in range(f['chunk'], f['chunk'] + f['nchunk']):
                flags[chunks[k][0] >> 24 & 255] = flags.get(chunks[k][0] >> 24 & 255, 0) + 1
        print('chunk flags', flags, 'files', len(files))
        return
    only = None
    for a in sys.argv[3:]:
        if a.startswith('--only='):
            only = a.split('=', 1)[1]
    n = 0
    for i, f in enumerate(files):
        name = names.get(i)
        if not name:
            continue
        if only and only not in name:
            continue
        blob = decode_file(data, f, chunks)
        dst = os.path.join(outdir, name.replace('/', os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as o:
            o.write(blob)
        n += 1
    print('extracted', n)
if __name__ == '__main__':
    main()
