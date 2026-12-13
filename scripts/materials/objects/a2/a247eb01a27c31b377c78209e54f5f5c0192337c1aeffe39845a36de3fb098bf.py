"""Verify the effective Haruka 6 DX 1.0.1 application and stream CDAR inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
from pathlib import Path
from night_ns_resources import ResourceReader
from prepare_shini import B, cnmt, check_program, Patch, romfs, main_nso
from prepare_sorayume import flat_zbic
from nca_stream_romfs import parse_xci
from nsp_plainromfs import parse_romfs
TITLE = 72329654659719168

def update_program(source, keys, work):
    listing = B.pfs0_list(str(source))
    meta, = [offset for name, offset, size in listing if name.endswith('.cnmt.nca')]
    info = cnmt(source, meta, keys)
    assert info['kind'] == 129 and info['title_id'] == TITLE + 2048 and (info['related_id'] == TITLE) and (info['version'] == 65536)
    record, = [r for r in info['contents'] if r['kind'] == 1]
    offset, size = next(((offset, size) for name, offset, size in listing if name == record['id'] + '.nca'))
    tickets = [(name, offset, size) for name, offset, size in listing if name.endswith('.tik')]
    ticket = None
    if tickets:
        assert len(tickets) == 1
        name, to, tl = tickets[0]
        with source.open('rb') as f:
            f.seek(to)
            blob = f.read(tl)
        ticket = work / Path(name).name
        ticket.write_bytes(blob)
    nca = B.Nca(str(source), keys, str(ticket) if ticket else None, off=offset, size=size)
    assert nca.title_id == TITLE
    check = check_program(nca, record)
    assert check['cnmt_match']
    print('Haruka update Program CNMT PASS', check['sha256'], flush=True)
    return (nca, {'version': info['version'], 'sha256': check['sha256'], 'source': str(source), 'bytes': size})

def prepare(base_path, update_path, work):
    base = ResourceReader(base_path, work)
    upd = None
    try:
        assert base.nca.title_id == TITLE
        meta, = [offset for name, offset, size in parse_xci(str(base_path)) if '.cnmt.' in name]
        info = cnmt(base_path, meta, base.keys)
        assert info['title_id'] == TITLE and info['version'] == 0 and (info['kind'] == 128)
        record, = [r for r in info['contents'] if r['kind'] == 1]
        checked = check_program(base.nca, record)
        assert checked['cnmt_match']
        print('Haruka base Program CNMT PASS', checked['sha256'], flush=True)
        upd, upd_info = update_program(update_path, base.keys, work)
        bs, = [i for i, fs in enumerate(base.nca.fsh) if fs[8:12] == b'IVFC' and fs[4] != 4]
        us, = [i for i, fs in enumerate(upd.fsh) if fs[8:12] == b'IVFC' and fs[4] == 4]
        original = B.pick_romfs_reader(base.nca, bs)
        patch = Patch(upd, us, original)
        effective = romfs(upd, us, patch.vread)
        assert effective.offset == patch.romfs
        files, _ = parse_romfs(effective)
        index = {name: (offset, size) for name, offset, size in files}
        (work / 'romfs_files.json').write_text(json.dumps({name: size for name, (off, size) in index.items()}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        wanted = [name for name in index if Path(name).name.upper() in ('DATA_ORG.BIN', 'DATA_PK.BIN', 'DATA_CMN.BIN') or ('font' in name.lower() and index[name][1] < 100000000)]
        print('Effective Haruka patchable inputs', [(name, index[name][1]) for name in wanted], flush=True)
        reports = {}
        for name in wanted:
            off, size = index[name]
            dest = work / 'resources' / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            digest = hashlib.sha256()
            old_digest = hashlib.sha256()
            old_entry = base.entries.get(name)
            with dest.open('xb') as out:
                for pos in range(0, size, 8 << 20):
                    blob = effective.read(off + pos, min(size - pos, 8 << 20))
                    assert len(blob) == min(size - pos, 8 << 20)
                    out.write(blob)
                    digest.update(blob)
            if old_entry:
                oldoff, oldsize = old_entry
                for pos in range(0, oldsize, 8 << 20):
                    old_digest.update(base.fs.read(oldoff + pos, min(oldsize - pos, 8 << 20)))
            reports[name] = {'bytes': size, 'sha256': digest.hexdigest(), 'base_sha256': old_digest.hexdigest() if old_entry else None, 'equal_to_base': old_entry is not None and old_entry[1] == size and (old_digest.hexdigest() == digest.hexdigest())}
            print('Effective resource and base comparison PASS', name, reports[name], flush=True)
        main = main_nso(upd)
        (work / 'main').write_bytes(main)
        (work / 'main.flat').write_bytes(flat_zbic(main, work))
        report = {'title_id': f'{TITLE:016X}', 'base': {'version': 0, 'source': str(base_path), 'program_sha256': checked['sha256']}, 'update': upd_info, 'effective_version': '1.0.1', 'main_sha256': hashlib.sha256(main).hexdigest(), 'files': reports, 'base_ivfc_blocks': len(base.verified.checked), 'effective_ivfc_blocks': len(effective.checked), 'runtime_tested': False}
        (work / 'source_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('Effective Haruka 1.0.1 source verification PASS', report['main_sha256'], flush=True)
    finally:
        base.close()
        if upd is not None:
            upd.f.close()
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    a = p.parse_args()
    source = Path(_ptp_config.value('input_d461479120'))
    base, = source.glob('*.xci')
    update, = source.glob('*.nsp')
    prepare(base, update, a.work)
