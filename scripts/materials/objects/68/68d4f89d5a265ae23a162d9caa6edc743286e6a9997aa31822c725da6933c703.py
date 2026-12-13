"""Hoshioji XCI plus official BKTR update: validate CNMT and export text dependencies."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import contextlib
import hashlib
import json
import struct
from pathlib import Path
import bktr_romfs as B
from nsp_plainromfs import parse_romfs

class PlainSection:

    def __init__(self, nca, index):
        self.nca, self.index = (nca, index)

    def read(self, offset, size):
        return self.nca._ctr(self.nca.keys_by_sec[self.index], self.nca.sec_hi(self.index), self.nca.secs[self.index][0] + offset, size)

class Patch(B.Bktr):
    """Tables use normal CTR; subsection generations replace counter bytes 4:8."""

    @contextlib.contextmanager
    def plain_table(self):
        saved = self.reader
        self.reader = PlainSection(self.nca, self.idx)
        try:
            yield
        finally:
            self.reader = saved

    def _read_subs(self):
        with self.plain_table():
            super()._read_subs()
        if not self.subs or self.subs[0][0] != 0 or self.subs != sorted(set(self.subs)):
            raise ValueError('invalid BKTR subsections')

    def _read_relocs(self):
        with self.plain_table():
            super()._read_relocs()
        if not self.relocs or self.relocs[0][0] != 0 or any((e[2] not in (0, 1) for e in self.relocs)):
            raise ValueError('invalid BKTR relocations')

    def read_phys(self, offset, size):
        out = bytearray()
        while size:
            if offset >= self.rel['offset']:
                out.extend(PlainSection(self.nca, self.idx).read(offset, size))
                break
            current = max((i for i, s in enumerate(self.subs) if s[0] <= offset))
            end = self.subs[current + 1][0] if current + 1 < len(self.subs) else self.rel['offset']
            take = min(size, end - offset)
            if take <= 0:
                raise ValueError('invalid BKTR subsection interval')
            high = self.nca.sec_hi(self.idx)[:4] + self.subs[current][1].to_bytes(4, 'big')
            out.extend(self.nca._ctr(self.nca.keys_by_sec[self.idx], high, self.nca.secs[self.idx][0] + offset, take))
            offset += take
            size -= take
        return bytes(out)

class Romfs:

    def __init__(self, reader, levels, master_hash):
        self.reader, self.levels, self.master_hash = (reader, levels, master_hash)
        self.offset, self.size, self.shift = levels[-1]
        self.block_size = 1 << self.shift
        self.checked = set()
        self.hash_checked = set()

    def check_block(self, level, index):
        if (level, index) in self.hash_checked:
            return
        offset, size, shift = self.levels[level]
        block_size = 1 << shift
        if index * block_size >= size:
            raise ValueError('IVFC hash block outside level')
        block = self.reader(offset + index * block_size, min(block_size, size - index * block_size))
        digest = hashlib.sha256(block.ljust(block_size, b'\x00')).digest()
        if level:
            previous = self.levels[level - 1]
            self.check_block(level - 1, index * 32 // (1 << previous[2]))
            expected = self.reader(previous[0] + index * 32, 32)
        else:
            expected = self.master_hash[index * 32:(index + 1) * 32]
        if digest != expected:
            raise ValueError('IVFC hash mismatch at level %d block %d' % (level, index))
        self.hash_checked.add((level, index))

    def read(self, offset, size):
        if offset < 0 or size < 0 or offset + size > self.size:
            raise ValueError('RomFS read outside declared data level')
        for index in range(offset // self.block_size, (offset + size + self.block_size - 1) // self.block_size):
            if index in self.checked:
                continue
            self.check_block(len(self.levels) - 1, index)
            self.checked.add(index)
        data = self.reader(self.offset + offset, size)
        if len(data) != size:
            raise ValueError('short RomFS read')
        return data

def cnmt(path, offset, keys):
    n = B.Nca(str(path), keys, off=offset)
    found = []
    try:
        for i, (start, end) in enumerate(n.secs):
            if end <= start:
                continue
            for key in set(n.alt_keys + list(n.keys_by_sec.values())):
                raw = B.SecReader(n, i, key=key).read(0, end - start)
                pos = raw.find(b'PFS0')
                if pos < 0:
                    continue
                count, strsize = struct.unpack_from('<II', raw, pos + 4)
                names = raw[pos + 16 + count * 24:pos + 16 + count * 24 + strsize]
                data_start = pos + 16 + count * 24 + strsize
                for j in range(count):
                    off, size, name_off, _ = struct.unpack_from('<QQII', raw, pos + 16 + j * 24)
                    name = names[name_off:names.index(b'\x00', name_off)].decode('utf-8')
                    if not name.endswith('.cnmt'):
                        continue
                    blob = raw[data_start + off:data_start + off + size]
                    title, version, kind = struct.unpack_from('<QIB', blob)
                    ext_size, content_count = struct.unpack_from('<HH', blob, 14)
                    contents = []
                    for k in range(content_count):
                        rec = blob[32 + ext_size + k * 56:32 + ext_size + (k + 1) * 56]
                        if len(rec) != 56:
                            raise ValueError('truncated CNMT content record')
                        contents.append({'id': rec[32:48].hex(), 'bytes': int.from_bytes(rec[48:54], 'little'), 'kind': rec[54], 'sha256': rec[:32].hex()})
                    found.append({'title_id': title, 'version': version, 'kind': kind, 'related_id': struct.unpack_from('<Q', blob, 32)[0], 'contents': contents})
        if len(found) != 1:
            raise ValueError('expected one CNMT payload')
        return found[0]
    finally:
        n.f.close()

def check_program(nca, record):
    if nca.nca_size != record['bytes'] or nca.hdr[517] != 0:
        raise ValueError('CNMT program size or content type mismatch')
    nca.f.seek(nca.off)
    remaining = nca.nca_size
    digest = hashlib.sha256()
    while remaining:
        data = nca.f.read(min(8 << 20, remaining))
        if not data:
            raise ValueError('truncated Program NCA')
        digest.update(data)
        remaining -= len(data)
    return {'sha256': digest.hexdigest(), 'cnmt_sha256': record['sha256'], 'cnmt_match': digest.hexdigest() == record['sha256']}

def dependencies(xci, nsp, work, keyset):
    keys = B.load_keys(str(keyset))
    xentries = {name: (offset, size) for size, name, offset in B.xci_ncas(str(xci))}
    mentries = [(name, offset) for name, (offset, _) in xentries.items() if '.cnmt.' in name]
    if len(mentries) != 1:
        raise ValueError('expected one application CNMT in XCI')
    application = cnmt(xci, mentries[0][1], keys)
    if application['kind'] != 128 or application['title_id'] not in (72210357680152576, 72161704290615296):
        raise ValueError('XCI is not a supported Hoshioji application')
    base_record, = [r for r in application['contents'] if r['kind'] == 1]
    base_name = base_record['id'] + '.nca'
    base_offset, base_size = xentries[base_name]
    bn = B.Nca(str(xci), keys, off=base_offset, size=base_size)
    base_hash = check_program(bn, base_record)
    bi = next((i for i in range(4) if bn.fsh[i][3] == 3))
    base_section = B.pick_romfs_reader(bn, bi)
    blevels = [struct.unpack_from('<QQI', bn.fsh[bi], 24 + i * 24) for i in range(6)]
    base = Romfs(base_section.read, blevels, bn.fsh[bi][200:232])
    bfiles, _ = parse_romfs(base)
    view, files = (base, bfiles)
    patch_summary = None
    un = None
    try:
        if nsp is not None:
            pentries = B.pfs0_list(str(nsp))
            mentry, = [(name, offset, size) for name, offset, size in pentries if '.cnmt.' in name]
            update = cnmt(nsp, mentry[1], keys)
            if update['kind'] != 129 or update['related_id'] != application['title_id'] or update['title_id'] != application['related_id']:
                raise ValueError('update CNMT does not match base application')
            program, = [r for r in update['contents'] if r['kind'] == 1]
            entry, = [e for e in pentries if e[0] == program['id'] + '.nca']
            ticket, = [e for e in pentries if e[0].endswith('.tik')]
            with nsp.open('rb') as f:
                f.seek(ticket[1])
                ticket_data = f.read(ticket[2])
            tpath = work / 'update.tik'
            tpath.write_bytes(ticket_data)
            un = B.Nca(str(nsp), keys, str(tpath), off=entry[1], size=entry[2])
            if un.title_id != bn.title_id:
                raise ValueError('Program NCA application mismatch')
            update_hash = check_program(un, program)
            if not update_hash['cnmt_match']:
                raise ValueError('update Program NCA hash differs from CNMT')
            ui = next((i for i in range(4) if un.fsh[i][4] == 4))
            patch = Patch(un, ui, base_section)
            ulevels = [struct.unpack_from('<QQI', un.fsh[ui], 24 + i * 24) for i in range(6)]
            if patch.romfs != ulevels[-1][0]:
                raise ValueError('unexpected BKTR RomFS level')
            view = Romfs(patch.vread, ulevels, un.fsh[ui][200:232])
            files, _ = parse_romfs(view)
            patch_summary = {'title_id': f"{update['title_id']:016X}", 'version': update['version'], 'program_hash': update_hash, 'relocations': len(patch.relocs), 'subsections': len(patch.subs)}
        lookup = {name: (offset, size) for name, offset, size in bfiles}
        exported = []
        for name, offset, size in files:
            filename = Path(name).name
            if filename != 'boot.lua' and (not filename.startswith(('lua.', 'static~', 'script.', 'script~'))):
                continue
            relative = Path(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('unsafe RomFS member path')
            data = view.read(offset, size)
            old = base.read(*lookup[name]) if name in lookup else None
            dest = work / 'romfs' / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            if old is not None and old != data:
                dest = work / 'base_dependencies' / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(old)
            exported.append({'name': name, 'bytes': size, 'sha256': hashlib.sha256(data).hexdigest(), 'changed': old != data})
        manifest = {'application_id': f"{application['title_id']:016X}", 'base_version': application['version'], 'base_program_hash': base_hash, 'update': patch_summary, 'base_files': len(bfiles), 'effective_files': len(files), 'extensions': dict(collections.Counter((Path(name).suffix for name, _, _ in files))), 'added_files': sorted(set((n for n, _, _ in files)) - set(lookup)), 'removed_files': sorted(set(lookup) - set((n for n, _, _ in files))), 'dependencies': exported, 'base_verified_blocks': len(base.checked), 'effective_verified_blocks': len(view.checked), 'base_verified_hash_blocks': len(base.hash_checked), 'effective_verified_hash_blocks': len(view.hash_checked), 'dependency_block_hashes': 'PASS'}
        (work / 'romfs_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        return manifest
    finally:
        bn.f.close()
        if un is not None:
            un.f.close()
