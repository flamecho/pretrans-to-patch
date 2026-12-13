"""Read and validate The Reaper and the Girl's effective 1.0.2 text/font inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_06afedc74d as _ptp_config
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
SCRIPTS = Path(_ptp_config.value('input_4a5ad0e813'))
sys.path.insert(0, str(SCRIPTS))
import bktr_romfs as B
from _lib.hoshioji_romfs import Patch, Romfs, cnmt, check_program
from nsp_plainromfs import parse_romfs
from _lib import gss_lsdarc as archive
ID = 72250696158724096

def sha(data):
    return hashlib.sha256(data).hexdigest()

def program(source, kind, keys, work, opened):
    filelist = B.pfs0_list(str(source))
    entries = {n: (o, s) for n, o, s in filelist}
    offset, = [o for n, o, _ in filelist if n.endswith('.cnmt.nca')]
    info = cnmt(source, offset, keys)
    assert info['kind'] == kind and info['title_id'] == ID + (2048 if kind == 129 else 0)
    assert info['related_id'] == ID + (0 if kind == 129 else 2048)
    record, = [r for r in info['contents'] if r['kind'] == 1]
    payload = record['id'] + '.nca'
    offset, size = entries[payload]
    ticket, = [(n, o, s) for n, o, s in filelist if n.endswith('.tik')]
    with source.open('rb') as f:
        f.seek(ticket[1])
        ticket_bytes = f.read(ticket[2])
    p = work / Path(ticket[0]).name
    p.write_bytes(ticket_bytes)
    nca = B.Nca(str(source), keys, str(p), off=offset, size=size)
    opened.append(nca)
    assert nca.title_id == ID and ticket_bytes[672:688] == nca.rights
    digest = check_program(nca, record)
    assert digest['cnmt_match']
    print('CNMT Program PASS', source.name, digest['sha256'], flush=True)
    return (nca, {'version': info['version'], 'bytes': size, 'sha256': digest['sha256'], 'source': str(source)})

def romfs(nca, sid, read):
    fs = nca.fsh[sid]
    levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
    return Romfs(read, levels, fs[200:232])

def main_nso(nca):
    for sid, (start, end) in enumerate(nca.secs):
        fs = nca.fsh[sid]
        if end <= start or fs[8:12] == b'IVFC':
            continue
        block_size, count = struct.unpack_from('<II', fs, 40)
        if not (0 < block_size < 1 << 28 and 2 <= count <= 4):
            continue
        regions = [struct.unpack_from('<QQ', fs, 48 + j * 16) for j in range(count)]
        hash_offset, hash_len = regions[0]
        data_offset, data_len = regions[-1]
        for key in set(nca.alt_keys + list(nca.keys_by_sec.values())):
            sec = B.SecReader(nca, sid, key=key)
            if sec.read(data_offset, 4) != b'PFS0':
                continue
            table = sec.read(hash_offset, hash_len)
            assert hashlib.sha256(table).digest() == fs[8:40]
            data = sec.read(data_offset, data_len)
            assert len(data) == data_len
            for i, offset in enumerate(range(0, data_len, block_size)):
                assert hashlib.sha256(data[offset:offset + block_size]).digest() == table[32 * i:32 * (i + 1)]
            files, strings = struct.unpack_from('<II', data, 4)
            names_at = 16 + 24 * files
            start_data = names_at + strings
            for i in range(files):
                off, n, name_at, _ = struct.unpack_from('<QQII', data, 16 + 24 * i)
                name_end = data.index(0, names_at + name_at)
                if data[names_at + name_at:name_end] == b'main':
                    blob = data[start_data + off:start_data + off + n]
                    assert len(blob) == n and blob.startswith(b'NSO0')
                    return blob
    raise RuntimeError('The update main NSO was not found in a verified ExeFS')

def prepare(base_path, update_path, work):
    work.mkdir(parents=True, exist_ok=True)
    resources = work / 'resources'
    resources.mkdir(exist_ok=True)
    keys = B.load_keys(_ptp_config.value('input_6a0eebb3f8'))
    opened = []
    try:
        base, base_summary = program(base_path, 128, keys, work, opened)
        upd, upd_summary = program(update_path, 129, keys, work, opened)
        assert base_summary['version'] == 0 and upd_summary['version'] == 131072
        bs, = [i for i, fs in enumerate(base.fsh) if fs[8:12] == b'IVFC' and fs[4] != 4]
        us, = [i for i, fs in enumerate(upd.fsh) if fs[8:12] == b'IVFC' and fs[4] == 4]
        base_raw = B.pick_romfs_reader(base, bs)
        base_verified = romfs(base, bs, base_raw.read)
        patch = Patch(upd, us, base_raw)
        effective = romfs(upd, us, patch.vread)
        assert patch.romfs == effective.offset
        original_files, _ = parse_romfs(base_verified)
        files, _ = parse_romfs(effective)
        original = {name: (offset, length) for name, offset, length in original_files}
        names = {'SCRDATA.BIN', 'SCRDATA.ARC', 'FONTDATA.BIN', 'FONTDATA.ARC'}
        result = {}
        for path, offset, n in files:
            name = Path(path).name
            if name not in names and path.lower() != 'data/unicode_sjis.dat':
                continue
            assert name not in result
            updated = effective.read(offset, n)
            old = base_verified.read(*original[path])
            assert updated == old, path
            (resources / name).write_bytes(updated)
            result[name] = {'path': path, 'bytes': n, 'sha256': sha(updated), 'equal_to_base': True}
            print('Effective RomFS PASS', path, n, flush=True)
        assert names <= set(result)
        (work / 'romfs_file_index.json').write_text(json.dumps({path: size for path, _, size in files}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        main = main_nso(upd)
        (work / 'main').write_bytes(main)
        entries, data = archive.load(resources / 'FONTDATA.BIN', resources / 'FONTDATA.ARC')
        fonts = {}
        for entry in entries:
            blob = archive.unpack_entry(data, entry)
            name = entry['name']
            assert Path(name).name == name
            (work / (name + '.bin')).write_bytes(blob)
            fonts[name] = len(blob)
        print('Verified update main and font resources', len(main), fonts, flush=True)
        summary = {'application_id': f'{ID:016X}', 'base': base_summary, 'update': upd_summary, 'romfs': result, 'main_update_sha256': sha(main), 'fonts': fonts, 'ivfc_blocks': len(effective.checked)}
        (work / 'source_verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    finally:
        for nca in opened:
            nca.f.close()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    a = p.parse_args()
    base, = [f for f in a.work.glob('*.nsp') if '[0100AFA01750C000]' in f.name]
    update, = [f for f in a.work.glob('*.nsp') if '[0100AFA01750C800]' in f.name]
    prepare(base, update, a.work)
if __name__ == '__main__':
    main()
