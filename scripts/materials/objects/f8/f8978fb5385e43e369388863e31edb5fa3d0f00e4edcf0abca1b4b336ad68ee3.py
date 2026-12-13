"""Verify and inspect the supplied native Beasts and Princesses XCI."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from night_ns_resources import ResourceReader
from prepare_shini import cnmt, check_program, main_nso
from prepare_sorayume import flat_zbic
from nca_stream_romfs import parse_xci
from build_bws_patch import CPK

def prepare(source, work):
    r = ResourceReader(source, work)
    try:
        assert r.nca.title_id == 72115868642516992
        meta, = [offset for name, offset, size in parse_xci(str(source)) if '.cnmt.' in name]
        info = cnmt(source, meta, r.keys)
        assert info['title_id'] == r.nca.title_id and info['version'] == 0
        program, = [entry for entry in info['contents'] if entry['kind'] == 1]
        result = check_program(r.nca, program)
        assert result['cnmt_match']
        print('Beasts original Program CNMT SHA-256 PASS', result['sha256'], flush=True)
        listing = {name: length for name, (offset, length) in r.entries.items()}
        (work / 'romfs_files.json').write_text(json.dumps(listing, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        wanted = [name for name in r.entries if name.lower().endswith('.cpk') and any((word in name.lower() for word in ('game', 'system', 'script', 'story', 'font')))]
        print('Patchable CPKs', [(name, listing[name]) for name in wanted], flush=True)
        files = {}
        for name in wanted:
            offset, length = r.entries[name]
            dest = work / 'resources' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            with dest.open('xb') as out:
                for pos in range(0, length, 8 << 20):
                    chunk = r.fs.read(offset + pos, min(length - pos, 8 << 20))
                    assert len(chunk) == min(length - pos, 8 << 20)
                    out.write(chunk)
                    digest.update(chunk)
            files[name] = {'bytes': length, 'sha256': digest.hexdigest()}
            print('Verified CPK resource', name, length, flush=True)
        nso = main_nso(r.nca)
        (work / 'main').write_bytes(nso)
        (work / 'main.flat').write_bytes(flat_zbic(nso, work))
        report = {'title_id': '010035001D1B2000', 'version': 0, 'program_sha256': result['sha256'], 'main_sha256': hashlib.sha256(nso).hexdigest(), 'files': files, 'ivfc_blocks': len(r.verified.checked)}
        (work / 'source_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    finally:
        r.close()
    for name in wanted:
        a = CPK(str(work / 'resources' / name))
        try:
            print(name, {k: a.hdr[k] for k in ('Files', 'CpkMode', 'Align', 'GtocOffset', 'EnableFileCrc', 'EnableTocCrc')}, Counter((e['dir'] for e in a.entries)).most_common(8), flush=True)
            for e in a.entries:
                if e['dir'].lower().startswith('script') or ('font' in e['name'].lower() and e['name'].lower().endswith('.ffu')):
                    data = a.raw(e)
                    out = work / ('fonts' if 'font' in e['name'].lower() else 'scripts') / Path(name).stem / e['name']
                    out.parent.mkdir(exist_ok=True, parents=True)
                    out.write_bytes(data)
                    if 'font' in e['name'].lower():
                        print('Font resource', e['name'], len(data), data[:16].hex(), flush=True)
        finally:
            a.f.close()
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('work', type=Path)
    a = p.parse_args()
    prepare(a.source, a.work)
