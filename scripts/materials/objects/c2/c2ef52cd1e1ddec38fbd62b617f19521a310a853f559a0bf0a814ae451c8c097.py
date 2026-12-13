# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Masquerade Kiss: RAR/NSP to text-related RomFS resources, without NCA copies."""
import argparse
import collections
import json
import struct
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from nsp_nca_romfs import Nsp, Romfs, load_keys, xts_decrypt
from nca_stream_romfs import SecRomfs, parse_romfs
from _lib.ukkari import Catalog
from _lib.maskiss import TABLES

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--keys', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_8EB85198C500', 'caller.keys')))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    source = args.source
    if source.suffix.lower() == '.rar':
        subprocess.run([__import__('os').environ.get('PRETRANS_PATH_0282BA9E3AC3', '7z'), 'x', str(source), '-o' + str(args.out.parent), '-y', '-bso0', '-bsp0', '*.nsp'], check=True)
        candidates = list(args.out.parent.glob('*.nsp'))
        if len(candidates) != 1:
            raise ValueError('expected one NSP in output parent')
        source = candidates[0]
    keys = load_keys(str(args.keys))
    nsp = Nsp(str(source))
    hk = bytes.fromhex(keys['header_key'])
    ncas = []
    program = []
    for name, off, size in nsp.entries:
        if not name.endswith('.nca'):
            continue
        hdr = xts_decrypt(hk[:16], hk[16:], 0, nsp.read(off, 3072))
        if hdr[512:516] != b'NCA3' or struct.unpack_from('<Q', hdr, 520)[0] != size:
            raise ValueError('invalid NCA header/size')
        typ = hdr[517]
        title = '%016X' % struct.unpack_from('<Q', hdr, 528)[0]
        ncas.append({'name': name, 'bytes': size, 'type': typ, 'title_id': title})
        if typ == 0:
            program.append((off, hdr))
    if len(program) != 1 or any((n['title_id'] != '01000C901AF6E000' for n in ncas)):
        raise ValueError('expected Masquerade Kiss base title')
    off, hdr = program[0]
    rf = Romfs(nsp, off, hdr, keys)
    sid = next((i for i in range(4) if hdr[1024 + i * 512 + 8:1024 + i * 512 + 12] == b'IVFC'))
    fsh = 1024 + sid * 512
    comp = struct.unpack_from('<QQ', hdr, fsh + 376)
    levels = [struct.unpack_from('<QQI', hdr, fsh + 24 + i * 24) for i in range(6)]

    class Physical:

        def __init__(self):
            self.levels = {sid: (b'IVFC', levels, comp)}

        def read(self, section, position, size):
            if section != sid:
                raise ValueError('unexpected physical section')
            return rf.dec(position - rf.ivfc_data_off, size)
    virtual = SecRomfs(Physical(), sid)
    header = struct.unpack('<10Q', virtual.read(0, 80))
    if header[0] != 80 or any((header[i] + header[i + 1] > virtual.total for i in (1, 3, 5, 7))):
        raise ValueError('invalid virtual RomFS header')
    entries, data_base = parse_romfs(virtual)
    filemeta = virtual.read(header[7], header[8])
    physical_files = set()
    pos = 0
    while pos < len(filemeta):
        foff, size = struct.unpack_from('<QQ', filemeta, pos + 8)
        length = struct.unpack_from('<I', filemeta, pos + 28)[0]
        filemeta[pos + 32:pos + 32 + length].decode('utf-8')
        physical_files.add((data_base + foff, size))
        pos += 32 + (length + 3) // 4 * 4
    if pos != len(filemeta) or physical_files != {(o, s) for _, o, s in entries}:
        raise ValueError('RomFS file metadata and tree differ')
    index = {name: (off, size) for name, off, size in entries}

    def export(name):
        foff, size = index[name]
        dest = args.out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('wb') as f:
            for chunk in range(0, size, 4194304):
                f.write(virtual.read(foff + chunk, min(4194304, size - chunk)))
    catalog_name = 'Data/StreamingAssets/aa/catalog.json'
    export(catalog_name)
    catalog = Catalog(args.out)
    narrative = {p for p in catalog.ids if p.endswith('ja.nani')}
    required = {'Data/Managed/Metadata/global-metadata.dat', 'Data/sharedassets0.assets', 'Data/globalgamemanagers.assets', catalog_name}
    required.update(('Data/StreamingAssets/aa/Switch/' + b for b in catalog.bundles(narrative | TABLES)))
    if not required <= set(index):
        raise ValueError('Missing text resource dependency')
    inventory = []
    counts = collections.Counter()
    for path, foff, size in entries:
        rel = path.lstrip('/')
        category = '/'.join(rel.split('/')[:-1]) or 'root'
        counts[category] += 1
        selected = rel in required
        inventory.append({'path': rel, 'bytes': size, 'selected': selected, 'category': category})
        if selected:
            export(rel)
    info = {'source': str(source), 'source_bytes': source.stat().st_size, 'ncas': ncas, 'compression_table': list(comp), 'compressed_blocks': len(virtual.ents or []), 'virtual_bytes': virtual.total, 'files': len(entries), 'categories': dict(counts), 'extracted': sum((r['selected'] for r in inventory)), 'inventory': inventory}
    (args.out.parent / 'romfs_inventory.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in info.items() if k != 'inventory'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
