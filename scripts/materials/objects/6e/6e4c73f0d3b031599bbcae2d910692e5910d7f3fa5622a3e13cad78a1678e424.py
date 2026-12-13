"""Export and validate only the two CPKs and ExeFS needed for the native patch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from night_ns_resources import ResourceReader
from prepare_shini import cnmt, check_program, main_nso
from prepare_sorayume import flat_zbic
from build_bws_patch import CPK
from prepare_bws_translation import translation_table

def prepare(source, work):
    r = ResourceReader(source, work)
    try:
        assert r.nca.title_id == 72093328587153408
        import bktr_romfs as B
        meta, = [offset for name, offset, _ in B.pfs0_list(str(source)) if '.cnmt.' in name]
        info = cnmt(source, meta, r.keys)
        assert info['version'] == 0 and info['title_id'] == r.nca.title_id and (info['kind'] == 128)
        record, = [entry for entry in info['contents'] if entry['kind'] == 1]
        h = check_program(r.nca, record)
        assert h['cnmt_match']
        print('CNMT original Program NCA PASS', h['sha256'], flush=True)
        files = {}
        for name in ('CONTENTS/GAME.cpk', 'CONTENTS/SYSTEM.cpk'):
            offset, length = r.entries[name]
            dst = work / 'resources' / name
            dst.parent.mkdir(exist_ok=True, parents=True)
            digest = hashlib.sha256()
            with dst.open('wb') as out:
                for pos in range(0, length, 8 << 20):
                    block = r.fs.read(offset + pos, min(length - pos, 8 << 20))
                    assert len(block) == min(length - pos, 8 << 20)
                    digest.update(block)
                    out.write(block)
            files[name] = {'bytes': length, 'sha256': digest.hexdigest()}
            print('IVFC resource PASS', name, length, flush=True)
        nso = main_nso(r.nca)
        (work / 'main').write_bytes(nso)
        native = flat_zbic(nso, work)
        (work / 'main.flat').write_bytes(native)
        result = {'title_id': '01002080191CE000', 'version': 0, 'program_sha256': h['sha256'], 'files': files, 'main_sha256': hashlib.sha256(nso).hexdigest(), 'ivfc_blocks': len(r.verified.checked)}
        (work / 'source_verification.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    finally:
        r.close()
    for name in ('GAME', 'SYSTEM'):
        cpk = CPK(str(work / f'resources/CONTENTS/{name}.cpk'))
        try:
            print(name, 'header', {k: v for k, v in cpk.hdr.items() if k in ('Files', 'CpkMode', 'Align', 'GtocOffset', 'EnableFileCrc', 'EnableTocCrc')}, 'dirs', Counter((e['dir'] for e in cpk.entries)).most_common(8), flush=True)
            print(name, 'fonts', [(e['name'], e['FileSize'], e['ExtractSize']) for e in cpk.entries if 'font' in e['name'].lower()], flush=True)
        finally:
            cpk.f.close()
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('work', type=Path)
    a = p.parse_args()
    prepare(a.source, a.work)
