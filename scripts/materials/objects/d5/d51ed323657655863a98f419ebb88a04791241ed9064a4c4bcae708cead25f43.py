"""Read exact Senjou NSP inputs; extract original text/fonts for approval only."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2e42e111e8 as _ptp_config
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
WORK = Path(__file__).resolve().parent
SOURCE = Path(_ptp_config.value('input_8b50c50f04'))
EXTRACT = Path(_ptp_config.value('input_57a32731ca'))
sys.path.insert(0, str(EXTRACT))
import bktr_romfs as B
from _lib.hoshioji_romfs import Romfs, cnmt, check_program
from nca_stream_romfs import SecRomfs, parse_romfs
from cpk import CPK

def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def read_main(nca):
    for sid, (start, end) in enumerate(nca.secs):
        fs = nca.fsh[sid]
        if end <= start or fs[8:12] == b'IVFC':
            continue
        block_size, count = struct.unpack_from('<II', fs, 40)
        if not (0 < block_size < 1 << 28 and 2 <= count <= 4):
            continue
        regions = [struct.unpack_from('<QQ', fs, 48 + j * 16) for j in range(count)]
        hash_offset, hash_size = regions[0]
        data_offset, data_size = regions[-1]
        for key in set(nca.alt_keys + list(nca.keys_by_sec.values())):
            section = B.SecReader(nca, sid, key=key)
            if section.read(data_offset, 4) != b'PFS0':
                continue
            table = section.read(hash_offset, hash_size)
            assert hashlib.sha256(table).digest() == fs[8:40]
            data = section.read(data_offset, data_size)
            for i, pos in enumerate(range(0, data_size, block_size)):
                assert hashlib.sha256(data[pos:pos + block_size]).digest() == table[i * 32:(i + 1) * 32]
            file_count, strings_size = struct.unpack_from('<II', data, 4)
            names_at = 16 + file_count * 24
            data_at = names_at + strings_size
            for i in range(file_count):
                offset, size, name_at, _ = struct.unpack_from('<QQII', data, 16 + i * 24)
                name_end = data.index(0, names_at + name_at)
                if data[names_at + name_at:name_end] == b'main':
                    result = data[data_at + offset:data_at + offset + size]
                    assert len(result) == size and result.startswith(b'NSO0')
                    return result
    raise ValueError('Verified ExeFS main was not found')

def flat_nso(main):
    import lz4.block
    flags, = struct.unpack_from('<I', main, 12)
    image = bytearray()
    for i, header in enumerate((16, 32, 48)):
        offset, address, size = struct.unpack_from('<III', main, header)
        stored_size, = struct.unpack_from('<I', main, 96 + i * 4)
        chunk = main[offset:offset + (stored_size if flags & 1 << i else size)]
        if flags & 1 << i:
            if flags & 128:
                import zbic
                assert chunk.startswith(b'ZBIC')
                chunk = zbic.decompress(chunk)
            else:
                chunk = lz4.block.decompress(chunk, uncompressed_size=size)
        assert len(chunk) == size and len(image) <= address
        if flags & 8 << i:
            assert hashlib.sha256(chunk).digest() == main[160 + i * 32:192 + i * 32]
        image.extend(b'\x00' * (address - len(image)))
        image.extend(chunk)
    return bytes(image)

def main():
    if (WORK / 'source_verification.json').exists():
        raise RuntimeError('Prepared inputs already exist; verify them before any rerun')
    keys = B.load_keys(_ptp_config.value('input_305c9253f1'))
    entries = B.pfs0_list(str(SOURCE))
    meta_offset, = [offset for name, offset, _ in entries if name.endswith('.cnmt.nca')]
    metadata = cnmt(SOURCE, meta_offset, keys)
    assert metadata['title_id'] == 72093328587153408
    assert metadata['version'] == 0 and metadata['kind'] == 128
    record, = [row for row in metadata['contents'] if row['kind'] == 1]
    program_offset, program_size = {name: (offset, size) for name, offset, size in entries}[record['id'] + '.nca']
    ticket_name, ticket_offset, ticket_size = next((row for row in entries if row[0].endswith('.tik')))
    with SOURCE.open('rb') as stream:
        stream.seek(ticket_offset)
        ticket = stream.read(ticket_size)
    ticket_path = WORK / 'source.tik'
    assert not ticket_path.exists()
    ticket_path.write_bytes(ticket)
    nca = B.Nca(str(SOURCE), keys, str(ticket_path), off=program_offset, size=program_size)
    try:
        assert nca.title_id == metadata['title_id']
        identity = check_program(nca, record)
        assert identity['cnmt_match']
        print('Program identity PASS', identity['sha256'], flush=True)
        sid, = [i for i, fs in enumerate(nca.fsh) if fs[8:12] == b'IVFC']
        fs = nca.fsh[sid]
        levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
        raw = B.pick_romfs_reader(nca, sid)
        verified = Romfs(raw.read, levels, fs[200:232])

        class View:

            def read(self, section, offset, length):
                return verified.read(offset - levels[-1][0], length)
        view = View()
        view.levels = {sid: (b'IVFC', levels, struct.unpack_from('<QQ', fs, 376))}
        romfs = SecRomfs(view, sid)
        files, _ = parse_romfs(romfs)
        save_json(WORK / 'reports/romfs_inventory.json', [{'path': name, 'offset': offset, 'bytes': size} for name, offset, size in files])
        extracted = {}
        for name, offset, size in files:
            if name not in ('CONTENTS/SYSTEM.cpk', 'CONTENTS/GAME.cpk'):
                continue
            path = WORK / 'resources' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            assert not path.exists()
            digest = hashlib.sha256()
            with path.open('wb') as stream:
                for pos in range(0, size, 8 << 20):
                    block = romfs.read(offset + pos, min(8 << 20, size - pos))
                    assert len(block) == min(8 << 20, size - pos)
                    digest.update(block)
                    stream.write(block)
            extracted[name] = {'bytes': size, 'sha256': digest.hexdigest()}
            print('Original resource verified', name, size, flush=True)
        executable = read_main(nca)
        (WORK / 'main').write_bytes(executable)
        flattened = flat_nso(executable)
        (WORK / 'main.flat').write_bytes(flattened)
        result = {'source': str(SOURCE), 'source_bytes': SOURCE.stat().st_size, 'title_id': f'{nca.title_id:016X}', 'content_version': metadata['version'], 'program': identity, 'resources': extracted, 'main_sha256': sha(executable), 'main_flat_sha256': sha(flattened), 'build_id': executable[64:96].hex().upper(), 'ivfc_blocks_verified': len(verified.checked), 'runtime_tested': False, 'font_preview_approved': False, 'patch_produced': False}
        save_json(WORK / 'source_verification.json', result)
    finally:
        nca.f.close()
    inventory = {}
    for base in ('SYSTEM', 'GAME'):
        archive = CPK(str(WORK / f'resources/CONTENTS/{base}.cpk'))
        try:
            inventory[base] = {'members': len(archive.entries), 'directories': dict(Counter((row['dir'] for row in archive.entries)))}
            save_json(WORK / f'reports/{base.lower()}_cpk_inventory.json', archive.entries)
            for row in archive.entries:
                if base == 'SYSTEM' and 'font' in row['name'].lower() or (base == 'GAME' and row['dir'] == 'script'):
                    target = WORK / 'original_members' / base / row['name']
                    assert target.resolve().is_relative_to(WORK.resolve()) and (not target.exists())
                    target.parent.mkdir(parents=True, exist_ok=True)
                    data = archive.raw(row)
                    assert len(data) == row['ExtractSize']
                    target.write_bytes(data)
        finally:
            archive.f.close()
    save_json(WORK / 'reports/carrier_summary.json', inventory)
    print('Original text/font members extracted', inventory, flush=True)
if __name__ == '__main__':
    main()
