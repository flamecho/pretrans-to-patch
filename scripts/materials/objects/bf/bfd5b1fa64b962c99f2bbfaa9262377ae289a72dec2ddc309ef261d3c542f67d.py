# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export text dependencies from Byakko-tai Samurai Boys (Switch US v0)."""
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
TITLE_ID = 72263890239143936
SCRIPTS = {f'adv{x}_en.CSR' for x in ('00', '10', '20', '31', '32', '33', '34', '35', '36', '38')}
PREFABS = {'advui.en', 'charasel.en', 'prologue.en', 'album.en', 'hp.en', 'prefab', 'lvup'}

def unpack(source, keyset, out):
    entries = nr.pfs0(str(source))
    keys = sn.load_keys(str(keyset))
    meta_entry, = [e for e in entries if e[0].endswith('.cnmt.nca')]
    meta = cnmt(source, meta_entry[1], keys)
    if (meta['title_id'], meta['version'], meta['kind']) != (TITLE_ID, 0, 128):
        raise ValueError('expected Byakko-tai Samurai Boys US base v0')
    content, = [c for c in meta['contents'] if c['kind'] == 1]
    program, = [e for e in entries if e[0] == content['id'] + '.nca']
    ticket_entry, = [e for e in entries if e[0].endswith('.tik')]
    digest = hashlib.sha256()
    with source.open('rb') as src:
        src.seek(ticket_entry[1])
        ticket = src.read(ticket_entry[2])
        src.seek(program[1])
        remaining = program[2]
        while remaining:
            block = src.read(min(8 << 20, remaining))
            if not block:
                raise ValueError('truncated Program NCA')
            digest.update(block)
            remaining -= len(block)
    if program[2] != content['bytes'] or digest.hexdigest() != content['sha256']:
        raise ValueError('Program NCA differs from CNMT')
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(source), program[1], keys, ticket)
    try:
        if struct.unpack_from('<Q', nca.hdr, 528)[0] != TITLE_ID or nca.hdr[517] != 0:
            raise ValueError('wrong Program NCA')
        if any(struct.unpack_from('<QQ', nca.fsh, 376)):
            raise ValueError('compressed RomFS is unsupported by this entry')
        levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
        view = Romfs(nca.read, levels, nca.fsh[200:232])
        header = struct.unpack('<10Q', view.read(0, 80))
        for i in (1, 3, 5, 7):
            view.read(header[i], header[i + 1])
        files, _ = nr.parse_romfs(view)
        physical = view.read(header[7], header[8])
        pos = 0
        physical_count = 0
        while pos < len(physical):
            name_len = struct.unpack_from('<I', physical, pos + 28)[0]
            pos += 32 + (name_len + 3 & ~3)
            physical_count += 1
        if pos != len(physical) or physical_count != len(files):
            raise ValueError('RomFS file table traversal is incomplete')
        scenarios = {Path(n).name for n, _, _ in files if '/csr/' in n and n.endswith('.CSR')}
        if scenarios != SCRIPTS:
            raise ValueError('unexpected scenario inventory')
        exported = []
        for name, offset, size in files:
            p = Path(name)
            scenario = p.name in SCRIPTS and '/csr/' in name
            prefab = '/prefab/' in name and p.name in PREFABS
            evidence = name.startswith('Data/') and '/StreamingAssets/' not in name and ('/Resources/' not in name) and ('/Managed/Resources/' not in name)
            evidence |= p.name in {'StreamingAssets', 'StreamingAssets.manifest', 'localize.csv'}
            if not (scenario or prefab or evidence):
                continue
            target = (out / 'romfs' / p).resolve()
            if (out / 'romfs').resolve() not in target.parents:
                raise ValueError('unsafe resource path')
            raw = view.read(offset, size)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            exported.append({'name': name, 'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest()})
        summary = {'title_id': f'{TITLE_ID:016X}', 'version': 0, 'source_bytes': source.stat().st_size, 'program': program[0], 'program_sha256': digest.hexdigest(), 'cnmt_match': True, 'romfs_files': len(files), 'english_scripts': len(scenarios), 'exported': exported, 'IVFC_data_blocks': len(view.checked), 'IVFC_hash_blocks': len(view.hash_checked), 'exefs': export_exefs(nca, program, out), 'integrity': 'PASS: CNMT Program digest, exported RomFS IVFC chains, ExeFS hash layers'}
        (out / 'romfs_manifest.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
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
