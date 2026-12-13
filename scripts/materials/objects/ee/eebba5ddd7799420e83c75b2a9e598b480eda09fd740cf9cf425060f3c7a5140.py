# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Prepare the scenario bundle and resources.assets from a Vita 2nd Rumble RAR.

Uses the supplied PKG/work.bin, pkg2zip, psvpfsparser and the existing PSARC
reader. --decrypted reuses a verified app tree. No media is opened or analyzed.
"""
import argparse
import json
import os
import pathlib
import shutil
import struct
import subprocess
from psarc_extract import decompress_entry, parse_names

def psarc_members(path):
    data = path.read_bytes()
    assert data[:4] == b'PSAR' and data[8:12] == b'zlib', data[:12]
    toc, size, count, block_size, flags = struct.unpack('>IIIII', data[12:32])
    assert size >= 30 and 32 + size * count <= toc <= len(data)
    entries = []
    for i in range(count):
        o = 32 + i * size
        entries.append((struct.unpack_from('>I', data, o + 16)[0], int.from_bytes(data[o + 20:o + 25], 'big'), int.from_bytes(data[o + 25:o + 30], 'big')))
    o = 32 + count * size
    assert (toc - o) % 2 == 0
    sizes = struct.unpack('>' + str((toc - o) // 2) + 'H', data[o:toc])
    blocks = []
    o = toc
    for n in sizes:
        n = n or block_size
        blocks.append((o, n))
        o += n
    assert o == len(data)
    assert all((blocks[first][0] == offset for first, length, offset in entries))
    names = parse_names(decompress_entry(data, blocks, entries[0][0], block_size, entries[0][1]))
    assert len(names) == count - 1 and len(set(names)) == len(names)
    return (data, blocks, block_size, list(zip(names, entries[1:])))

def run_logged(args, cwd, log):
    with log.open('wb') as f:
        r = subprocess.run(args, cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        raise RuntimeError(f'Tool failed, exit {r.returncode}; see {log}')

def decrypt_archive(a):
    package = a.out / 'package'
    package.mkdir(parents=True, exist_ok=True)
    listing = subprocess.run([str(a.sevenzip), 'l', '-slt', '-sccUTF-8', '--', str(a.archive.resolve())], capture_output=True, check=True)
    selected = []
    for block in listing.stdout.decode('utf-8').replace('\r\n', '\n').split('\n\n'):
        d = dict((line.split(' = ', 1) for line in block.splitlines() if ' = ' in line))
        if d.get('Folder') != '-':
            continue
        p = pathlib.PureWindowsPath(d['Path'])
        if p.suffix.lower() == '.pkg' or p.name.lower() == 'work.bin':
            assert not p.is_absolute() and '..' not in p.parts
            selected.append(d['Path'])
    assert len(selected) == 2 and sum((s.lower().endswith('.pkg') for s in selected)) == 1
    members = package / 'members.txt'
    members.write_text('\n'.join(selected) + '\n', encoding='utf-8', newline='\n')
    run_logged([str(a.sevenzip), 'x', '-y', '-spd', '-sccUTF-8', '-scsUTF-8', '-bsp0', '-o' + str(package.resolve()), str(a.archive.resolve()), '@' + str(members.resolve())], a.out, a.out / 'rar.log')
    pkg = next(package.rglob('*.pkg'))
    license_path = next(package.rglob('work.bin'))
    work = license_path.read_bytes()
    assert len(work) == 512 and b'PCSG01241' in work
    linked = a.out / 'input.pkg'
    if not linked.exists():
        if pkg.stat().st_dev == a.out.stat().st_dev:
            os.link(pkg, linked)
        else:
            shutil.copyfile(pkg, linked)
    run_logged([str(a.pkg2zip), '-x', str(linked.resolve())], a.out, a.out / 'pkg.log')
    app = a.out / 'app/PCSG01241'
    assert (app / 'sce_pfs').is_dir()
    decrypted = a.out / 'decrypted'
    run_logged([str(a.pfsparser), '-i', str(app.resolve()), '-o', str(decrypted.resolve()), '-k', work[80:96].hex(), '-f', a.f00d], a.pfsparser.resolve().parent, a.out / 'pfs.log')
    log = (a.out / 'pfs.log').read_text(encoding='utf-8', errors='replace')
    assert 'keystone: matched retail hmac' in log
    print('PKG extraction and PFS keystone verification: PASS', flush=True)
    return decrypted

def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--archive', type=pathlib.Path)
    source.add_argument('--decrypted', type=pathlib.Path)
    p.add_argument('--out', required=True, type=pathlib.Path)
    p.add_argument('--sevenzip', type=pathlib.Path, default=__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z'))
    p.add_argument('--pkg2zip', type=pathlib.Path, default=__import__('os').environ.get('PRETRANS_PATH_DB015E482109', 'input/pkg2zip.exe'))
    p.add_argument('--pfsparser', type=pathlib.Path, default=__import__('os').environ.get('PRETRANS_PATH_E47EC0FE24C8', 'input/psvpfsparser.exe'))
    p.add_argument('--f00d', default='cma.henkaku.xyz')
    p.add_argument('--list-only', action='store_true', help='validate PSARC and list selected text members; requires --decrypted')
    a = p.parse_args()
    assert not a.list_only or a.decrypted, '--list-only requires a verified --decrypted tree'
    a.out = a.out.resolve()
    a.out.mkdir(parents=True, exist_ok=True)
    data_root = a.decrypted or decrypt_archive(a)
    scenario = data_root / 'Media/StreamingAssets/scenario/scenario01'
    assert scenario.is_file()
    data, blocks, block_size, members = psarc_members(data_root / 'archive.psarc')
    selected = [(n, e) for n, e in members if n == 'Media/resources.assets']
    assert len(selected) == 1
    print(json.dumps({'psarc_entries': len(members), 'psarc_offset_validation': 'PASS', 'selected': ['Media/StreamingAssets/scenario/scenario01', *[n for n, e in selected]]}, ensure_ascii=False), flush=True)
    if a.list_only:
        return
    dst = a.out / 'Media/StreamingAssets/scenario/scenario01'
    dst.parent.mkdir(parents=True, exist_ok=True)
    if scenario.resolve() != dst.resolve():
        shutil.copyfile(scenario, dst)
    for name, (first, length, offset) in selected:
        target = a.out.joinpath(*pathlib.PurePosixPath(name).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        blob = decompress_entry(data, blocks, first, block_size, length)
        assert len(blob) == length
        target.write_bytes(blob)
    print('Text sources ready for kenka2_extract.py', flush=True)
if __name__ == '__main__':
    main()
