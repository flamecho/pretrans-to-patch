"""Read-only source intake and selected extraction; no patch build or game launch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path, PurePosixPath
from datetime import datetime, timezone, timedelta
import contextlib
import hashlib
import io
import json
import struct
import sys
import zipfile
import lz4.block
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
GAME = Path(_ptp_config.value('input_9f358d1a4a'))
DONOR = Path(_ptp_config.value('input_5f6aa6c794'))
OLD = Path(_ptp_config.value('input_f012b561e5'))
EXTRACT_SKILL = Path(_ptp_config.value('input_7e139b88f7'))
PATCH_SKILL = Path(_ptp_config.value('input_525f4609fe'))
sys.path.insert(0, str(EXTRACT_SKILL))
import xci_romfs as xci
import nsp_plainromfs as plain
import cpk
from Crypto.Cipher import AES
from Crypto.Util import Counter

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def dump(name, data):

    def binary(value):
        assert isinstance(value, bytes)
        return {'binary_bytes': len(value), 'sha256': sha(value)}
    (WORK / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, default=binary) + '\n', encoding='utf-8')

def progress(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in (WORK / 'progress.md', Path(_ptp_config.value('input_d8b96c8919'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp}《忍び、恋うつつ NS》{text}\n')

def write(path, raw):
    assert path.resolve().is_relative_to(WORK.resolve())
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, path
    else:
        path.write_bytes(raw)

def open_source():
    partitions = xci.hfs0_partitions(str(GAME))
    roots = [(off, rows) for off, rows in partitions if 'secure' in rows and 'update' in rows]
    assert len(roots) == 1
    root_offset, root_rows = roots[0]
    off, partition_size = root_rows['secure']
    with GAME.open('rb') as stream:
        stream.seek(off)
        header = stream.read(16)
        assert header[:4] == b'HFS0'
        count, string_size = struct.unpack_from('<II', header, 4)
        assert 0 < count < 1000 and string_size < 1000000
        table = stream.read(count * 64)
        names = stream.read(string_size)
    data_start = off + 16 + count * 64 + string_size
    rows = {}
    for i in range(count):
        relative, length, name_offset = struct.unpack_from('<QQI', table, i * 64)
        name = names[name_offset:names.index(0, name_offset)].decode('utf-8')
        base = data_start + relative
        assert base + length <= off + partition_size <= GAME.stat().st_size
        assert name not in rows
        rows[name] = (base, length)
    keys = xci.S.load_keys(str(ROOT / '_sw/prod_fixed.keys'))
    name, (base, size) = max(((name, pair) for name, pair in rows.items() if name.endswith('.nca')), key=lambda item: item[1][1])
    with contextlib.redirect_stdout(io.StringIO()):
        nca = xci.Nca(str(GAME), base, size, keys)
    assert nca.hdr[517] == 0, 'Expected Program NCA, not a guessed largest nonprogram entry'
    for index in range(4):
        if nca.secs[index] == (0, 0):
            continue
        header = nca.hdr[1024 + index * 512:1536 + index * 512]
        assert hashlib.sha256(header).digest() == nca.hdr[640 + index * 32:672 + index * 32]
    assert nca.hdr[1544:1548] == b'IVFC'
    assert struct.unpack_from('<QQ', nca.hdr, 1536 + 376) == (0, 0), 'Compressed RomFS requires another reader'
    files, _ = plain.parse_romfs(nca)
    assert len({name for name, _, _ in files}) == len(files)
    for member, position, length in files:
        pure = PurePosixPath(member)
        assert not pure.is_absolute() and '..' not in pure.parts
        assert position >= 0 and length >= 0 and (nca.romfs + position + length <= size)
    return (nca, files, {'name': name, 'xci_offset': base, 'bytes': size, 'partition_offset': off, 'root_partition_offset': root_offset, 'selected_partition': 'secure', 'fs_header_hashes_verified': True})

class EmbeddedCpk(cpk.CPK):

    def __init__(self, nca, start, size):
        self.nca, self.start, self.size = (nca, start, size)
        self.hdr = cpk.UTF(self._read(16, 1024), 0).rows[0]
        self.files = []
        self._build()
        assert len(self.entries) == self.hdr['Files']
        names = set()
        for entry in self.entries:
            assert entry['name'] not in names and entry['name'] is not None
            names.add(entry['name'])
            assert 0 <= entry['offset'] <= entry['offset'] + entry['FileSize'] <= size

    def _read(self, off, size):
        assert 0 <= off <= off + size <= self.size
        result = self.nca.read(self.start + off, size)
        assert len(result) == size
        return result

    def raw(self, entry):
        packed = self._read(entry['offset'], entry['FileSize'])
        result = cpk.crilayla_decompress(packed) if packed.startswith(b'CRILAYLA') else packed
        assert len(result) == entry['ExtractSize'], entry['name']
        return result

def section_read(nca, sid, offset, length):
    start, stop = nca.secs[sid]
    assert 0 <= offset <= offset + length <= stop - start
    aligned, pad = (offset & ~15, offset & 15)
    high = int.from_bytes(nca.hdr[1024 + sid * 512 + 320:1024 + sid * 512 + 328], 'little')
    counter = high << 64 | (start + aligned) // 16
    nca.f.seek(start + aligned)
    packed = nca.f.read((length + pad + 15) // 16 * 16)
    cipher = AES.new(nca.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=counter))
    result = cipher.decrypt(packed)[pad:pad + length]
    assert len(result) == length
    return result

def main():
    nca, files, program = open_source()
    title = nca.hdr[528:536][::-1].hex().upper()
    assert title == '0100C1E0102B8000'
    dump('romfs_inventory.json', [{'path': name, 'offset': offset, 'bytes': size} for name, offset, size in files])
    selected = []
    cpk_inventory = {}
    for name, offset, size in files:
        if not name.lower().endswith('.cpk'):
            continue
        arc = EmbeddedCpk(nca, offset, size)
        cpk_inventory[name] = {'header': arc.hdr, 'entries': arc.entries}
        if Path(name).name not in ('SYSTEM.cpk', 'STORY_01.cpk', 'STORY_02.cpk'):
            continue
        for entry in arc.entries:
            member = entry['name']
            include = member.upper().endswith(('.FFU', '.GSTR', '.GBIN', '.DAT'))
            if not include:
                continue
            assert not PurePosixPath(member).is_absolute() and '..' not in PurePosixPath(member).parts
            path = WORK / 'source' / Path(name).stem / member
            if '--resume-written-resources' in sys.argv and path.exists():
                raw = path.read_bytes()
                assert len(raw) == entry['ExtractSize']
            else:
                raw = arc.raw(entry)
            write(path, raw)
            selected.append({'archive': name, 'member': member, 'path': path.relative_to(WORK).as_posix(), 'bytes': len(raw), 'sha256': sha(raw)})
        progress(f'{Path(name).name}目录和所需脚本/表/字库已就地读取；不复制完整CPK。累计选取{len(selected)}项。')
    dump('cpk_inventory.json', cpk_inventory)
    dump('selected_members.json', selected)
    first = section_read(nca, 0, 0, 262144)
    pfs = first.find(b'PFS0')
    assert 0 <= pfs < 65536
    count, name_size = struct.unpack_from('<II', first, pfs + 4)
    names_start = pfs + 16 + count * 24
    names = first[names_start:names_start + name_size]
    exefs = []
    for i in range(count):
        off, length, name_off, _ = struct.unpack_from('<QQII', first, pfs + 16 + i * 24)
        name = names[name_off:names.index(0, name_off)].decode('utf-8')
        raw = section_read(nca, 0, names_start + name_size + off, length)
        if name in ('main', 'main.npdm'):
            write(WORK / 'exefs' / name, raw)
        exefs.append({'name': name, 'bytes': length, 'sha256': sha(raw)})
    main_raw = (WORK / 'exefs/main').read_bytes()
    assert main_raw[:4] == b'NSO0'
    segments = []
    flags = struct.unpack_from('<I', main_raw, 12)[0]
    for i in range(3):
        off, memory, length = struct.unpack_from('<III', main_raw, 16 + i * 16)
        packed_size = struct.unpack_from('<I', main_raw, 96 + i * 4)[0]
        packed = main_raw[off:off + (packed_size if flags & 1 << i else length)]
        raw = lz4.block.decompress(packed, uncompressed_size=length) if flags & 1 << i else packed
        assert len(raw) == length
        if flags & 1 << i + 3:
            assert hashlib.sha256(raw).digest() == main_raw[160 + i * 32:192 + i * 32]
        segments.append((memory, raw))
    flat = bytearray(max((memory + len(raw) for memory, raw in segments)))
    for memory, raw in segments:
        flat[memory:memory + len(raw)] = raw
    write(WORK / 'main.flat', bytes(flat))
    notices = []
    with zipfile.ZipFile(DONOR) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            assert info.file_size < 100 * 1024 * 1024
            raw = archive.read(info, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
            if raw.startswith(b'SQLite format 3\x00'):
                path = WORK / 'translation.sqlite'
            else:
                assert len(raw) < 1000000
                path = WORK / 'donor_notices' / Path(info.filename).name
            write(path, raw)
            notices.append({'member': info.filename, 'bytes': len(raw), 'sha256': sha(raw)})
    dump('donor_members.json', notices)
    old_inventory = []
    if OLD.exists():
        with zipfile.ZipFile(OLD) as archive:
            for info in archive.infolist():
                old_inventory.append({'path': info.filename, 'bytes': info.file_size})
                if not info.filename.startswith('atmosphere/') and info.file_size < 1000000 and (not info.is_dir()):
                    write(WORK / 'previous_evidence' / Path(info.filename).name, archive.read(info))
    dump('previous_zip_inventory.json', old_inventory)
    identity = {'title_id': title, 'build_id': main_raw[64:96].hex().upper(), 'program_nca': program, 'source': {'path': str(GAME), 'bytes': GAME.stat().st_size, 'sha256': file_sha(GAME)}, 'donor': {'path': str(DONOR), 'sha256': file_sha(DONOR)}, 'previous_patch': {'path': str(OLD), 'sha256': file_sha(OLD) if OLD.exists() else None}, 'exefs': exefs, 'main_flat_sha256': sha(flat), 'nso_segment_hashes_checked': True, 'romfs_entries': len(files), 'selected_members': len(selected), 'runtime_tested': False}
    dump('source_identity.json', identity)
    print(json.dumps({'title_id': title, 'build_id': identity['build_id'], 'romfs_entries': len(files), 'selected_members': len(selected), 'selected_bytes': sum((row['bytes'] for row in selected)), 'cpk_archives': {name: len(value['entries']) for name, value in cpk_inventory.items()}}, ensure_ascii=False))
if __name__ == '__main__':
    main()
