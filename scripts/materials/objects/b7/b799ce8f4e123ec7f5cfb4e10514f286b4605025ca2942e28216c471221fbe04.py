"""Verify the original Flower & Snow XCI and export only patchable archives."""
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
        assert r.nca.title_id == 72087899529420800
        meta, = [off for name, off, size in parse_xci(str(source)) if '.cnmt.' in name]
        info = cnmt(source, meta, r.keys)
        assert info['title_id'] == r.nca.title_id and info['version'] == 0
        program, = [row for row in info['contents'] if row['kind'] == 1]
        check = check_program(r.nca, program)
        assert check['cnmt_match']
        print('Flower & Snow original Program NCA verification PASS', check['sha256'], flush=True)
        listing = {name: length for name, (off, length) in r.entries.items()}
        (work / 'romfs_files.json').write_text(json.dumps(listing, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        files = {}
        for name in ('CONTENTS/GAME.cpk', 'CONTENTS/GAME_01.cpk', 'CONTENTS/GAME_02.cpk', 'CONTENTS/SYSTEM.cpk'):
            offset, length = r.entries[name]
            dest = work / 'resources' / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            digest = hashlib.sha256()
            with dest.open('xb') as out:
                for pos in range(0, length, 8 << 20):
                    chunk = r.fs.read(offset + pos, min(length - pos, 8 << 20))
                    assert len(chunk) == min(length - pos, 8 << 20)
                    digest.update(chunk)
                    out.write(chunk)
            files[name] = {'bytes': length, 'sha256': digest.hexdigest()}
            print('Verified resource', name, length, flush=True)
        main = main_nso(r.nca)
        (work / 'main').write_bytes(main)
        flat = flat_zbic(main, work)
        (work / 'main.flat').write_bytes(flat)
        report = {'title_id': '01001B900C0E2000', 'version': 0, 'program_sha256': check['sha256'], 'main_sha256': hashlib.sha256(main).hexdigest(), 'files': files, 'ivfc_blocks': len(r.verified.checked)}
        (work / 'source_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    finally:
        r.close()
    for name in files:
        a = CPK(str(work / 'resources' / name))
        try:
            print(name, {k: a.hdr[k] for k in ('Files', 'CpkMode', 'Align', 'GtocOffset', 'EnableFileCrc', 'EnableTocCrc')}, 'directories', Counter((e['dir'] for e in a.entries)).most_common(5), flush=True)
            for e in a.entries:
                if 'font' in e['name'].lower():
                    data = a.raw(e)
                    p = work / 'fonts' / e['file']
                    p.parent.mkdir(exist_ok=True, parents=True)
                    p.write_bytes(data)
                    print('Native font', e['name'], len(data), data[:12].hex(), flush=True)
                elif e['dir'].lower() == 'script':
                    p = work / 'scripts' / Path(name).stem / e['name']
                    p.parent.mkdir(exist_ok=True, parents=True)
                    p.write_bytes(a.raw(e))
        finally:
            a.f.close()
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('work', type=Path)
    a = p.parse_args()
    prepare(a.source, a.work)
