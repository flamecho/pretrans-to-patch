"""Title-scoped source inventory/extraction; no game launch or patch production."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_895dfa7731 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import contextlib
import hashlib
import io
import json
import struct
import sys
import zipfile
import zlib
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
SCRIPTS = Path(_ptp_config.value('input_c0548779aa'))
sys.path.insert(0, str(SCRIPTS))
import nsp_plainromfs as reader
from Crypto.Cipher import AES
from Crypto.Util import Counter
import lz4.block
GAME = Path(_ptp_config.value('input_8a0b40bbf4'))
DONOR = Path(_ptp_config.value('input_029d1b8016'))
OLD = Path(_ptp_config.value('input_fcdc2381a7'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            result.update(data)
    return result.hexdigest()

def dump(name, value):
    (WORK / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def write(path, raw):
    if path.exists():
        assert path.read_bytes() == raw, path
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)

def section_read(nca, sid, offset, length):
    base = nca.secs[sid][0]
    align = offset & ~15
    extra = offset - align
    hi = int.from_bytes(nca.hdr[1024 + sid * 512 + 320:1024 + sid * 512 + 328], 'little')
    initial = hi << 64 | (base + align) // 16
    nca.f.seek(nca.off + base + align)
    cipher = AES.new(nca.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=initial))
    return cipher.decrypt(nca.f.read((length + extra + 15) // 16 * 16))[extra:extra + length]

def main():
    entries = reader.pfs0(GAME)
    assert len(entries) == 6
    with GAME.open('rb') as stream:
        ticket = next((row for row in entries if row[0].endswith('.tik')))
        stream.seek(ticket[1])
        ticket_bytes = stream.read(ticket[2])
    keys = reader.SN.load_keys(str(ROOT / '_sw/prod_fixed.keys'))
    program = max((row for row in entries if row[0].endswith('.nca') and 'cnmt' not in row[0]), key=lambda row: row[2])
    with contextlib.redirect_stdout(io.StringIO()):
        nca = reader.Nca(str(GAME), program[1], keys, ticket_bytes)
    title_id = nca.hdr[528:536][::-1].hex().upper()
    assert title_id == '0100DA201E0DA000'
    for index in range(4):
        if nca.secs[index] == (0, 0):
            assert not any(nca.hdr[640 + index * 32:672 + index * 32])
            continue
        assert hashlib.sha256(nca.hdr[1024 + index * 512:1536 + index * 512]).digest() == nca.hdr[640 + index * 32:672 + index * 32]
    levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
    assert struct.unpack_from('<QQ', nca.fsh, 376) == (0, 0)
    view = reader.SecView(nca, levels[5][0])
    assert struct.unpack('<Q', view.read(0, 8))[0] == 80
    members, _ = reader.parse_romfs(view)
    dump('romfs_inventory.json', [{'path': name, 'offset': offset, 'bytes': size} for name, offset, size in members])
    selected = []
    for name, offset, size in members:
        path = Path(name)
        include = name.endswith(('.CSR', '.csv', '.jp', '.en', '.assets', '.resS', '.resource')) or path.name.startswith('level') or 'global-metadata' in name or (path.name in {'globalgamemanagers', 'boot.config', 'app.info', 'ScriptingAssemblies.json'})
        if not include or any((term in name.lower() for term in ('sound/', 'voice/', '/movie/', '/bgm/'))):
            continue
        raw = view.read(offset, size)
        assert len(raw) == size
        write(WORK / 'romfs' / name, raw)
        selected.append({'path': name, 'bytes': size, 'sha256': sha(raw)})
    dump('extracted_members.json', selected)
    first = section_read(nca, 0, 0, 262144)
    pfs_offset = first.find(b'PFS0')
    assert 0 <= pfs_offset < 65536
    count, strings_size = struct.unpack_from('<II', first, pfs_offset + 4)
    assert count < 100
    string_offset = pfs_offset + 16 + count * 24
    strings = first[string_offset:string_offset + strings_size]
    exefs = []
    for index in range(count):
        offset, size, name_offset, _ = struct.unpack_from('<QQII', first, pfs_offset + 16 + index * 24)
        name = strings[name_offset:strings.index(0, name_offset)].decode('utf-8')
        raw = section_read(nca, 0, string_offset + strings_size + offset, size)
        write(WORK / 'exefs' / name, raw)
        exefs.append({'name': name, 'bytes': size, 'sha256': sha(raw)})
    nso = (WORK / 'exefs/main').read_bytes()
    assert nso[:4] == b'NSO0'
    flags, = struct.unpack_from('<I', nso, 12)
    segments = []
    for index in range(3):
        file_offset, memory, size = struct.unpack_from('<III', nso, 16 + index * 16)
        compressed_size, = struct.unpack_from('<I', nso, 96 + index * 4)
        packed = nso[file_offset:file_offset + (compressed_size if flags & 1 << index else size)]
        raw = lz4.block.decompress(packed, uncompressed_size=size) if flags & 1 << index else packed
        assert len(raw) == size
        if flags & 1 << index + 3:
            assert hashlib.sha256(raw).digest() == nso[160 + index * 32:192 + index * 32]
        segments.append((memory, raw))
    flat = bytearray(max((memory + len(raw) for memory, raw in segments)))
    for memory, raw in segments:
        flat[memory:memory + len(raw)] = raw
    write(WORK / 'main.flat', flat)
    donor_members = []
    with zipfile.ZipFile(DONOR) as archive:
        for item in archive.infolist():
            if item.is_dir():
                continue
            donor_members.append({'name': item.filename, 'bytes': item.file_size, 'encrypted': bool(item.flag_bits & 1)})
            try:
                raw = archive.read(item, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
            except zipfile.BadZipFile as error:
                assert 'File name in directory' in str(error) and (not item.flag_bits & 1)
                archive.fp.seek(item.header_offset)
                header = archive.fp.read(30)
                signature, _, flags, method, _, _, crc, packed_size, raw_size, name_len, extra_len = struct.unpack('<IHHHHHIIIHH', header)
                assert signature == 67324752 and method == item.compress_type and (not flags & 1)
                archive.fp.seek(item.header_offset + 30 + name_len + extra_len)
                packed = archive.fp.read(item.compress_size)
                assert method in (0, 8)
                raw = zlib.decompress(packed, -15) if method == 8 else packed
                assert len(raw) == item.file_size and zlib.crc32(raw) == item.CRC
            if raw.startswith(b'SQLite format 3\x00'):
                write(WORK / 'translation.sqlite', raw)
            elif item.file_size < 100000:
                write(WORK / 'donor_notices' / Path(item.filename).name, raw)
    dump('donor_inventory.json', donor_members)
    with zipfile.ZipFile(OLD) as archive:
        dump('previous_zip_inventory.json', [{'name': i.filename, 'bytes': i.file_size} for i in archive.infolist()])
        for item in archive.infolist():
            if not item.is_dir() and (not item.filename.startswith('atmosphere/')):
                if item.file_size < 500000:
                    write(WORK / 'previous_evidence' / Path(item.filename).name, archive.read(item))
    dump('source_identity.json', {'title_id': title_id, 'build_id': nso[64:96].hex().upper(), 'source': {'path': str(GAME), 'bytes': GAME.stat().st_size, 'sha256': file_sha(GAME)}, 'donor': {'path': str(DONOR), 'sha256': file_sha(DONOR)}, 'previous_patch': {'path': str(OLD), 'sha256': file_sha(OLD)}, 'program_nca': {'name': program[0], 'bytes': program[2], 'fs_header_hashes_verified': True}, 'exefs': exefs, 'flat_sha256': sha(flat), 'nso_segment_hashes_checked': True, 'romfs_members': len(members), 'selected_members': len(selected), 'runtime_tested': False})
    print(json.dumps({'title_id': title_id, 'build_id': nso[64:96].hex().upper(), 'romfs_members': len(members), 'selected_members': len(selected), 'selected_bytes': sum((r['bytes'] for r in selected)), 'donor_members': donor_members}, ensure_ascii=False))
if __name__ == '__main__':
    main()
