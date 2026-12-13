# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""あと1％で運命の恋: export verified effective resources from base/update NSPs."""
import argparse, hashlib, json, struct
from pathlib import Path
import bktr_romfs as B
from _lib.hoshioji_romfs import cnmt, check_program, Romfs
from _lib.stc_romfs import Compressed, CompressedPatch
from _lib.ukkari import Catalog
from nsp_plainromfs import parse_romfs
from vinculum_unpack import export_exefs
TITLE_ID = 72311856664141824

def open_program(source, keys, out, label):
    entries = B.pfs0_list(str(source))
    entry, = [e for e in entries if '.cnmt.' in e[0]]
    meta = cnmt(source, entry[1], keys)
    rec, = [r for r in meta['contents'] if r['kind'] == 1]
    entry, = [e for e in entries if e[0] == rec['id'] + '.nca']
    ticket = next((e for e in entries if e[0].endswith('.tik')), None)
    tpath = None
    if ticket:
        with source.open('rb') as f:
            f.seek(ticket[1])
            raw = f.read(ticket[2])
        tpath = out / (label + '.tik')
        tpath.write_bytes(raw)
    nca = B.Nca(str(source), keys, str(tpath) if tpath else None, off=entry[1], size=entry[2])
    digest = check_program(nca, rec)
    if nca.title_id != TITLE_ID or not digest['cnmt_match']:
        nca.f.close()
        raise ValueError('Program identity or CNMT digest mismatch')
    return (nca, meta, digest)

def unpack(base, update, keys_path, out):
    out.mkdir(parents=True, exist_ok=True)
    keys = B.load_keys(str(keys_path))
    bn, bm, bh = open_program(base, keys, out, 'base')
    un, um, uh = open_program(update, keys, out, 'update')
    try:
        if (bm['kind'], bm['title_id'], bm['version']) != (128, TITLE_ID, 0):
            raise ValueError('Unexpected base edition')
        if (um['kind'], um['title_id'], um['related_id'], um['version']) != (129, TITLE_ID + 2048, TITLE_ID, 131072):
            raise ValueError('Unexpected update edition')
        bi, = [i for i, f in enumerate(bn.fsh) if f[8:12] == b'IVFC']
        ui, = [i for i, f in enumerate(un.fsh) if f[8:12] == b'IVFC']
        sec = B.pick_romfs_reader(bn, bi)
        bp = Romfs(sec.read, [struct.unpack_from('<QQI', bn.fsh[bi], 24 + i * 24) for i in range(6)], bn.fsh[bi][200:232])
        bv = Compressed(bp, bn.fsh[bi])
        patch = CompressedPatch(un, ui, sec)
        up = Romfs(patch.vread, [struct.unpack_from('<QQI', un.fsh[ui], 24 + i * 24) for i in range(6)], un.fsh[ui][200:232])
        uv = Compressed(up, un.fsh[ui])
        bf, _ = parse_romfs(bv)
        uf, _ = parse_romfs(uv)
        if len(bf) != 1981 or len(uf) != 1981:
            raise ValueError('RomFS inventory changed')
        root = out / 'romfs'
        lookup = {n: (o, s) for n, o, s in bf}
        exported = {}

        def export(name, offset, size):
            path = (root / name).resolve()
            if not path.is_relative_to(root.resolve()):
                raise ValueError('Unsafe archive member')
            raw = uv.read(offset, size)
            old = bv.read(*lookup[name]) if name in lookup else None
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            exported[name] = {'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest(), 'changed': old != raw}
        for n, o, s in uf:
            p = Path(n)
            if p.suffix == '.assets' or n.endswith(('global-metadata.dat', 'catalog.json')) or p.name.startswith('level'):
                export(n, o, s)
        catalog = Catalog(root)
        paths = {p for p in catalog.ids if p.endswith('.nani') or '/Static/' in p or ('/Configuration/' in p and p.endswith('.asset'))}
        bundles = set(catalog.bundles(paths))
        if sum((p.endswith('.nani') for p in paths)) != 1185 or len(bundles) != 34:
            raise ValueError('Addressables narrative inventory changed')
        for n, o, s in uf:
            if Path(n).name in bundles:
                export(n, o, s)
        manifest = {'title_id': f'{TITLE_ID:016X}', 'version': um['version'], 'base_program': bh, 'update_program': uh, 'source_base': str(base.resolve()), 'source_update': str(update.resolve()), 'base_files': len(bf), 'effective_files': len(uf), 'relocations': len(patch.relocs), 'subsections': len(patch.subs), 'base_compression': bv.stats, 'update_compression': uv.stats, 'files': uf, 'exported': exported, 'exefs': export_exefs(un, out), 'base_IVFC_blocks': len(bp.checked), 'update_IVFC_blocks': len(up.checked), 'integrity': 'PASS: CNMT Program hashes, exported RomFS IVFC chains and ExeFS hash layers'}
        (out / 'romfs_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
        print(json.dumps({k: manifest[k] for k in ('title_id', 'version', 'base_files', 'effective_files', 'base_IVFC_blocks', 'update_IVFC_blocks', 'integrity')}, ensure_ascii=False))
        print('exported', len(exported), 'changed', sum((e['changed'] for e in exported.values())))
    finally:
        bn.f.close()
        un.f.close()
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--base', type=Path, required=True)
    ap.add_argument('--update', type=Path, required=True)
    ap.add_argument('--keys', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    unpack(a.base, a.update, a.keys, a.out)
