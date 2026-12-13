# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export validated Ayakashi Romance Reborn 1.0.2 text dependencies from RAR/NSPs."""
import argparse, contextlib, hashlib, io, json, struct, subprocess
from pathlib import Path
import bktr_romfs as B
from nsp_plainromfs import parse_romfs
from _lib.hoshioji_romfs import PlainSection, Patch, Romfs, cnmt, check_program
TITLE_ID = 72320171478892544

def packages(source, work, keys):
    if source.is_file() and source.suffix.lower() == '.rar':
        dest = work / 'source'
        dest.mkdir(parents=True, exist_ok=True)
        run = subprocess.run([__import__('os').environ.get('PRETRANS_PATH_0282BA9E3AC3', '7z'), 'x', str(source), '-o' + str(dest), '-y', '-bsp0', '-sccUTF-8'], capture_output=True, encoding='utf-8')
        if run.returncode:
            raise ValueError('7-Zip extraction failed: ' + run.stdout + run.stderr)
        source = dest
    found = []
    for path in source.rglob('*.nsp'):
        entries = B.pfs0_list(str(path))
        mentry, = [e for e in entries if '.cnmt.' in e[0]]
        with contextlib.redirect_stdout(io.StringIO()):
            meta = cnmt(path, mentry[1], keys)
        if meta['title_id'] not in (TITLE_ID, TITLE_ID + 2048):
            raise ValueError('foreign application in source')
        ticket, = [e for e in entries if e[0].endswith('.tik')]
        tpath = work / ticket[0]
        with path.open('rb') as src:
            src.seek(ticket[1])
            tpath.write_bytes(src.read(ticket[2]))
        record, = [r for r in meta['contents'] if r['kind'] == 1]
        entry, = [e for e in entries if e[0] == record['id'] + '.nca']
        nca = B.Nca(str(path), keys, str(tpath), off=entry[1], size=entry[2])
        if nca.title_id != TITLE_ID:
            raise ValueError('Program application mismatch')
        found.append((meta, path, nca, record))
    base, = [r for r in found if r[0]['kind'] == 128]
    update = max((r for r in found if r[0]['kind'] == 129), key=lambda r: r[0]['version'])
    if base[0]['version'] != 0 or update[0]['version'] != 131072 or update[0]['related_id'] != TITLE_ID:
        raise ValueError('unsupported source edition')
    for r in found:
        if r is not base and r is not update:
            r[2].f.close()
    return (base, update)

def export_exefs(nca, work):
    sid, = [i for i, (start, end) in enumerate(nca.secs) if end > start and nca.fsh[i][2:4] == bytes((1, 2))]
    reader = PlainSection(nca, sid)
    offset, size = struct.unpack_from('<QQ', nca.fsh[sid], 64)
    head = reader.read(offset, 16)
    if head[:4] != b'PFS0':
        raise ValueError('invalid ExeFS PFS0')
    count, ssize = struct.unpack_from('<II', head, 4)
    table = reader.read(offset + 16, count * 24 + ssize)
    names = table[count * 24:]
    data = offset + 16 + count * 24 + ssize
    exported = []
    for i in range(count):
        off, length, noff, _ = struct.unpack_from('<QQII', table, i * 24)
        name = names[noff:names.index(0, noff)].decode('utf-8')
        if data - offset + off + length > size:
            raise ValueError('ExeFS entry exceeds PFS0')
        if name not in {'main', 'main.npdm'}:
            continue
        raw = reader.read(data + off, length)
        target = work / 'exefs' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        exported.append({'name': name, 'bytes': length, 'sha256': hashlib.sha256(raw).hexdigest()})
    return exported

def unpack(source, work, keyset):
    work.mkdir(parents=True, exist_ok=True)
    base_rec, update_rec = packages(source, work, B.load_keys(str(keyset)))
    _, _, bn, _ = base_rec
    _, _, un, _ = update_rec
    try:
        hashes = [check_program(r[2], r[3]) for r in (base_rec, update_rec)]
        if not all((h['cnmt_match'] for h in hashes)):
            raise ValueError('Program NCA hash differs from CNMT')
        bi, = [i for i in range(4) if bn.fsh[i][3] == 3]
        ui, = [i for i in range(4) if un.fsh[i][3] == 3]
        if any((struct.unpack_from('<QQ', n.fsh[i], 376) != (0, 0) for n, i in ((bn, bi), (un, ui)))):
            raise ValueError('unsupported compressed section')
        bsection = PlainSection(bn, bi)
        blevels = [struct.unpack_from('<QQI', bn.fsh[bi], 24 + i * 24) for i in range(6)]
        base = Romfs(bsection.read, blevels, bn.fsh[bi][200:232])
        bfiles, _ = parse_romfs(base)
        if un.fsh[ui][4] != 4:
            raise ValueError('expected BKTR update')
        patch = Patch(un, ui, bsection)
        ulevels = [struct.unpack_from('<QQI', un.fsh[ui], 24 + i * 24) for i in range(6)]
        view = Romfs(patch.vread, ulevels, un.fsh[ui][200:232])
        files, _ = parse_romfs(view)
        lookup = {n: (o, s) for n, o, s in bfiles}
        selected = []
        for name, off, size in files:
            filename = Path(name).name
            if name not in {'boot.lua', 'assetsDirectoryPath', 'startInDirectoryPath'} and (not (name.startswith('Archive/') and (filename.startswith('static~') or filename in {'lua.nx.bea', 'script.nx.bea'}))):
                continue
            relative = Path(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('unsafe member path')
            raw = view.read(off, size)
            old = base.read(*lookup[name]) if name in lookup else None
            dest = work / 'romfs' / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            selected.append({'name': name, 'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest(), 'changed': old != raw})
        manifest = {'title_id': f'{TITLE_ID:016X}', 'version': '1.0.2', 'cnmt_version': 131072, 'base_program': hashes[0], 'update_program': hashes[1], 'base_files': len(bfiles), 'effective_files': len(files), 'files': files, 'selected': selected, 'relocations': len(patch.relocs), 'subsections': len(patch.subs), 'base_verified_data_blocks': len(base.checked), 'effective_verified_data_blocks': len(view.checked), 'base_verified_hash_blocks': len(base.hash_checked), 'effective_verified_hash_blocks': len(view.hash_checked), 'exefs': export_exefs(un, work), 'validation': 'PASS'}
        (work / 'romfs_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        print(json.dumps({k: v for k, v in manifest.items() if k not in {'files', 'selected'}}, ensure_ascii=False, indent=2))
        print('selected', len(selected), 'changed', [r['name'] for r in selected if r['changed']])
        return manifest
    finally:
        bn.f.close()
        un.f.close()
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Original RAR or a directory containing extracted NSPs')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--keys', type=Path, required=True)
    args = parser.parse_args()
    unpack(args.source, args.out, args.keys)
