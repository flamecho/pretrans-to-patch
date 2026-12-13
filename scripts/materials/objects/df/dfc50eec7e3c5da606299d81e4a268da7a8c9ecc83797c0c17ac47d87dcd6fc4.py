"""Read UnityFS tables and SerializedFile metadata through effective RomFS ranges.

Never decompress complete media streams. Only blocks intersecting requested
metadata/object headers are read. Source files remain read-only.
"""
import collections
import hashlib
import json
import struct
import sys
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from source_inventory import open_effective
from UnityPy.helpers.CompressionHelper import decompress_lz4, decompress_lzma
from UnityPy.streams import EndianBinaryReader
from UnityPy.files.SerializedFile import SerializedType, SerializedFileHeader, LocalSerializedObjectIdentifier, FileIdentifier
from UnityPy.files.ObjectReader import ObjectReader
from UnityPy.enums import ClassIDType

def decompress(data, size, flags):
    mode = flags & 63
    if mode == 0:
        out = data
    elif mode == 1:
        out = decompress_lzma(data)
    elif mode in (2, 3):
        out = decompress_lz4(data, size)
    else:
        raise ValueError(('compression', mode))
    assert len(out) == size
    return out

class Bundle:

    def __init__(self, effective, name, offset, size):
        self.e = effective
        self.offset = offset
        self.size = size
        self.name = name
        self.read_bytes = 0
        self.blocks_loaded = set()
        self.cache = collections.OrderedDict()
        head = self.read(0, min(512, size))
        r = EndianBinaryReader(head)
        self.signature = r.read_string_to_null()
        assert self.signature == 'UnityFS'
        self.version = r.read_u_int()
        self.player = r.read_string_to_null()
        self.engine = r.read_string_to_null()
        declared = r.read_long()
        assert declared == size
        csize = r.read_u_int()
        usize = r.read_u_int()
        self.flags = r.read_u_int()
        assert self.version >= 7
        r.align_stream(16)
        start = r.Position
        io = size - csize if self.flags & 128 else start
        info = decompress(self.read(io, csize), usize, self.flags)
        self.info_sha256 = hashlib.sha256(info).hexdigest()
        ir = EndianBinaryReader(info)
        ir.read_bytes(16)
        self.blocks = []
        n = ir.read_int()
        co = start + (0 if self.flags & 128 else csize)
        uo = 0
        if self.flags & 512:
            co = co + 15 & ~15
        for i in range(n):
            u = ir.read_u_int()
            c = ir.read_u_int()
            fl = ir.read_u_short()
            self.blocks.append((uo, u, co, c, fl))
            uo += u
            co += c
        n = ir.read_int()
        self.members = []
        for _ in range(n):
            o = ir.read_long()
            s = ir.read_long()
            fl = ir.read_u_int()
            p = ir.read_string_to_null()
            assert o + s <= uo
            self.members.append(dict(offset=o, size=s, flags=fl, path=p))
        assert ir.Position == len(info)

    def read(self, o, n):
        assert 0 <= o and o + n <= self.size, (self.name, o, n, self.size)
        b = self.e.read(self.offset + o, n)
        assert len(b) == n
        self.read_bytes += n
        return b

    def unpacked(self, o, n):
        pieces = []
        for i, (uo, u, co, c, fl) in enumerate(self.blocks):
            if uo >= o + n:
                break
            if uo + u <= o:
                continue
            if i in self.cache:
                b = self.cache[i]
            else:
                b = decompress(self.read(co, c), u, fl)
                self.cache[i] = b
                self.blocks_loaded.add(i)
                while len(self.cache) > 3:
                    self.cache.popitem(last=False)
            a = max(o, uo) - uo
            z = min(o + n, uo + u) - uo
            pieces.append(b[a:z])
        result = b''.join(pieces)
        assert len(result) == n, (self.name, o, n, len(result))
        return result

def parse_metadata(bundle, node):
    start = node['offset']
    length = node['size']
    first = bundle.unpacked(start, min(64, length))
    if len(first) < 48:
        return None
    ms, fs, v, off = struct.unpack_from('>4I', first)
    if v not in (21, 22, 23):
        return None
    if v >= 22:
        ms, fs, off = struct.unpack_from('>IQQ', first, 20)
    assert fs == length and 48 <= off <= min(length, 16 * 1024 * 1024), (v, ms, fs, off, length)
    meta = bundle.unpacked(start, off)
    r = EndianBinaryReader(meta)
    h = SerializedFileHeader(r)
    h.endian = '>' if r.read_boolean() else '<'
    h.reserved = r.read_bytes(3)
    if v >= 22:
        h.metadata_size = r.read_u_int()
        h.file_size = r.read_long()
        h.data_offset = r.read_long()
        r.read_long()
    r.endian = h.endian
    version = r.read_string_to_null()
    platform = r.read_int()
    tree = r.read_boolean()
    f = SimpleNamespace(header=h, _enable_type_tree=tree, big_id_enabled=0, types=[], version=None, target_platform=platform)
    count = r.read_int()
    assert 0 <= count < 10000
    f.types = [SerializedType(r, f, False) for _ in range(count)]
    count = r.read_int()
    assert 0 <= count < 1000000
    objs = [ObjectReader.from_reader(f, r) for _ in range(count)]
    n = r.read_int()
    scripts = [LocalSerializedObjectIdentifier(h, r) for _ in range(n)]
    n = r.read_int()
    externals = [FileIdentifier(h, r) for _ in range(n)]
    n = r.read_int()
    refs = [SerializedType(r, f, True) for _ in range(n)]
    user = r.read_string_to_null()
    assert r.Position <= off
    objects = []
    for o in objs:
        assert 0 <= o.byte_start and o.byte_start + o.byte_size <= length
        entry = dict(pid=o.path_id, class_id=o.class_id, type=o.type.name, bytes=o.byte_size, data_offset=o.byte_start, type_id=o.type_id, script_index=o.serialized_type.script_type_index, script_id=o.serialized_type.script_id.hex() if o.serialized_type.script_id else None)
        if o.type.name in ('MonoBehaviour', 'MonoScript', 'TextAsset', 'Font'):
            raw = bundle.unpacked(start + o.byte_start, min(o.byte_size, 4096))
            if o.type.name == 'MonoBehaviour':
                entry['header_hex'] = raw[:28].hex()
                if len(raw) >= 28:
                    entry['script_file_id'], entry['script_path_id'] = struct.unpack_from('<iq', raw, 16)
            for p in [28] if o.type.name == 'MonoBehaviour' else [0]:
                if len(raw) >= p + 4:
                    n = struct.unpack_from('<I', raw, p)[0]
                    if 0 <= n <= min(1000, len(raw) - p - 4):
                        try:
                            entry['name'] = raw[p + 4:p + 4 + n].decode('utf8')
                        except UnicodeDecodeError:
                            pass
            if o.type.name == 'MonoScript' and o.byte_size <= 4096:
                entry['raw_hex'] = raw.hex()
        objects.append(entry)
    return dict(path=node['path'], file_bytes=length, metadata_read_bytes=off, metadata_sha256=hashlib.sha256(meta).hexdigest(), version=version, platform=platform, type_tree=tree, format=v, types=[dict(class_id=t.class_id, name=ClassIDType(t.class_id).name, script_index=t.script_type_index, script_id=t.script_id.hex() if t.script_id else None) for t in f.types], objects=objects, externals=[e.path for e in externals], script_refs=[dict(file_index=s.local_serialized_file_index, pid=s.local_identifier_in_file) for s in scripts])

def main():
    OUT.mkdir(exist_ok=True)
    path = OUT / 'bundle_inventory.jsonl'
    prior = [json.loads(l) for l in path.read_text('utf8').splitlines()] if path.exists() else []
    done = {x['path'] for x in prior}
    records = list(prior)
    files = [x for x in json.loads((ROOT / 'effective_files.json').read_text('utf8')) if x[0].endswith('.bundle')]
    _, effective, *_ = open_effective()
    print('Effective reader ready;', len(files), 'bundle paths', flush=True)
    with path.open('a', encoding='utf8') as output:
        for index, (name, offset, size) in enumerate(files, 1):
            if name in done:
                continue
            try:
                b = Bundle(effective, name, offset, size)
                members = []
                serialized = []
                for node in b.members:
                    if node['flags'] & 4:
                        m = parse_metadata(b, node)
                        assert m is not None, (name, node)
                        serialized.append(m)
                    members.append(node)
                row = dict(path=name, bytes=size, format=b.signature, bundle_version=b.version, engine=b.engine, flags=b.flags, blocks=len(b.blocks), blocks_loaded=len(b.blocks_loaded), read_bytes=b.read_bytes, info_sha256=b.info_sha256, members=members, serialized=serialized, status='ok')
            except Exception as exc:
                row = dict(path=name, bytes=size, status='error', error=repr(exc))
            records.append(row)
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
            output.flush()
            if index % 20 == 0 or row['status'] != 'ok':
                print(index, '/', len(files), row['status'], name, 'bytes read', row.get('read_bytes'), flush=True)
    classes = collections.Counter()
    types = collections.Counter()
    mb = []
    all_external = set()
    for row in records:
        for s in row.get('serialized', []):
            classes.update((o['type'] for o in s['objects']))
            types.update((t['name'] for t in s['types']))
            all_external.update(s['externals'])
            mb.extend((dict(bundle=row['path'], member=s['path'], **o) for o in s['objects'] if o['type'] == 'MonoBehaviour'))
    report = dict(physical_bundles=len(files), scanned_bundles=len(records), successful=sum((r['status'] == 'ok' for r in records)), errors=[r for r in records if r['status'] != 'ok'], serialized_files=sum((len(r.get('serialized', [])) for r in records)), object_classes=dict(classes), type_table_classes=dict(types), mono_behaviours=mb, externals=sorted(all_external), total_bundle_bytes=sum((x[2] for x in files)), physical_range_bytes_read=sum((r.get('read_bytes', 0) for r in records)), claim='Serialized metadata and selected object headers only; media streams are not decoded or inspected.', runtime_tested=False)
    (OUT / 'metadata_coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('mono_behaviours', 'externals')}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
