raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import bisect, collections, hashlib, json, struct
import lz4.block
import bktr_romfs as B
from _lib.hoshioji_romfs import cnmt, check_program, Romfs, PlainSection, Patch
from nsp_plainromfs import parse_romfs

class Compressed:

    def __init__(self, physical, fs):
        self.physical = physical
        self.table_offset, table_size = struct.unpack_from('<QQ', fs, 376)
        if self.table_offset + table_size != physical.size:
            raise ValueError('Compression table does not end at physical data limit')
        raw = physical.read(self.table_offset, table_size)
        _, buckets, self.size = struct.unpack_from('<IIQ', raw)
        self.entries = []
        for b in range(buckets):
            offset = 16384 * (b + 1)
            _, count, end = struct.unpack_from('<IIQ', raw, offset)
            if not 0 < count <= 682:
                raise ValueError('Invalid compression bucket count')
            for k in range(count):
                self.entries.append(struct.unpack_from('<QQII', raw, offset + 16 + k * 24))
        self.offsets = [entry[0] for entry in self.entries]
        if not self.offsets or self.offsets[0] != 0 or self.offsets != sorted(set(self.offsets)):
            raise ValueError('Invalid compressed virtual offsets')
        self.cache = {}
        self.stats = {'buckets': buckets, 'entries': len(self.entries), 'virtual_bytes': self.size, 'types': dict(collections.Counter((e[2] for e in self.entries)))}

    def block(self, i):
        if i in self.cache:
            return self.cache[i]
        v, p, kind, stored = self.entries[i]
        end = self.offsets[i + 1] if i + 1 < len(self.offsets) else self.size
        length = end - v
        if kind == 0:
            data = self.physical.read(p, length)
        elif kind == 3:
            data = lz4.block.decompress(self.physical.read(p, stored), uncompressed_size=length)
        else:
            raise ValueError('Unknown compression type ' + str(kind))
        if len(data) != length:
            raise ValueError('Decompressed block length mismatch')
        if len(self.cache) >= 512:
            self.cache.clear()
        self.cache[i] = data
        return data

    def read(self, offset, size):
        if offset < 0 or size < 0 or offset + size > self.size:
            raise ValueError('Virtual RomFS range invalid')
        result = bytearray()
        while size:
            i = bisect.bisect_right(self.offsets, offset) - 1
            data = self.block(i)
            start = offset - self.offsets[i]
            take = min(size, len(data) - start)
            if take <= 0:
                raise ValueError('Compression read did not advance')
            result.extend(data[start:start + take])
            offset += take
            size -= take
        return bytes(result)

class CompressedPatch(Patch):

    def __init__(self, nca, index, base):
        self.nca, self.idx, self.base = (nca, index, base)
        fs = nca.fsh[index]
        self.levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
        self.rel = self._hdr(256, fs)
        self.sub = self._hdr(288, fs)
        self.subs = [(0, 0)]
        self.relocs = []
        self.reader = B.SecReader(nca, index, self.subs)
        self._read_subs()
        self._read_relocs()
        self.romfs = self.levels[-1][0]

def open_program(source, work, keys, group):
    entries = B.pfs0_list(str(source))
    meta, = [e for e in entries if '.cnmt.' in e[0]]
    content = cnmt(source, meta[1], keys)
    program, = [r for r in content['contents'] if r['kind'] == 1]
    entry, = [e for e in entries if e[0] == program['id'] + '.nca']
    tik, = [e for e in entries if e[0].endswith('.tik')]
    with source.open('rb') as f:
        f.seek(tik[1])
        ticket = f.read(tik[2])
    ticket_path = work / (group + '.tik')
    ticket_path.write_bytes(ticket)
    nca = B.Nca(str(source), keys, str(ticket_path), off=entry[1], size=entry[2])
    content['program_hash'] = check_program(nca, program)
    return (nca, content)

def unpack(base_path, update_path, work, keyset):
    from _lib.ukkari import Catalog
    work.mkdir(parents=True, exist_ok=True)
    keys = B.load_keys(str(keyset))
    base, base_content = open_program(base_path, work, keys, 'base')
    update, update_content = open_program(update_path, work, keys, 'update')
    if base_content['title_id'] != 72279421021978624 or base_content['kind'] != 128 or update_content['kind'] != 129 or (update_content['related_id'] != base_content['title_id']) or (update_content['title_id'] != base_content['related_id']) or (update_content['version'] != 131072):
        raise ValueError('Source application/update mismatch')
    bi = next((i for i in range(4) if base.fsh[i][3] == 3))
    ui = next((i for i in range(4) if update.fsh[i][3] == 3))
    base_section = PlainSection(base, bi)
    base_levels = [struct.unpack_from('<QQI', base.fsh[bi], 24 + i * 24) for i in range(6)]
    bphysical = Romfs(base_section.read, base_levels, base.fsh[bi][200:232])
    bvirtual = Compressed(bphysical, base.fsh[bi])
    bfiles, _ = parse_romfs(bvirtual)
    print('base', len(bfiles), bvirtual.stats, flush=True)
    patch = CompressedPatch(update, ui, base_section)
    ulevels = [struct.unpack_from('<QQI', update.fsh[ui], 24 + i * 24) for i in range(6)]
    uphysical = Romfs(patch.vread, ulevels, update.fsh[ui][200:232])
    virtual = Compressed(uphysical, update.fsh[ui])
    files, _ = parse_romfs(virtual)
    print('update', len(files), virtual.stats, flush=True)
    lookup = {name: (offset, size) for name, offset, size in files}
    exported = {}
    root = work / 'romfs'

    def export(name):
        if name in exported:
            return
        offset, size = lookup[name]
        dest = root / name
        if dest.is_absolute() and (not dest.resolve().is_relative_to(root.resolve())):
            raise ValueError('Unsafe member path')
        dest.parent.mkdir(parents=True, exist_ok=True)
        raw = virtual.read(offset, size)
        dest.write_bytes(raw)
        exported[name] = {'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest()}
    export('Data/StreamingAssets/aa/catalog.json')
    catalog = Catalog(root)
    paths = {p for p in catalog.ids if p.endswith('.nani') or (p.endswith('.asset') and ('/Static/' in p or 'TextPrintersConfiguration' in p or 'CustomVariablesConfiguration' in p))}
    print('catalog scripts', sum((p.endswith('.nani') for p in paths)), 'tables', sorted((p for p in paths if p.endswith('.asset'))), flush=True)
    for bundle in catalog.bundles(paths):
        export('Data/StreamingAssets/aa/Switch/' + bundle)
    for name in lookup:
        leaf = Path(name).name
        if leaf in ('global-metadata.dat', 'globalgamemanagers', 'globalgamemanagers.assets', 'resources.assets') or (leaf.startswith('sharedassets') and leaf.endswith('.assets')):
            export(name)
    index = next((i for i in range(4) if update.fsh[i][2] == 1 and update.fsh[i][3] == 2))
    section = PlainSection(update, index)
    offset, size = struct.unpack_from('<QQ', update.fsh[index], 64)
    raw = section.read(offset, size)
    if raw[:4] != b'PFS0':
        raise ValueError('ExeFS magic mismatch')
    count, strsize = struct.unpack_from('<II', raw, 4)
    names = raw[16 + count * 24:16 + count * 24 + strsize]
    data = 16 + count * 24 + strsize
    for k in range(count):
        off, length, noff, _ = struct.unpack_from('<QQII', raw, 16 + k * 24)
        name = names[noff:names.index(b'\x00', noff)].decode('utf-8')
        if name == 'main':
            (work / 'main').write_bytes(raw[data + off:data + off + length])
    manifest = {'base': base_content, 'update': update_content, 'base_files': len(bfiles), 'effective_files': len(files), 'base_compression': bvirtual.stats, 'update_compression': virtual.stats, 'relocations': len(patch.relocs), 'subsections': len(patch.subs), 'exported': exported, 'base_verified_data_blocks': len(bphysical.checked), 'update_verified_data_blocks': len(uphysical.checked), 'base_verified_hash_blocks': len(bphysical.hash_checked), 'update_verified_hash_blocks': len(uphysical.hash_checked)}
    (work / 'source_summary.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'files.json').write_text(json.dumps(files, ensure_ascii=False) + '\n', encoding='utf-8')
    print('exported', len(exported), 'files', sum((x['bytes'] for x in exported.values())), 'bytes', flush=True)
    base.f.close()
    update.f.close()
    return root
