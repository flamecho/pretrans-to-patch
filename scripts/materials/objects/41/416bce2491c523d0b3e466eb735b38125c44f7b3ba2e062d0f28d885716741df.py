"""Read-only sideA UI discovery; no source mutation or translated output."""
from pathlib import Path
import collections, hashlib, json, re, struct, sys
P = Path(__file__).resolve().parent
sys.path.insert(0, str(P.parent))
from source_inventory import ROOT
import UnityPy
DATA = ROOT / 'romfs_v101/Data'

def dump(name, value):
    (P / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def strings(raw):
    found = []
    for pos in range(28, len(raw) - 4, 4):
        count, = struct.unpack_from('<I', raw, pos)
        if not 0 < count <= min(20000, len(raw) - pos - 4):
            continue
        end = pos + 4 + count
        aligned = end + 3 & ~3
        if aligned > len(raw) or any(raw[end:aligned]):
            continue
        try:
            value = raw[pos + 4:end].decode('utf8')
        except UnicodeError:
            continue
        if all((c.isprintable() or c in '\n\r\t' for c in value)):
            found.append(dict(offset=pos, end=aligned, value=value))
    return found

class Reader:

    def __init__(self, raw):
        self.raw = raw
        self.pos = 0
        self.spans = []

    def u32(self):
        value, = struct.unpack_from('<I', self.raw, self.pos)
        self.pos += 4
        return value

    def text(self):
        start = self.pos
        n = self.u32()
        assert n <= len(self.raw) - self.pos
        end = self.pos + n
        value = self.raw[self.pos:end].decode('utf8')
        self.pos = end + 3 & ~3
        assert self.pos <= len(self.raw) and (not any(self.raw[end:self.pos]))
        self.spans.append(dict(offset=start, end=self.pos, value=value))
        return value

    def cells(self):
        n = self.u32()
        assert n < 1000
        return [self.text() for _ in range(n)]

def chapter(raw):
    r = Reader(raw)
    header = [r.u32() for _ in range(7)]
    name = r.text()
    chapter_name = r.text()
    n = r.u32()
    assert n < 10000
    refs = [dict(file_id=r.u32(), pid=r.u32() | r.u32() << 32) for _ in range(n)]
    n = r.u32()
    assert n < 100
    grids = []
    for _ in range(n):
        count = r.u32()
        assert count < 100000
        rows = []
        for _ in range(count):
            index = r.u32()
            cells = r.cells()
            empty = r.u32()
            comment = r.u32()
            rows.append(dict(index=index, cells=cells, empty=empty, comment=comment))
        gridname = r.text()
        kind = r.u32()
        text_length = r.u32()
        header_row = r.u32()
        actual = sum((len(s.encode('utf-16-le')) // 2 for row in rows for s in row['cells']))
        grids.append(dict(name=gridname, kind=kind, text_length=text_length, actual_utf16_length=actual, header_row=header_row, rows=rows))
    assert len(raw) - r.pos == 0, (r.pos, len(raw))
    return dict(name=name, chapter_name=chapter_name, header=header, refs=refs, grids=grids, end=r.pos, length=len(raw), tail_bytes=0)

def metadata():
    raw = (DATA / 'Managed/Metadata/global-metadata.dat').read_bytes()
    magic, version = struct.unpack_from('<II', raw)
    assert magic == 4205910959
    first_offset, first_bytes = struct.unpack_from('<II', raw, 8)
    assert first_offset % 4 == 0 and 128 <= first_offset < 2000
    header = struct.unpack_from(f'<{first_offset // 4}I', raw)
    sections = []
    for i in range(2, len(header) - 1, 2):
        off, n = header[i:i + 2]
        assert off <= len(raw) and n <= len(raw) - off, (i, off, n, len(raw))
        sections.append(dict(index=(i - 2) // 2, offset=off, bytes=n))
    assert version == 31, ('reassess metadata schema', version)
    literal_section, data_section, names_section = sections[:3]
    assert literal_section['bytes'] % 8 == 0
    literals = []
    for i in range(literal_section['bytes'] // 8):
        length, start = struct.unpack_from('<II', raw, literal_section['offset'] + i * 8)
        assert start + length <= data_section['bytes']
        value = raw[data_section['offset'] + start:data_section['offset'] + start + length].decode('utf8')
        literals.append(dict(id=i, source=value))
    names = raw[names_section['offset']:names_section['offset'] + names_section['bytes']]

    def name(index):
        assert 0 <= index < len(names)
        return names[index:names.index(0, index)].decode('utf8')
    types_section = sections[19]
    methods_section = sections[5]
    fields_section = sections[11]
    assert types_section['bytes'] % 88 == 0 and methods_section['bytes'] % 36 == 0
    assert fields_section['bytes'] % 12 == 0
    methods = []
    for i in range(methods_section['bytes'] // 36):
        values = struct.unpack_from('<7I4H', raw, methods_section['offset'] + i * 36)
        methods.append(dict(id=i, name=name(values[0]), declaring_type=values[1], return_type=values[2], return_parameter_token=values[3], parameter_start=values[4], token=values[6], flags=values[7], slot=values[9], parameter_count=values[10]))
    fields = []
    for i in range(fields_section['bytes'] // 12):
        ni, ti, token = struct.unpack_from('<3I', raw, fields_section['offset'] + 12 * i)
        fields.append(dict(id=i, name=name(ni), type_index=ti, token=token))
    types = []
    for i in range(types_section['bytes'] // 88):
        values = struct.unpack_from('<16I8H2I', raw, types_section['offset'] + 88 * i)
        typ = dict(id=i, name=name(values[0]), namespace=name(values[1]), field_start=values[8], method_start=values[9], method_count=values[16], field_count=values[18])
        assert typ['method_start'] == 4294967295 or typ['method_start'] + typ['method_count'] <= len(methods), typ
        assert typ['field_start'] == 4294967295 or typ['field_start'] + typ['field_count'] <= len(fields), typ
        typ['fields'] = fields[typ['field_start']:typ['field_start'] + typ['field_count']]
        types.append(typ)
    for row in methods:
        assert row['declaring_type'] < len(types)
        row['type'] = types[row['declaring_type']]['name']
    dump('metadata_layout.json', dict(magic=hex(magic), version=version, header_bytes=first_offset, file_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), sections=sections, literal_count=len(literals), type_count=len(types), method_count=len(methods), field_count=len(fields), schema='metadata31 paired sections; literal8B/method36B/type88B/field12B; all names and ranges validated'))
    dump('metadata_literals.json', literals)
    dump('metadata_types.json', types)
    dump('metadata_methods.json', methods)
    return dict(version=version, literals=len(literals), types=len(types), methods=len(methods))

def main():
    P.mkdir(exist_ok=True)
    files = []
    objects = []
    components = []
    textassets = []
    text_widgets = []
    settings = []
    for path in sorted(DATA.iterdir()):
        if not (path.name in ('globalgamemanagers', 'level0', 'level1') or path.suffix == '.assets'):
            continue
        env = UnityPy.load(str(path))
        asset_file = next(iter(env.files.values()))
        counts = collections.Counter((o.type.name for o in env.objects))
        files.append(dict(file=path.name, unity_version=asset_file.unity_version, objects=sum(counts.values()), types=dict(counts)))
        for obj in env.objects:
            base = dict(file=path.name, pid=obj.path_id, type=obj.type.name, bytes=obj.byte_size)
            objects.append(base)
            if obj.type.name == 'TextAsset':
                tree = obj.read_typetree()
                textassets.append(dict(**base, name=tree['m_Name'], text=tree['m_Script']))
            if obj.type.name != 'MonoBehaviour':
                continue
            head = obj.parse_monobehaviour_head()
            if not head.m_Script:
                continue
            script = head.m_Script.deref_parse_as_object()
            go = head.m_GameObject.deref_parse_as_object().m_Name if head.m_GameObject else ''
            cl = script.m_ClassName
            raw = obj.get_raw_data()
            item = dict(**base, cls=cl, namespace=script.m_Namespace, object=go, strings=[] if cl == 'AdvImportBook' else strings(raw))
            components.append(item)
            if cl == 'AdvChapterData':
                data = chapter(raw)
                data.update(file=path.name, pid=obj.path_id)
                dump('chapter_parsed.json', data)
                (P / 'AdvChapterData.raw').write_bytes(raw)
                settings.append(dict(file=path.name, pid=obj.path_id, grids=[dict(name=Path(g['name']).name, rows=len(g['rows']), header=g['rows'][g['header_row']]['cells'], text_length=g['text_length'], utf16_matches=g['text_length'] == g['actual_utf16_length']) for g in data['grids']]))
            if cl in ('TextMeshProUGUI', 'TextMeshPro', 'Text'):
                text_widgets.append(item)
    dump('serialized_files.json', files)
    dump('object_inventory.json', objects)
    dump('loaded_component_inventory.json', components)
    dump('textassets.json', textassets)
    dump('text_widgets.json', text_widgets)
    dump('settings_inventory.json', settings)
    meta = metadata()
    report = dict(stage='readonly_preview_inventory', runtime_tested=False, source_modified=False, serialized_files=files, component_count=len(components), component_classes=dict(collections.Counter((o['cls'] for o in components))), textassets=[dict(file=o['file'], pid=o['pid'], name=o['name'], characters=len(o['text'])) for o in textassets], settings=settings, metadata=meta)
    dump('initial_report.json', report)
    print(json.dumps(dict(files=len(files), components=len(components), classes=len(report['component_classes']), textassets=report['textassets'], settings=settings, metadata=meta), ensure_ascii=False))
if __name__ == '__main__':
    main()
