"""Read Volonte's bundled official update, checking CNMT and the RomFS hash tree."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import sys
SCRIPTS = Path(_ptp_config.value('input_e2a8c296f3'))
sys.path.insert(0, str(SCRIPTS))
import bktr_romfs as B
from nca_stream_romfs import parse_xci
from nsp_plainromfs import parse_romfs
from _lib.hoshioji_romfs import Patch, Romfs, cnmt, check_program

def prepare(work, source=None):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    if source is None:
        source, = Path(_ptp_config.value('input_e8414e812f')).glob('*魔女と亡霊*.xci')
    source = Path(source)
    keys = B.load_keys(_ptp_config.value('input_c26f853eb3'))
    entries = {name: (offset, size) for name, offset, size in parse_xci(str(source))}
    metadata = [cnmt(source, offset, keys) for name, (offset, _) in entries.items() if '.cnmt.' in name]
    application, = [m for m in metadata if m['kind'] == 128]
    update, = [m for m in metadata if m['kind'] == 129]
    assert application['title_id'] == 72253032733720576
    assert update['related_id'] == application['title_id']
    assert application['related_id'] == update['title_id']
    tickets = {}
    with source.open('rb') as stream:
        for name, (offset, size) in entries.items():
            if name.endswith('.tik'):
                stream.seek(offset)
                data = stream.read(size)
                target = work / Path(name).name
                target.write_bytes(data)
                tickets[data[672:688]] = target
    opened = []
    try:
        programs = []
        for info in (application, update):
            record, = [r for r in info['contents'] if r['kind'] == 1]
            name = record['id'] + '.nca'
            offset, size = entries[name]
            ticket = next(iter(tickets.values())) if info is update else None
            nca = B.Nca(str(source), keys, str(ticket) if ticket else None, off=offset, size=size)
            opened.append(nca)
            assert nca.title_id == application['title_id']
            if any(nca.rights):
                assert tickets[nca.rights] == ticket
            digest = check_program(nca, record)
            assert digest['cnmt_match'], name
            print('CNMT Program SHA256 PASS', name, flush=True)
            programs.append((nca, {'name': name, 'bytes': size, **digest}))
        (base, base_info), (patched, update_info) = programs
        bi, = [i for i in range(4) if base.fsh[i][8:12] == b'IVFC' and base.fsh[i][4] != 4]
        ui, = [i for i in range(4) if patched.fsh[i][8:12] == b'IVFC' and patched.fsh[i][4] == 4]
        raw_base = B.pick_romfs_reader(base, bi)
        patch = Patch(patched, ui, raw_base)
        levels = [struct.unpack_from('<QQI', patched.fsh[ui], 24 + i * 24) for i in range(6)]
        assert patch.romfs == levels[-1][0]
        view = Romfs(patch.vread, levels, patched.fsh[ui][200:232])
        files, _ = parse_romfs(view)
        exported = []
        pattern = re.compile('Data/(?:resources\\.assets(?:\\.resS)?|StreamingAssets/aa/catalog\\.json|StreamingAssets/aa/Switch/naninovel-(?:scripts|textprinters|choicehandlers|ui)_.*\\.bundle)$')
        for name, offset, size in files:
            if not pattern.fullmatch(name):
                continue
            relative = Path(name)
            assert not relative.is_absolute() and '..' not in relative.parts
            blob = view.read(offset, size)
            dest = work / 'resources' / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(blob)
            exported.append({'name': name, 'bytes': size, 'sha256': hashlib.sha256(blob).hexdigest()})
            print('Verified update resource', name, size, flush=True)
        assert len(exported) == 7, len(exported)
        scripts, = [row for row in exported if '/naninovel-scripts_' in row['name']]
        assert scripts['name'].endswith('0448084b487c0c10f5d4c66d40bc5c42.bundle')
        manifest = {'application_id': f"{application['title_id']:016X}", 'source': str(source), 'source_bytes': source.stat().st_size, 'base_version': application['version'], 'effective_version': update['version'], 'base_program': base_info, 'update_program': update_info, 'official_update': True, 'cnmt_program_hashes': 'PASS', 'ivfc_dependencies': 'PASS', 'verified_data_blocks': len(view.checked), 'verified_hash_blocks': len(view.hash_checked), 'relocations': len(patch.relocs), 'subsections': len(patch.subs), 'resources': exported}
        (work / 'source_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (work / 'title.txt').write_text(manifest['application_id'] + '\n', encoding='ascii')
        return manifest
    finally:
        for nca in opened:
            nca.f.close()
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=Path(__file__).resolve().parents[1] / _ptp_config.value('input_b183a772a4'))
    parser.add_argument('--source', type=Path)
    args = parser.parse_args()
    prepare(args.work, args.source)
