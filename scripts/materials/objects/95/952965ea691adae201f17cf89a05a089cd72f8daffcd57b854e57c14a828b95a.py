# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Prepare verified Kings of Paradise 1.0.3 text resources from RARs or NSPs.

Reuse the SCNE platform's NCA/BKTR and full IVFC hash-chain readers. Validate
application/update CNMT and Program digests, export the effective text pool,
static tables, Lua and layout metadata, and record update coverage.
"""
import argparse
import collections
import hashlib
import json
import struct
import subprocess
from pathlib import Path
import bktr_romfs as B
from _lib.hoshioji_romfs import Patch, Romfs, cnmt, check_program
from nsp_plainromfs import parse_romfs
TITLE = 72337488787021824
BASE_NAME = 'Kings of Paradise [0100FE9013182000][v0].nsp'
UPDATE_NAME = 'Kings of Paradise [0100FE9013182800][v196608].nsp'

def unpack(source, work, keyset, sevenzip, update_source=None):
    work.mkdir(parents=True, exist_ok=True)
    if source.is_dir():

        def container(name, pattern):
            path = source / name
            if path.exists():
                return path
            archives = list(source.glob(pattern))
            if len(archives) != 1:
                raise ValueError('expected one ' + pattern + ' archive')
            destination = work / 'container'
            destination.mkdir(parents=True, exist_ok=True)
            path = destination / name
            if not path.exists():
                subprocess.run([str(sevenzip), 'x', '-y', '-bsp0', '-sccUTF-8', str(archives[0]), '-o' + str(destination), name], check=True)
            if not path.exists():
                raise ValueError('expected NSP was not extracted: ' + name)
            return path
        base_path = container(BASE_NAME, '*-NSwTcH-[[]BASE]-NSP-*.rar')
        update_path = update_source or container(UPDATE_NAME, '*-NSwTcH-NSP-Update103-*.rar')
    elif source.suffix.lower() == '.nsp' and update_source is not None:
        base_path, update_path = (source, update_source)
    else:
        raise ValueError('supply the source directory, or base NSP plus --update')
    keys = B.load_keys(str(keyset))
    opened = []

    def package(path, kind):
        entries = B.pfs0_list(str(path))
        metadata, = [e for e in entries if '.cnmt.' in e[0]]
        table = cnmt(path, metadata[1], keys)
        if table['kind'] != kind:
            raise ValueError('wrong CNMT content type')
        record, = [r for r in table['contents'] if r['kind'] == 1]
        entry, = [e for e in entries if e[0] == record['id'] + '.nca']
        tickets = [e for e in entries if e[0].endswith('.tik')]
        ticket_path = None
        if tickets:
            ticket, = tickets
            with path.open('rb') as f:
                f.seek(ticket[1])
                ticket_data = f.read(ticket[2])
            ticket_path = work / ('ticket_' + str(kind) + '.tik')
            ticket_path.write_bytes(ticket_data)
        nca = B.Nca(str(path), keys, str(ticket_path) if ticket_path else None, off=entry[1], size=entry[2])
        opened.append(nca)
        summary = {k: v for k, v in table.items() if k != 'contents'}
        summary['title_id'] = f"{table['title_id']:016X}"
        summary['related_id'] = f"{table['related_id']:016X}"
        summary['program'] = check_program(nca, record)
        if not summary['program']['cnmt_match']:
            raise ValueError('Program digest differs from CNMT')
        return (nca, table, summary)
    try:
        bn, application, base_summary = package(base_path, 128)
        un, update, update_summary = package(update_path, 129)
        if application['title_id'] != TITLE or application['version'] != 0 or update['related_id'] != TITLE or (update['title_id'] != application['related_id']) or (update['version'] != 196608) or (bn.title_id != TITLE) or (un.title_id != TITLE):
            raise ValueError('not the verified Kings application and 1.0.3 update')
        bi, = [i for i, (s, e) in enumerate(bn.secs) if e > s and bn.fsh[i][3] == 3]
        ui, = [i for i, (s, e) in enumerate(un.secs) if e > s and un.fsh[i][3] == 3]
        if any((struct.unpack_from('<QQ', n.fsh[i], 376)[0] for n, i in ((bn, bi), (un, ui)))):
            raise ValueError('compressed NCA needs a different reader')
        base_section = B.pick_romfs_reader(bn, bi)
        blevels = [struct.unpack_from('<QQI', bn.fsh[bi], 24 + i * 24) for i in range(6)]
        base_view = Romfs(base_section.read, blevels, bn.fsh[bi][200:232])
        bfiles, _ = parse_romfs(base_view)
        if un.fsh[ui][4] != 4:
            raise ValueError('expected BKTR update RomFS')
        patch = Patch(un, ui, base_section)
        ulevels = [struct.unpack_from('<QQI', un.fsh[ui], 24 + i * 24) for i in range(6)]
        view = Romfs(patch.vread, ulevels, un.fsh[ui][200:232])
        files, _ = parse_romfs(view)
        lookup = {name: (off, size) for name, off, size in bfiles}
        selected = []
        for name, off, size in files:
            filename = Path(name).name
            if filename not in {'boot.lua', 'assetsDirectoryPath', 'startInDirectoryPath'} and (not (name.startswith('Archive/') and (not filename.startswith('texture')))):
                continue
            raw = view.read(off, size)
            dest = work / 'romfs' / name
            if (work / 'romfs').resolve() not in dest.resolve().parents:
                raise ValueError('unsafe resource path')
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            old = base_view.read(*lookup[name]) if name in lookup else None
            selected.append({'name': name, 'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest(), 'changed': old != raw})
        update_summary.update(relocations=len(patch.relocs), subsections=len(patch.subs))
        summary = {'base': base_summary, 'update': update_summary, 'files': files, 'base_files': len(bfiles), 'effective_files': len(files), 'extensions': dict(collections.Counter((Path(n).suffix for n, _, _ in files))), 'selected': selected, 'base_verified_blocks': len(base_view.checked), 'update_verified_blocks': len(view.checked), 'hash_chain': 'PASS'}
        (work / 'unpack.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({k: v for k, v in summary.items() if k not in {'files', 'selected'}}, ensure_ascii=False, indent=2))
        print('changed dependencies:', [s['name'] for s in selected if s['changed']])
        return summary
    finally:
        for n in opened:
            n.f.close()
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--update', type=Path, help='1.0.3 NSP when source is a base NSP')
    parser.add_argument('--keyset', type=Path, required=True)
    parser.add_argument('--sevenzip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z')))
    args = parser.parse_args()
    unpack(args.source, args.work, args.keyset, args.sevenzip, args.update)
