"""Unpack text and reading evidence from the verified Adoration's Kiss NSP.

Uses sibling nsp_plainromfs.py / switch_nca.py and PyCryptodome.
Checks selected data blocks against the IVFC data hash layer; does not claim
validation of Nintendo signatures or the entire hash tree.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import contextlib
import hashlib
import io
import json
import struct
from pathlib import Path
import nsp_plainromfs as nr
import switch_nca as sn
TITLE_ID = '0100050025CF6000'
METADATA = {'Data/Managed/Metadata/global-metadata.dat', 'Data/StreamingAssets/localize.csv', 'Data/StreamingAssets/localize_name.csv', 'Data/StreamingAssets/album_data.csv', 'Data/StreamingAssets/StreamingAssets', 'Data/StreamingAssets/StreamingAssets.manifest', 'Data/globalgamemanagers', 'Data/globalgamemanagers.assets', 'Data/level0', 'Data/resources.assets', 'Data/sharedassets0.assets'}

def unpack(source, keyset, destination, *, expected_title_id=TITLE_ID):
    entries = nr.pfs0(str(source))
    tickets = [e for e in entries if e[0].endswith('.tik')]
    if len(tickets) > 1:
        raise ValueError('multiple tickets; explicitly identify Program NCA first')
    ticket = None
    if tickets:
        with source.open('rb') as src:
            src.seek(tickets[0][1])
            ticket = src.read(tickets[0][2])
    content = max((e for e in entries if e[0].endswith('.nca') and 'cnmt' not in e[0]), key=lambda e: e[2])
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(source), content[1], sn.load_keys(str(keyset)), ticket)
    try:
        levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
        meta = {'source': str(source.resolve()), 'source_bytes': source.stat().st_size, 'nca': content[0], 'title_id': f"{struct.unpack_from('<Q', nca.hdr, 528)[0]:016X}", 'key_generation': nca.gen, 'compression': struct.unpack_from('<QQ', nca.fsh, 376), 'levels': levels, 'nca_type': nca.hdr[517], 'nca_size': struct.unpack_from('<Q', nca.hdr, 520)[0]}
        if meta['title_id'] != expected_title_id or meta['nca_type'] != 0 or meta['nca_size'] != content[2]:
            raise ValueError('wrong edition or NCA type')
        if any(meta['compression']):
            raise ValueError('compressed RomFS is unsupported by this entry')
        view = nr.SecView(nca, levels[-1][0])
        verified = set()
        block_size, data_size = (1 << levels[-1][2], levels[-1][1])

        def verify(number):
            if number in verified:
                return
            off = number * block_size
            if not 0 <= off < data_size:
                raise ValueError('invalid IVFC data block')
            raw = view.read(off, min(block_size, data_size - off))
            digest = hashlib.sha256(raw + b'\x00' * (block_size - len(raw))).digest()
            if digest != nca.read(levels[-2][0] + number * 32, 32):
                raise ValueError(f'IVFC data hash mismatch at block {number}')
            verified.add(number)
        verify(0)
        files, base = nr.parse_romfs(view)
        selected = []
        for name, off, size in files:
            candidate = name.startswith(('Data/StreamingAssets/snr/', 'Data/StreamingAssets/prefab/')) and (not name.endswith('.manifest')) or name in METADATA
            if not candidate:
                continue
            target = (destination / 'romfs' / name).resolve()
            root = (destination / 'romfs').resolve()
            if root not in target.parents:
                raise ValueError('unsafe archive path')
            for number in range(off // block_size, (off + size - 1) // block_size + 1):
                verify(number)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('wb') as out:
                for pos in range(0, size, 8 * 1024 * 1024):
                    out.write(view.read(off + pos, min(8 * 1024 * 1024, size - pos)))
            selected.append((name, size))
        meta.update(files=files, romfs_files=len(files), selected=selected, verified_IVFC_blocks=len(verified), validation='PASS')
        destination.mkdir(parents=True, exist_ok=True)
        (destination / 'romfs_index.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({k: v for k, v in meta.items() if k not in {'files', 'selected', 'levels'}}, ensure_ascii=False, indent=2))
        print('selected', len(selected))
    finally:
        nca.f.close()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--keys', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    unpack(args.source, args.keys, args.out)
if __name__ == '__main__':
    main()
