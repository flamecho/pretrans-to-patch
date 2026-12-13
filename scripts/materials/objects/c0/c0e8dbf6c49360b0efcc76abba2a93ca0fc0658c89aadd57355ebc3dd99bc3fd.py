# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export verified text dependencies from the Spiral Memoria Switch v0 NSP."""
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
from Crypto.Cipher import AES
from Crypto.Util import Counter
from spiral_memoria_extract import EXPECTED, FINGERPRINTS
TITLE_ID = 72328967558840320
EVIDENCE = {'Data/Managed/Metadata/global-metadata.dat', 'Data/globalgamemanagers', 'Data/globalgamemanagers.assets', 'Data/resources.assets', 'Data/sharedassets0.assets', 'Data/level0', 'Data/StreamingAssets/StreamingAssets', 'Data/StreamingAssets/StreamingAssets.manifest'}
PREFABS = {'advui.jp', 'charasel.jp', 'prologue.jp', 'album.jp', 'hp.jp'}

def export_exefs(nca, program, out):
    sid, = [i for i in range(4) if nca.secs[i][1] > nca.secs[i][0] and nca.hdr[1024 + i * 512 + 2:1024 + i * 512 + 5] == b'\x01\x02\x03']
    fs = nca.hdr[1024 + sid * 512:1536 + sid * 512]
    start = nca.secs[sid][0]
    high = int.from_bytes(fs[320:328], 'little')

    def read(offset, size):
        aligned = offset & ~15
        pad = offset - aligned
        cipher = AES.new(nca.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=high << 64 | start + aligned >> 4))
        nca.f.seek(program[1] + start + aligned)
        return cipher.decrypt(nca.f.read((pad + size + 15) // 16 * 16))[pad:pad + size]
    po, ps = struct.unpack_from('<QQ', fs, 64)
    ho, hs = struct.unpack_from('<QQ', fs, 48)
    block_size = struct.unpack_from('<I', fs, 40)[0]
    hashes = read(ho, hs)
    if hashlib.sha256(hashes).digest() != fs[8:40]:
        raise ValueError('ExeFS master hash mismatch')
    pfs = read(po, ps)
    if pfs[:4] != b'PFS0':
        raise ValueError('ExeFS PFS0 missing')
    for i, offset in enumerate(range(0, ps, block_size)):
        if hashlib.sha256(pfs[offset:offset + block_size]).digest() != hashes[i * 32:(i + 1) * 32]:
            raise ValueError('ExeFS data hash mismatch')
    count, ss = struct.unpack_from('<II', pfs, 4)
    strings = pfs[16 + count * 24:16 + count * 24 + ss]
    base = 16 + count * 24 + ss
    result = {}
    for i in range(count):
        offset, size, no, _ = struct.unpack_from('<QQII', pfs, 16 + i * 24)
        name = strings[no:strings.index(0, no)].decode('utf-8', 'strict')
        if base + offset + size > len(pfs):
            raise ValueError('ExeFS member exceeds PFS0')
        if name in {'main', 'main.npdm'}:
            raw = pfs[base + offset:base + offset + size]
            target = out / 'exefs' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            result[name] = {'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest()}
    return result

def unpack(source, keyset, out):
    entries = nr.pfs0(str(source))
    meta_entry, = [e for e in entries if e[0].endswith('.cnmt.nca')]
    keys = sn.load_keys(str(keyset))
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
            block = src.read(min(8 << 20, remaining))
            if not block:
                raise ValueError('truncated Program NCA')
            digest.update(block)
            remaining -= len(block)
    if program[2] != program_record['bytes'] or digest.hexdigest() != program_record['sha256']:
        raise ValueError('Program NCA does not match CNMT')
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(source), program[1], keys, ticket)
    try:
        if struct.unpack_from('<Q', nca.hdr, 528)[0] != TITLE_ID or nca.hdr[517] != 0:
            raise ValueError('unexpected Program title or content type')
        if any(struct.unpack_from('<QQ', nca.fsh, 376)):
            raise ValueError('compressed RomFS is unsupported by this entry')
        levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
        view = Romfs(nca.read, levels, nca.fsh[200:232])
        header = struct.unpack('<10Q', view.read(0, 80))
        for i in (1, 3, 5, 7):
            view.read(header[i], header[i + 1])
        files, _ = nr.parse_romfs(view)
        jp = {Path(name).name for name, _, _ in files if name.startswith('Data/StreamingAssets/csr/') and name.endswith('.CSR') and ('_en' not in name)}
        if jp != EXPECTED:
            raise ValueError('unexpected Japanese scenario inventory')
        exported = []
        for name, offset, size in files:
            p = Path(name)
            scenario = name.startswith('Data/StreamingAssets/csr/') and p.name in EXPECTED
            prefab = '/prefab/' in name and p.name in PREFABS
            if not (scenario or prefab or name in EVIDENCE):
                continue
            target = (out / 'romfs' / p).resolve()
            if (out / 'romfs').resolve() not in target.parents:
                raise ValueError('unsafe archive path')
            raw = view.read(offset, size)
            sha = hashlib.sha256(raw).hexdigest()
            if scenario and sha != FINGERPRINTS[p.name]:
                raise ValueError('scenario differs from verified build')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            exported.append({'name': name, 'bytes': size, 'sha256': sha})
        summary = {'title_id': f'{TITLE_ID:016X}', 'version': 0, 'source_bytes': source.stat().st_size, 'program': program[0], 'program_sha256': digest.hexdigest(), 'cnmt_match': True, 'romfs_files': len(files), 'japanese_scripts': len(jp), 'english_scripts_excluded': sum(('/csr/' in n and n.endswith('_en.CSR') for n, _, _ in files)), 'exported': exported, 'IVFC_data_blocks': len(view.checked), 'IVFC_hash_blocks': len(view.hash_checked), 'exefs': export_exefs(nca, program, out), 'integrity': 'PASS: CNMT Program digest, exported RomFS IVFC chains, ExeFS hash layers'}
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
