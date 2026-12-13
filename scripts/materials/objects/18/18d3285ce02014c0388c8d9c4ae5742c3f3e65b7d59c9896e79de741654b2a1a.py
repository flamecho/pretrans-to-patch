# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export verified Japanese text dependencies from The Charming Empire Switch v0 NSP."""
import argparse
import contextlib
import hashlib
import io
import json
import struct
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / '_lib'))
import nsp_plainromfs as nr
import switch_nca as sn
from hoshioji_romfs import Romfs, cnmt
from spiral_memoria_unpack import export_exefs
from teikoku_kaleido_extract import EXPECTED, FINGERPRINTS
TITLE_ID = 72064328702484480
EVIDENCE = {'Data/Managed/Metadata/global-metadata.dat', 'Data/globalgamemanagers', 'Data/globalgamemanagers.assets', 'Data/resources.assets', 'Data/sharedassets0.assets', 'Data/level0', 'Data/StreamingAssets/StreamingAssets', 'Data/StreamingAssets/StreamingAssets.manifest'}
PREFABS = {'advui', 'charasel', 'prologue', 'album', 'special'}

def unpack(source, keyset, out):
    entries = nr.pfs0(str(source))
    keys = sn.load_keys(str(keyset))
    meta_entry, = [e for e in entries if e[0].endswith('.cnmt.nca')]
    meta = cnmt(source, meta_entry[1], keys)
    if (meta['title_id'], meta['version'], meta['kind']) != (TITLE_ID, 0, 128):
        raise ValueError('wrong title or version')
    program_record, = [c for c in meta['contents'] if c['kind'] == 1]
    program, = [e for e in entries if e[0] == program_record['id'] + '.nca']
    ticket_entry, = [e for e in entries if e[0].endswith('.tik')]
    digest = hashlib.sha256()
    with source.open('rb') as src:
        src.seek(ticket_entry[1])
        ticket = src.read(ticket_entry[2])
        src.seek(program[1])
        remaining = program[2]
        while remaining:
            raw = src.read(min(8 << 20, remaining))
            if not raw:
                raise ValueError('truncated Program NCA')
            digest.update(raw)
            remaining -= len(raw)
    if digest.hexdigest() != program_record['sha256'] or program[2] != program_record['bytes']:
        raise ValueError('Program NCA does not match CNMT')
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(source), program[1], keys, ticket)
    try:
        if struct.unpack_from('<Q', nca.hdr, 528)[0] != TITLE_ID or nca.hdr[517] != 0 or ticket[672:688] != nca.rights:
            raise ValueError('unexpected title, content type, or ticket')
        if any(struct.unpack_from('<QQ', nca.fsh, 376)):
            raise ValueError('compressed RomFS is unsupported by this entry')
        levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
        view = Romfs(nca.read, levels, nca.fsh[200:232])
        header = struct.unpack('<10Q', view.read(0, 80))
        for i in (1, 3, 5, 7):
            view.read(header[i], header[i + 1])
        files, _ = nr.parse_romfs(view)
        file_meta = view.read(header[7], header[8])
        flat, offset = ([], 0)
        while offset < len(file_meta):
            _, _, data_offset, size, _, length = struct.unpack_from('<IIQQII', file_meta, offset)
            end = offset + 32 + length
            if end > len(file_meta):
                raise ValueError('truncated RomFS file metadata')
            flat.append((header[9] + data_offset, size))
            offset = end + 3 & ~3
        if sorted(flat) != sorted(((offset, size) for _, offset, size in files)):
            raise ValueError('RomFS directory tree omits or duplicates file records')
        jp = {Path(n).name for n, _, _ in files if '/csr/' in n and n.endswith('.CSR') and ('_en' not in n)}
        if jp != EXPECTED:
            raise ValueError('unexpected Japanese scenario inventory')
        exported = []
        for name, offset, size in files:
            p = Path(name)
            scenario = '/csr/' in name and p.name in EXPECTED
            prefab = '/prefab/' in name and p.name in PREFABS
            if not (scenario or prefab or name in EVIDENCE):
                continue
            raw = view.read(offset, size)
            sha = hashlib.sha256(raw).hexdigest()
            if scenario and sha != FINGERPRINTS[p.name]:
                raise ValueError('scenario differs from verified build')
            target = (out / 'romfs' / name).resolve()
            if (out / 'romfs').resolve() not in target.parents:
                raise ValueError('unsafe archive path')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            exported.append({'name': name, 'bytes': size, 'sha256': sha})
        exefs = export_exefs(nca, program, out)
        summary = {'title_id': f'{TITLE_ID:016X}', 'version': 0, 'source_bytes': source.stat().st_size, 'program_sha256': digest.hexdigest(), 'cnmt_match': True, 'romfs_files': len(files), 'metadata_files': len(flat), 'japanese_scripts': len(jp), 'english_scripts_excluded': sum(('/csr/' in n and n.endswith('_en_final.CSR') for n, _, _ in files)), 'exported': exported, 'IVFC_data_blocks': len(view.checked), 'IVFC_hash_blocks': len(view.hash_checked), 'exefs': exefs, 'integrity': 'PASS: CNMT Program digest, exported IVFC chains, ExeFS hash layers'}
        out.mkdir(parents=True, exist_ok=True)
        (out / 'manifest.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        print(json.dumps({k: v for k, v in summary.items() if k != 'exported'}, ensure_ascii=False, indent=2))
        return summary
    finally:
        nca.f.close()
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', required=True, type=Path)
    ap.add_argument('--keys', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    args = ap.parse_args()
    unpack(args.source, args.keys, args.out)
