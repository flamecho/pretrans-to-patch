# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Prepare verified Manege Switch 1.0.4 external text resources from base/update RAR or NSP."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / '_lib'))
import bktr_romfs as B
from hoshioji_romfs import Patch, Romfs, cnmt
from manege_ks import SOURCE_SHA256, fingerprint
from nsp_plainromfs import parse_romfs
TITLE_ID = 72118411008901120

def package(source, out, label, seven_zip):
    source = source.resolve(strict=True)
    if source.suffix.lower() == '.nsp':
        return source
    if source.suffix.lower() != '.rar':
        raise ValueError('input must be a RAR archive or NSP package')
    dest = out / 'packages' / label
    dest.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(seven_zip), 'x', str(source), '-o' + str(dest), '-aos', '-y', '-bsp0', '-bso0', '-bse1'], check=True)
    candidates = list(dest.rglob('*.nsp'))
    if len(candidates) != 1:
        raise ValueError(f'{label}: expected one NSP archive member')
    return candidates[0]

def open_program(path, keys, out, label):
    entries = B.pfs0_list(str(path))
    meta_entry, = [e for e in entries if e[0].endswith('.cnmt.nca')]
    meta = cnmt(path, meta_entry[1], keys)
    record, = [c for c in meta['contents'] if c['kind'] == 1]
    entry, = [e for e in entries if e[0] == record['id'] + '.nca']
    tickets = [e for e in entries if e[0].endswith('.tik')]
    ticket_path = None
    if tickets:
        ticket, = tickets
        with path.open('rb') as src:
            src.seek(ticket[1])
            ticket_data = src.read(ticket[2])
        ticket_path = out / (label + '.tik')
        ticket_path.write_bytes(ticket_data)
    nca = B.Nca(str(path), keys, str(ticket_path) if ticket_path else None, off=entry[1], size=entry[2])
    if nca.title_id != TITLE_ID or nca.nca_size != entry[2] or entry[2] != record['bytes']:
        nca.f.close()
        raise ValueError(f'{label}: Program TitleID or CNMT size differs')
    return (nca, meta)

def make_view(nca, base_section=None):
    index, = [i for i in range(4) if nca.fsh[i][3] == 3 and nca.secs[i][1] > nca.secs[i][0]]
    levels = [struct.unpack_from('<QQI', nca.fsh[index], 24 + i * 24) for i in range(6)]
    if nca.fsh[index][4] == 4:
        if base_section is None:
            raise ValueError('BKTR section requires matching base')
        reader = Patch(nca, index, base_section)
        read = reader.vread
    else:
        reader = B.pick_romfs_reader(nca, index)
        read = reader.read
    return (Romfs(read, levels, nca.fsh[index][200:232]), reader)

def unpack(args):
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    base_path = package(args.base, out, 'base', args.seven_zip)
    update_path = package(args.update, out, 'update', args.seven_zip)
    keys = B.load_keys(str(args.keys))
    base_nca = update_nca = None
    try:
        base_nca, base_meta = open_program(base_path, keys, out, 'base')
        update_nca, update_meta = open_program(update_path, keys, out, 'update')
        if (base_meta['kind'], base_meta['title_id'], base_meta['version'], base_meta['related_id']) != (128, TITLE_ID, 0, TITLE_ID + 2048):
            raise ValueError('unsupported base version')
        if (update_meta['kind'], update_meta['title_id'], update_meta['version'], update_meta['related_id']) != (129, TITLE_ID + 2048, 262144, TITLE_ID):
            raise ValueError('unsupported update; requires 1.0.4')
        base_view, base_section = make_view(base_nca)
        update_view, _ = make_view(update_nca, base_section)
        exported = {}
        file_counts = {}
        for label, view in (('base', base_view), ('update', update_view)):
            files, _ = parse_romfs(view)
            file_counts[label] = len(files)
            hashes = {}
            for name, offset, size in files:
                relative = Path(name)
                wanted = relative.suffix.lower() in ('.ks', '.csv', '.prj', '.hkt', '.qpi', '.akb')
                if not wanted and (not name.endswith('global-metadata.dat')):
                    continue
                if relative.is_absolute() or relative.drive or '..' in relative.parts:
                    raise ValueError('unsafe RomFS resource name')
                data = view.read(offset, size)
                dest = out / (label + '_resources') / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
                hashes[name.lower()] = {'bytes': size, 'sha256': hashlib.sha256(data).hexdigest()}
            exported[label] = hashes
            print(f'{label}: {len(files)} RomFS files; {len(hashes)} dependencies; {len(view.checked)} verified IVFC data blocks', flush=True)
        ks = out / 'update_resources/Data/StreamingAssets/ks'
        if fingerprint(ks) != SOURCE_SHA256:
            raise ValueError('effective external script content differs from verified 1.0.4')
        manifest = {'title_id': f'{TITLE_ID:016X}', 'version': 262144, 'display_version': '1.0.4', 'romfs_files': file_counts, 'source_fingerprint': SOURCE_SHA256, 'integrity': 'PASS: exported dependencies verified through IVFC hash chain', 'exported': exported}
        (out / 'dependencies.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        print('effective external KS verified; use manege_extract.py --ks', str(ks), flush=True)
    finally:
        if base_nca:
            base_nca.f.close()
        if update_nca:
            update_nca.f.close()
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--update', required=True, type=Path)
    parser.add_argument('--keys', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path, help='task-owned temporary output directory')
    parser.add_argument('--seven-zip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_0282BA9E3AC3', '7z')))
    unpack(parser.parse_args())
