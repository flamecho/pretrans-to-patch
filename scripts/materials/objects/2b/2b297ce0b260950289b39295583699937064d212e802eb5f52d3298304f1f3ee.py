# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export Japanese Lua and reading evidence from Princess Closet Switch v0 NSP."""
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
from princess_closet_extract import TITLE_ID, SCRIPT_HASH, MAIN_HASH, inventory_hash
EVIDENCE = {'Data/Managed/Metadata/global-metadata.dat', 'Data/globalgamemanagers', 'Data/globalgamemanagers.assets', 'Data/resources.assets', 'Data/level0', 'Data/sharedassets0.assets', 'Data/StreamingAssets/localize.csv', 'Data/StreamingAssets/StreamingAssets', 'Data/StreamingAssets/StreamingAssets.manifest'}
PREFABS = {'advui.jp', 'menu.jp', 'charainfo.jp', 'charasel.jp'}

def unpack(source, keyset, out):
    keys = sn.load_keys(str(keyset))
    entries = nr.pfs0(str(source))
    meta_entry, = [e for e in entries if e[0].endswith('.cnmt.nca')]
    meta = cnmt(source, meta_entry[1], keys)
    if (meta['title_id'], meta['version'], meta['kind']) != (TITLE_ID, 0, 128):
        raise ValueError('unsupported title or version')
    record, = [r for r in meta['contents'] if r['kind'] == 1]
    program, = [e for e in entries if e[0] == record['id'] + '.nca']
    ticket_entry, = [e for e in entries if e[0].endswith('.tik')]
    digest = hashlib.sha256()
    with source.open('rb') as stream:
        stream.seek(ticket_entry[1])
        ticket = stream.read(ticket_entry[2])
        stream.seek(program[1])
        remaining = program[2]
        while remaining:
            block = stream.read(min(8 << 20, remaining))
            if not block:
                raise ValueError('truncated Program NCA')
            digest.update(block)
            remaining -= len(block)
    if program[2] != record['bytes'] or digest.hexdigest() != record['sha256']:
        raise ValueError('Program NCA differs from CNMT')
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(source), program[1], keys, ticket)
    try:
        if struct.unpack_from('<Q', nca.hdr, 528)[0] != TITLE_ID:
            raise ValueError('Program TitleID mismatch')
        if any(struct.unpack_from('<QQ', nca.fsh, 376)):
            raise ValueError('compressed RomFS not supported by this entry')
        levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
        view = Romfs(nca.read, levels, nca.fsh[200:232])
        header = struct.unpack('<10Q', view.read(0, 80))
        for i in (1, 3, 5, 7):
            view.read(header[i], header[i + 1])
        files, _ = nr.parse_romfs(view)
        exported, scenarios = ([], [])
        root = (out / 'romfs').resolve()
        for name, offset, size in files:
            scenario = name.startswith('Data/StreamingAssets/lua/jp/') and name.endswith('.lua')
            if not (scenario or name in EVIDENCE or ('/prefab/' in name and Path(name).name in PREFABS)):
                continue
            target = (root / name).resolve()
            if root not in target.parents:
                raise ValueError('unsafe archive member')
            raw = view.read(offset, size)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            exported.append({'name': name, 'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest()})
            if scenario:
                scenarios.append((name.removeprefix('Data/StreamingAssets/lua/jp/'), raw))
        if inventory_hash(scenarios) != SCRIPT_HASH:
            raise ValueError('Japanese Lua inventory differs from verified build')
        exefs = export_exefs(nca, program, out)
        if exefs['main']['sha256'] != MAIN_HASH:
            raise ValueError('Program differs from the verified display implementation')
        summary = {'title_id': f'{TITLE_ID:016X}', 'version': 0, 'source_bytes': source.stat().st_size, 'program': program[0], 'program_sha256': digest.hexdigest(), 'cnmt_match': True, 'romfs_files': len(files), 'japanese_scripts': len(scenarios), 'other_language_scripts': sum(('/lua/' in n and n.endswith('.lua') and ('/lua/jp/' not in n) for n, _, _ in files)), 'script_sha256': SCRIPT_HASH, 'exported': exported, 'IVFC_data_blocks': len(view.checked), 'IVFC_hash_blocks': len(view.hash_checked), 'exefs': exefs, 'integrity': 'PASS: CNMT Program digest, selected RomFS IVFC chains, ExeFS hash layers'}
        out.mkdir(parents=True, exist_ok=True)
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
    a = ap.parse_args()
    unpack(a.source, a.keys, a.out)
