"""Read this project's effective Switch RomFS directly from the supplied NSPs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import sys
WORK = Path(__file__).resolve().parent
SKILL = Path.home() / _ptp_config.value('input_e71fb5ab88')
sys.path[:0] = [str(WORK / 'deps'), str(SKILL / 'assets/extraction-history/scripts'), str(SKILL / 'scripts/extraction')]
from Crypto.Cipher import AES
import _lib
import bktr_romfs as switch
import lz4.block
_lib.__path__.append(str(SKILL / 'scripts/extraction/_lib'))
from _lib.hoshioji_romfs import PlainSection, Romfs, check_program, cnmt
from _lib.stc_romfs import Compressed, CompressedPatch
from pfs0 import entries as pfs_entries

class Program(switch.Nca):

    def _titlekey(self, ticket):
        if ticket is None or ticket[672:688] != self.rights:
            raise ValueError('missing or mismatched ticket')
        generation = max(self.crypt_type, self.crypto_type2)
        return AES.new(bytes.fromhex(self.keys[f'titlekek_{generation - 1:02x}']), AES.MODE_ECB).decrypt(ticket[384:400])

class DramaCompression(Compressed):

    def block(self, i):
        virtual, physical, flags, stored = self.entries[i]
        if flags != 4099:
            return super().block(i)
        if i not in self.cache:
            end = self.offsets[i + 1] if i + 1 < len(self.offsets) else self.size
            data = lz4.block.decompress(self.physical.read(physical, stored), uncompressed_size=end - virtual)
            if len(data) != end - virtual:
                raise ValueError('decompressed drama block has the wrong length')
            if len(self.cache) >= 512:
                self.cache.clear()
            self.cache[i] = data
        return self.cache[i]

def open_package(path, keys, hash_program=False):
    entries = {item['name']: item for item in pfs_entries(path)}
    meta, = [item for item in entries.values() if item['name'].endswith('.cnmt.nca')]
    content = cnmt(path, meta['offset'], keys)
    record, = [item for item in content['contents'] if item['kind'] == 1]
    program = entries[record['id'] + '.nca']
    ticket_entry, = [item for item in entries.values() if item['name'].endswith('.tik')]
    with path.open('rb') as source:
        source.seek(ticket_entry['offset'])
        ticket = source.read(ticket_entry['bytes'])
    nca = Program(str(path), keys, ticket, off=program['offset'], size=program['bytes'])
    expected_title = content['related_id'] if content['kind'] == 129 else content['title_id']
    if nca.nca_size != program['bytes'] or nca.nca_size != record['bytes'] or nca.hdr[517] != 0 or (nca.title_id != expected_title):
        raise ValueError('program NCA does not match CNMT')
    content.update(file=path.name, bytes=path.stat().st_size, program=program['name'], program_sha256=record['sha256'])
    if hash_program:
        content['program_hash'] = check_program(nca, record)
    return (nca, content)

def fs_index(nca):
    return next((i for i, fs in enumerate(nca.fsh) if fs[8:12] == b'IVFC'))

def mount(nca, index, section):
    fs = nca.fsh[index]
    expected = nca.hdr[640 + index * 32:672 + index * 32]
    if hashlib.sha256(fs).digest() != expected:
        raise ValueError('filesystem header digest mismatch')
    count = struct.unpack_from('<I', fs, 20)[0]
    if not 2 <= count <= 7:
        raise ValueError(f'invalid IVFC level count {count}')
    levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(count - 1)]
    physical = Romfs(section, levels, fs[200:232])
    virtual = DramaCompression(physical, fs) if any(fs[376:392]) else physical
    return (physical, virtual, levels)

def romfs_index(view):
    header = struct.unpack('<10Q', view.read(0, 80))
    size, dh_off, dh_size, dm_off, dm_size, fh_off, fh_size, fm_off, fm_size, data_off = header
    if size != 80 or not size <= data_off <= dh_off or (not dh_off + dh_size <= dm_off <= dm_off + dm_size <= fh_off) or (not fh_off + fh_size <= fm_off <= fm_off + fm_size <= view.size):
        raise ValueError(f'invalid RomFS table extents {header!r}')
    end = 4294967295
    dirs = view.read(dm_off, dm_size)
    files = view.read(fm_off, fm_size)
    records = {}
    seen_dirs = set()
    seen_files = set()

    def entry(table, seen, pos, fmt):
        values = struct.unpack_from(fmt, table, pos)
        name_at = pos + struct.calcsize(fmt)
        name_end = name_at + values[-1]
        if pos in seen or name_end > len(table) or pos % 4:
            raise ValueError('invalid or duplicate RomFS metadata entry')
        seen.add(pos)
        name = table[name_at:name_end].decode('utf-8')
        if '/' in name or '\\' in name or name in ('.', '..'):
            raise ValueError(f'unsafe RomFS name {name!r}')
        return (values, name)

    def walk(pos, parent, prefix):
        while pos != end:
            (up, sibling, child, file_id, _, _), name = entry(dirs, seen_dirs, pos, '<6I')
            if pos and (up != parent or not name):
                raise ValueError('invalid RomFS directory parent')
            folder = prefix + name + '/' if name else prefix
            while file_id != end:
                (up, following, rel, length, _, _), leaf = entry(files, seen_files, file_id, '<IIQQII')
                if up != pos or rel + data_off + length > dh_off or (not leaf) or (folder + leaf in records):
                    raise ValueError('invalid RomFS file range or path')
                records[folder + leaf] = (data_off + rel, length)
                file_id = following
            if child != end:
                walk(child, pos, folder)
            pos = sibling
    walk(0, None, '')
    for table, seen, head in ((dirs, seen_dirs, 24), (files, seen_files, 32)):
        off = 0
        for pos in sorted(seen):
            if pos != off:
                raise ValueError('unreferenced RomFS table entry')
            n, = struct.unpack_from('<I', table, pos + head - 4)
            off = pos + head + n + 3 & ~3
        if off != len(table):
            raise ValueError('unconsumed RomFS table bytes')
    return records

def views(source, keyset, hash_program=False):
    keys = switch.load_keys(str(keyset))
    paths = sorted(source.glob('*.nsp'))
    packages = {name: open_package(next((p for p in paths if f'[{tid}]' in p.name.upper())), keys, hash_program) for name, tid in {'base': '01007FF023A0E000', 'update': '01007FF023A0E800', 'drama': '01001060277F2000'}.items()}
    base, base_meta = packages['base']
    update, update_meta = packages['update']
    if not (base_meta['kind'] == 128 and update_meta['kind'] == 129 and (update_meta['version'] == 65536) and (update_meta['related_id'] == base_meta['title_id']) and (base_meta['related_id'] == update_meta['title_id'])):
        raise ValueError('base and update are not the requested pair')
    base_index = fs_index(base)
    base_section = PlainSection(base, base_index)
    mounted = {}
    for name, (program, meta) in packages.items():
        i = fs_index(program)
        crypt = program.fsh[i][4]
        if name == 'update' and crypt == 4:
            patch = CompressedPatch(program, i, base_section)
            meta.update(relocations=len(patch.relocs), subsections=len(patch.subs))
            reader = patch.vread
        elif crypt == 3:
            reader = PlainSection(program, i).read
        else:
            raise ValueError(f'unhandled {name} RomFS encryption type {crypt}')
        physical, view, levels = mount(program, i, reader)
        files = romfs_index(view)
        meta.update(romfs_files=len(files), ivfc_levels=levels, ivfc_root=program.fsh[i][200:232].hex(), compression=getattr(view, 'stats', None), section_type=crypt)
        mounted[name] = (program, physical, view, files, meta)
    return mounted

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('keyset', type=Path)
    parser.add_argument('--hash-program', action='store_true')
    parser.add_argument('--dump', action='append', default=[], metavar='GROUP:PATH_GLOB')
    parser.add_argument('--exefs', action='append', default=[], choices=['update', 'drama'])
    args = parser.parse_args()
    result = views(args.source, args.keyset, args.hash_program)
    for group in args.exefs:
        program = result[group][0]
        i = next((i for i, fs in enumerate(program.fsh) if fs[2:5] == b'\x01\x02\x03'))
        fs = program.fsh[i]
        offset, size = struct.unpack_from('<QQ', fs, 64)
        raw = PlainSection(program, i).read(offset, size)
        magic, count, names_size, pad = struct.unpack_from('<4sIII', raw)
        if magic != b'PFS0' or pad:
            raise ValueError('ExeFS PFS0 header mismatch')
        names = raw[16 + count * 24:16 + count * 24 + names_size]
        data_start = 16 + count * 24 + names_size
        for j in range(count):
            start, n, name_at, pad = struct.unpack_from('<QQII', raw, 16 + j * 24)
            name = names[name_at:names.index(b'\x00', name_at)].decode('ascii')
            if name == 'main':
                nso = raw[data_start + start:data_start + start + n]
                if pad or len(nso) != n or (not nso.startswith(b'NSO0')):
                    raise ValueError('ExeFS main entry mismatch')
                (WORK / f'{group}.nso').write_bytes(nso)
    dumped = {name: {} for name in result}
    for query in args.dump:
        group, pattern = query.split(':', 1)
        _, _, view, files, _ = result[group]
        names = [n for n in files if PurePosixPath(n).match(pattern)]
        if not names:
            raise ValueError(f'no files for {query!r}')
        for name in names:
            offset, size = files[name]
            raw = view.read(offset, size)
            path = WORK / group / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            dumped[group][name] = {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': size}
    summary = {}
    for group, (program, physical, _, files, meta) in result.items():
        meta.update(verified_data_blocks=len(physical.checked), verified_hash_blocks=len(physical.hash_checked), exported=dumped[group])
        summary[group] = {**meta, 'files': files}
        print(group, 'files', len(files), 'compression', meta['compression'], 'extensions', Counter((PurePosixPath(name).suffix for name in files)).most_common(16))
        for name, (_, size) in list(files.items())[:30]:
            print(f'{size:12} {name}')
        program.f.close()
    (WORK / 'switch_inventory.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    main()
