# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Read Vinculum Hearts base/update NSPs in place; export verified text dependencies."""
from pathlib import Path
import argparse, collections, hashlib, json, struct, sys
HERE = Path(__file__).resolve().parent
SCRIPTS = HERE if (HERE / 'bktr_romfs.py').is_file() else Path(__file__).resolve().parents[1] / 'scripts'
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS / '_lib')]
import bktr_romfs as B
from hoshioji_romfs import cnmt, Romfs, Patch, check_program
from nsp_plainromfs import parse_romfs
TITLE_ID = 72248015900401664

def open_program(path, keys, out, label):
    entries = B.pfs0_list(str(path))
    meta_entry, = [e for e in entries if e[0].endswith('.cnmt.nca')]
    meta = cnmt(path, meta_entry[1], keys)
    rec, = [c for c in meta['contents'] if c['kind'] == 1]
    entry, = [e for e in entries if e[0] == rec['id'] + '.nca']
    ticket = next((e for e in entries if e[0].endswith('.tik')), None)
    tpath = None
    if ticket:
        with path.open('rb') as src:
            src.seek(ticket[1])
            data = src.read(ticket[2])
        tpath = out / (label + '.tik')
        tpath.write_bytes(data)
    nca = B.Nca(str(path), keys, str(tpath) if tpath else None, off=entry[1], size=entry[2])
    if nca.title_id != TITLE_ID:
        raise ValueError('Program belongs to another title')
    return (nca, meta, check_program(nca, rec))

def export_exefs(nca, out):
    sid, = [i for i, f in enumerate(nca.fsh) if f[3] == 2 and nca.secs[i][1] > nca.secs[i][0] and (f[4] == 3)]
    fs = nca.fsh[sid]
    po, ps = struct.unpack_from('<QQ', fs, 64)
    ho, hs = struct.unpack_from('<QQ', fs, 48)
    blocksize = struct.unpack_from('<I', fs, 40)[0]
    readers = [B.SecReader(nca, sid, key=k) for k in set(nca.alt_keys + list(nca.keys_by_sec.values()))]
    reader, = [r for r in readers if r.read(po, 4) == b'PFS0']
    hashes = reader.read(ho, hs)
    if hashlib.sha256(hashes).digest() != fs[8:40]:
        raise ValueError('ExeFS master hash mismatch')
    pfs = reader.read(po, ps)
    for i, start in enumerate(range(0, ps, blocksize)):
        if hashlib.sha256(pfs[start:start + blocksize]).digest() != hashes[i * 32:(i + 1) * 32]:
            raise ValueError('ExeFS data hash mismatch')
    count, ss = struct.unpack_from('<II', pfs, 4)
    names = pfs[16 + count * 24:16 + count * 24 + ss]
    data0 = 16 + count * 24 + ss
    exported = {}
    for i in range(count):
        off, size, no, _ = struct.unpack_from('<QQII', pfs, 16 + i * 24)
        name = names[no:names.index(0, no)].decode('utf-8')
        if name not in {'main', 'main.npdm'}:
            continue
        data = pfs[data0 + off:data0 + off + size]
        if len(data) != size:
            raise ValueError('short ExeFS member')
        dest = out / 'exefs' / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        exported[name] = {'bytes': size, 'sha256': hashlib.sha256(data).hexdigest()}
    return exported

def unpack(base, update, keys_path, out):
    out.mkdir(parents=True, exist_ok=True)
    keys = B.load_keys(str(keys_path))
    bn, bmeta, bhash = open_program(base, keys, out, 'base')
    un, umeta, uhash = open_program(update, keys, out, 'update')
    try:
        if (bmeta['kind'], bmeta['title_id'], bmeta['version']) != (128, TITLE_ID, 0):
            raise ValueError('unexpected base version')
        if (umeta['kind'], umeta['title_id'], umeta['related_id'], umeta['version']) != (129, TITLE_ID + 2048, TITLE_ID, 262144):
            raise ValueError('unexpected update')
        bi, = [i for i, f in enumerate(bn.fsh) if f[8:12] == b'IVFC']
        ui, = [i for i, f in enumerate(un.fsh) if f[4] == 4]
        sec = B.pick_romfs_reader(bn, bi)
        blv = [struct.unpack_from('<QQI', bn.fsh[bi], 24 + i * 24) for i in range(6)]
        bv = Romfs(sec.read, blv, bn.fsh[bi][200:232])
        bfiles, _ = parse_romfs(bv)
        patch = Patch(un, ui, sec)
        ulv = [struct.unpack_from('<QQI', un.fsh[ui], 24 + i * 24) for i in range(6)]
        uv = Romfs(patch.vread, ulv, un.fsh[ui][200:232])
        files, _ = parse_romfs(uv)
        lookup = {n: (o, s) for n, o, s in bfiles}
        manifest = {'title_id': f'{TITLE_ID:016X}', 'version': umeta['version'], 'base_program': bhash, 'update_program': uhash, 'base_files': len(bfiles), 'effective_files': len(files), 'relocations': len(patch.relocs), 'subsections': len(patch.subs), 'files': files, 'extensions': dict(collections.Counter((Path(n).suffix for n, o, s in files))), 'added': [n for n, o, s in files if n not in lookup], 'removed': sorted(set(lookup) - set((n for n, o, s in files))), 'exported': []}
        print(json.dumps({k: v for k, v in manifest.items() if k not in {'files', 'added', 'removed', 'exported'}}, ensure_ascii=False, indent=2))
        print('added samples', manifest['added'][:40])
        for name, offset, size in files:
            p = Path(name)
            wanted = p.suffix.upper() == '.CSR' or name.endswith('global-metadata.dat') or p.suffix == '.assets' or (p.name in {'globalgamemanagers', 'level0', 'StreamingAssets', 'StreamingAssets.manifest', 'prefab', 'prefab.manifest'}) or ('/prefab/' in name and p.name in {'charasel.jp', 'prologue.jp', 'title.jp', 'advui.jp'}) or (p.suffix.lower() in {'.csv', '.txt', '.json', '.bytes', '.lua'})
            if not wanted:
                continue
            if p.is_absolute() or '..' in p.parts:
                raise ValueError('unsafe resource name')
            data = uv.read(offset, size)
            old = bv.read(*lookup[name]) if name in lookup else None
            target = out / 'romfs' / p
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if p.suffix.upper() == '.CSR' and old is not None and (old != data):
                target = out / 'base_scripts' / p
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(old)
            manifest['exported'].append({'name': name, 'bytes': size, 'sha256': hashlib.sha256(data).hexdigest(), 'changed': old != data})
        manifest['exefs'] = export_exefs(un, out)
        manifest['base_blocks'] = len(bv.checked)
        manifest['effective_blocks'] = len(uv.checked)
        manifest['integrity'] = 'PASS: all exported RomFS IVFC blocks and ExeFS hash layers'
        (out / 'romfs_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        print('exported', len(manifest['exported']), 'changed', sum((e['changed'] for e in manifest['exported'])))
        print('script names', [e['name'] for e in manifest['exported'] if e['name'].endswith('.CSR')])
    finally:
        bn.f.close()
        un.f.close()
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--base', required=True, type=Path)
    ap.add_argument('--update', required=True, type=Path)
    ap.add_argument('--keys', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    args = ap.parse_args()
    unpack(args.base, args.update, args.keys, args.out)
