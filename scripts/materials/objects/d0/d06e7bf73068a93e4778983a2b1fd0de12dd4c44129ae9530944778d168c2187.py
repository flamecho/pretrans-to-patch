# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Prepare あの夜からキミに恋してた text resources from its RAR or NSP.

Use existing PFS0/NCA/IVFC readers, verify the Program title and text-resource
data blocks, and export only the story pool, static tables and Lua metadata.
"""
import argparse
import collections
import contextlib
import hashlib
import io
import json
import struct
import subprocess
from pathlib import Path
import nsp_plainromfs as nr
import switch_nca as sn
TITLE = 72099994325000192
EXPECTED_NSP = 'Irresistible Mistakes [01002690160CA000][USA][v0].nsp'

def extract(source, work, keyset, sevenzip):
    if source.suffix.lower() == '.rar':
        container = work / 'container'
        container.mkdir(parents=True, exist_ok=True)
        nsp = container / EXPECTED_NSP
        if not nsp.exists():
            subprocess.run([str(sevenzip), 'x', '-y', '-bsp0', '-sccUTF-8', str(source), '-o' + str(container), '*.nsp'], check=True)
    elif source.suffix.lower() == '.nsp':
        nsp = source
    else:
        raise ValueError('expected this edition RAR or NSP')
    entries = nr.pfs0(str(nsp))
    tickets = [e for e in entries if e[0].endswith('.tik')]
    if len(tickets) != 1:
        raise ValueError('expected one base title ticket')
    with nsp.open('rb') as stream:
        stream.seek(tickets[0][1])
        ticket = stream.read(tickets[0][2])
    content = max((e for e in entries if e[0].endswith('.nca') and 'cnmt' not in e[0]), key=lambda e: e[2])
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(nsp), content[1], sn.load_keys(str(keyset)), ticket)
    try:
        if struct.unpack_from('<Q', nca.hdr, 528)[0] != TITLE or nca.hdr[517] != 0:
            raise ValueError('wrong title or non-Program NCA')
        if struct.unpack_from('<Q', nca.hdr, 520)[0] != content[2]:
            raise ValueError('NCA size mismatch')
        if any(struct.unpack_from('<QQ', nca.fsh, 376)):
            raise ValueError('compressed NCA requires a different reader')
        levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
        data_off, data_size, log2 = levels[-1]
        block_size = 1 << log2
        view = nr.SecView(nca, data_off)
        verified = set()

        def verify_block(number):
            if number in verified:
                return
            off = number * block_size
            if not 0 <= off < data_size:
                raise ValueError('IVFC block outside data layer')
            raw = view.read(off, min(block_size, data_size - off))
            digest = hashlib.sha256(raw + b'\x00' * (block_size - len(raw))).digest()
            if digest != nca.read(levels[-2][0] + number * 32, 32):
                raise ValueError('RomFS data hash mismatch')
            verified.add(number)
        verify_block(0)
        files, base = nr.parse_romfs(view)
        selected = []
        for name, off, size in files:
            if name in {'boot.lua', 'assetsDirectoryPath', 'startInDirectoryPath', 'Archive/script.nx.bea', 'Archive/lua.nx.bea'} or name.startswith('Archive/static~'):
                for number in range(off // block_size, (off + size - 1) // block_size + 1):
                    verify_block(number)
                dest = work / 'romfs' / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open('wb') as output:
                    for pos in range(0, size, 8 * 1024 * 1024):
                        output.write(view.read(off + pos, min(8 * 1024 * 1024, size - pos)))
                selected.append((name, size))
        if not any((name == 'Archive/script.nx.bea' for name, _ in selected)):
            raise ValueError('missing Bezel story pool')
        manifest = {'source': str(source), 'nsp': nsp.name, 'title_id': f'{TITLE:016X}', 'nca': content[0], 'romfs_files': len(files), 'folders': dict(collections.Counter((name.split('/')[0] for name, _, _ in files))), 'files': files, 'selected': selected, 'verified_IVFC_blocks': len(verified), 'IVFC_validation': 'PASS'}
        work.mkdir(parents=True, exist_ok=True)
        (work / 'romfs_index.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({k: v for k, v in manifest.items() if k not in {'files', 'folders', 'selected'}}, ensure_ascii=False, indent=2))
        return manifest
    finally:
        nca.f.close()
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--keyset', type=Path, required=True)
    parser.add_argument('--sevenzip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z')))
    args = parser.parse_args()
    extract(args.source, args.work, args.keyset, args.sevenzip)
