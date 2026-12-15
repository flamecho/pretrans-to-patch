"""SideA v1.0.1 visible UI writes, reversible spans, saved-output readback."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_dd3699d310 as _ptp_config
from pathlib import Path
import collections, hashlib, json, re, sqlite3, struct, sys, unicodedata, zipfile
OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(OUT), str(OUT.parent)]
from source_inventory import ROOT
from initial_inventory import Reader, chapter
from ui_zh import SYSTEM, EXAMPLE, ADVERROR, ERROR, AUTO_SAVE, caution
from names_zh import NAMES, DEFAULT_NAME, DEFAULT_FAMILY
DATA = ROOT / 'romfs_v101/Data'
DB = Path(_ptp_config.value('input_cfca313aae'))
MAPS = json.loads((OUT / 'reviewed_ui_maps.json').read_text('utf8'))
STATIC = MAPS['STATIC']
STATIC.update(_ptp_config.value('text_mapping_6adb2012c0'))
SOUND = MAPS['SOUND']
MISSING_RUNTIME = _ptp_config.value('missing_runtime_b49677a306')
NATIVE = {8860: '文字显示速度确认示例。\n文字显示速度确认示例。', 8875: DEFAULT_FAMILY, 8901: DEFAULT_NAME}
NATIVE_EXTRA = OUT / 'native_display_translations.json'
if NATIVE_EXTRA.exists():
    NATIVE.update({int(k): v for k, v in json.loads(NATIVE_EXTRA.read_text('utf8')).items()})
TABLES = {182: ADVERROR, 183: SYSTEM, 184: ERROR, 185: EXAMPLE}
STYLE = re.compile('</?(?:cspace|scale|size|align|b|i|color|ruby|space)(?:=[^<>]+)?>')
SPACE = re.compile('(?:\\\\r\\\\n|\\\\n|\\r\\n|\\n|[\\u3000\\t ])+')

def sha(b):
    return hashlib.sha256(b).hexdigest()

def encode(s):
    b = s.encode('utf8')
    return struct.pack('<I', len(b)) + b + bytes(-len(b) % 4)

def norm(s):
    return SPACE.sub('', s)

def styles(s):
    return STYLE.findall(s)

def formats(s):
    return collections.Counter(re.findall('\\{[^{}]+\\}', s))

def current_raw(obj):
    return bytes(obj.data) if getattr(obj, 'data', None) is not None else obj.get_raw_data()

def apply(raw, edits):
    out = []
    inverse = []
    end = 0
    position = 0
    for start, stop, old, new in sorted(edits):
        assert end <= start and raw[start:stop] == old, (start, stop)
        gap = raw[end:start]
        out.extend((gap, new))
        position += len(gap)
        inverse.append((position, position + len(new), new, old))
        position += len(new)
        end = stop
    out.append(raw[end:])
    target = b''.join(out)
    restored = []
    end = 0
    for start, stop, new, old in inverse:
        assert target[start:stop] == new
        restored.extend((target[end:start], old))
        end = stop
    restored.append(target[end:])
    assert b''.join(restored) == raw
    return target

def lookup_db():
    with zipfile.ZipFile(DB) as z:
        member, = [p for p in z.namelist() if p.endswith('.sqlite')]
        try:
            raw = z.read(member)
        except RuntimeError:
            raw = z.read(member, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
    conn = sqlite3.connect(':memory:')
    conn.deserialize(raw)
    out = collections.defaultdict(list)
    for row in conn.execute("select id,source,json_extract(machineTrans,'$.rengong') from artificialtrans order by id"):
        if row[2]:
            out[norm(row[1])].append(row)
    return out

def prefer(source, manual, lookup, preserve_style=True):
    options = lookup.get(norm(source), [])
    targets = {r[2] for r in options}
    if len(targets) == 1:
        target = next(iter(targets))
        if formats(target) == formats(source) and (not preserve_style or styles(target) == styles(source)):
            return (target, dict(provenance='sqlite_rengong', db_ids=[r[0] for r in options]))
    return (manual, dict(provenance='direct_context_translation', db_ids=[]))

def table(pid, source, lookup, ledger):
    endings = re.findall('\\r\\n|\\r|\\n', source)
    lines = re.split('\\r\\n|\\r|\\n', source)
    assert len(lines) == len(endings) + 1
    if pid == 183:
        assert source.endswith('\r\n')
        for key, target in MISSING_RUNTIME.items():
            assert all((not l.startswith(key + '\t') for l in lines))
            lines.insert(-1, key + '\t' + target + '\t' + target)
            endings.append('\r\n')
    output = [lines[0]]
    for ri, line in enumerate(lines[1:], 1):
        if not line:
            output.append(line)
            continue
        cells = line.split('\t')
        if len(cells) < 2:
            output.append(line)
            continue
        key, src = cells[:2]
        if pid == 186:
            manual = re.sub('^scene\\s*', '场景 ', src, flags=re.I)
            manual = re.sub('^Ending\\s*', '结局 ', manual, flags=re.I)
            assert manual != src, (key, src)
        elif pid == 183 and key == 'CautionText':
            manual = caution(src)
        elif pid == 183 and key == 'AutoSaveText':
            manual = AUTO_SAVE
        elif pid == 183 and (key in ('LockContentsTitle', 'DownloadCount') or key in MISSING_RUNTIME):
            manual = src
        elif key in TABLES[pid]:
            manual = TABLES[pid][key]
        else:
            assert pid == 185 and re.fullmatch('(Switch|XBox|Key_).*', key), (pid, key, src)
            manual = src
        target, origin = prefer(src, manual, lookup)
        assert formats(target) == formats(src) and styles(target) == styles(src), (key, src, target)
        cells[1] = target
        output.append('\t'.join(cells))
        ledger.append(dict(surface='localization', file='sharedassets1.assets', pid=pid, row=ri, key=key, source=src, target=target, **origin))
        if key in MISSING_RUNTIME and pid == 183:
            ledger[-1].update(source='', added=True, provenance='missing_runtime_key_added')
    target = ''.join((v + (endings[i] if i < len(endings) else '') for i, v in enumerate(output)))
    assert target.startswith('\ufeff') == source.startswith('\ufeff')
    assert target.count('\n') == source.count('\n') + (len(MISSING_RUNTIME) if pid == 183 else 0)
    return target

def chapter_spans(raw):
    r = Reader(raw)
    r.pos = 28
    r.text()
    r.text()
    n = r.u32()
    r.pos += n * 12
    count = r.u32()
    grids = []
    mapping = {}
    for gi in range(count):
        n = r.u32()
        rows = []
        for ri in range(n):
            index = r.u32()
            nc = r.u32()
            cells = []
            for ci in range(nc):
                start = r.pos
                src = r.text()
                mapping[gi, ri, ci] = (start, r.pos, src)
                cells.append(src)
            r.u32()
            r.u32()
            rows.append(cells)
        name = r.text()
        kind = r.u32()
        length_offset = r.pos
        length = r.u32()
        header = r.u32()
        grids.append(dict(name=Path(name).name, rows=rows, header=header, length_offset=length_offset, text_length=length))
    assert r.pos == len(raw)
    return (mapping, grids)

def chapter_changes(raw, lookup, ledger):
    mapping, grids = chapter_spans(raw)
    edits = []
    selected = {}
    style_audit = []
    gallery = (OUT / 'gallery_zh.txt').read_text('utf8').splitlines()
    assert len(gallery) == 172
    gallery_index = 0
    for gi, g in enumerate(grids):
        headers = g['rows'][g['header']]
        for ri, row in enumerate(g['rows']):
            if ri == g['header']:
                continue
            values = dict(zip(headers, row))
            targets = {}
            if g['name'] == 'Character.csv' and values.get('NameText'):
                src = values['NameText']
                assert src in NAMES, src
                targets['NameText'] = NAMES[src]
            elif g['name'] == 'SceneGallery.csv' and values.get('Title'):
                targets['Title'] = gallery[gallery_index]
                gallery_index += 1
                assert values.get('Japanese') == values['Title']
                targets['Japanese'] = targets['Title']
            elif g['name'] == 'Sound.csv' and values.get('Title'):
                assert values['Title'] in SOUND
                targets['Title'] = SOUND[values['Title']]
                assert values.get('Japanese') == values['Title']
                targets['Japanese'] = targets['Title']
            elif g['name'] == 'Param.csv':
                if values.get('Label') == 'defaultName_Japanese':
                    targets['Value'] = DEFAULT_NAME
                if values.get('Label') == 'defaultFamilyName_Japanese':
                    targets['Value'] = DEFAULT_FAMILY
            for field, manual in targets.items():
                ci = headers.index(field)
                start, stop, src = mapping[gi, ri, ci]
                target, origin = prefer(src, manual, lookup)
                if g['name'] == 'Param.csv':
                    target = manual
                    origin = dict(provenance='default_initializer', db_ids=[])
                assert styles(src) == styles(target), (src, target)
                if g['name'] == 'SceneGallery.csv':
                    style_audit.append(dict(row=ri, column=field, source_tags=styles(src), target_tags=styles(target)))
                selected[gi, ri, ci] = target
                if target != src:
                    edits.append((start, stop, raw[start:stop], encode(target)))
                ledger.append(dict(surface=g['name'], file='sharedassets1.assets', pid=2768, grid=gi, row=ri, column=field, source=src, target=target, **origin))
    assert gallery_index == 172
    lengths = []
    for gi, g in enumerate(grids):
        old = sum((len(s.encode('utf-16-le')) // 2 for row in g['rows'] for s in row))
        assert old == g['text_length']
        new = sum((len(selected.get((gi, ri, ci), s).encode('utf-16-le')) // 2 for ri, row in enumerate(g['rows']) for ci, s in enumerate(row)))
        lengths.append(dict(name=g['name'], source=old, target=new))
        if old != new:
            pos = g['length_offset']
            edits.append((pos, pos + 4, raw[pos:pos + 4], struct.pack('<I', new)))
    candidate = apply(raw, edits)
    after, gg = chapter_spans(candidate)
    assert set(after) == set(mapping)
    for key, (_, _, src) in mapping.items():
        assert after[key][2] == selected.get(key, src), key
    before, after_parsed = (chapter(raw), chapter(candidate))
    assert before['refs'] == after_parsed['refs'] and before['name'] == after_parsed['name']
    return (candidate, dict(fields=len(selected), changed_spans=len(edits), inverse_proven=True, source_sha256=sha(raw), target_sha256=sha(candidate), text_lengths=lengths, gallery_styles=style_audit))

def static_target(src):
    if src in STATIC:
        return STATIC[src]
    if src in NAMES:
        return NAMES[src]
    if src.startswith('本ゲームは'):
        return AUTO_SAVE + ('\r\n' if src.endswith('\r\n') else '')
    if src.startswith('本作品の内容は'):
        return caution(src) + ('\r' if src.endswith('\r') else '')
    if 'あああ' in src:
        return src.replace('あ', '啊')
    assert not re.search('[\\u3040-\\u30ff]', src), src
    return src

def speaker_audit(lookup, ledger):
    parsed = json.loads((OUT / 'chapter_parsed.json').read_text('utf8'))
    g = next((g for g in parsed['grids'] if Path(g['name']).name == 'Character.csv'))
    headers = g['rows'][g['header_row']]['cells']
    keys = {dict(zip(headers, row['cells'])).get('CharacterName') for i, row in enumerate(g['rows']) if i != g['header_row']}
    count = collections.Counter()
    protected = collections.Counter()
    for line in (ROOT / 'story_intake/story_raw.jsonl').read_text('utf8').splitlines():
        row = json.loads(line)
        src = row['speaker']
        if row['cmd'] == 'Selection' or not src:
            continue
        if src in keys or re.search('<param=[^>]+>', src):
            protected[src] += 1
        else:
            count[src] += 1
    common = _ptp_config.value('common_400b8c2d37')
    records = []
    for src, n in count.items():
        reduced = unicodedata.normalize('NFKC', src)
        manual = NAMES.get(src, NAMES.get(reduced, common.get(src)))
        assert manual is not None, src
        target, origin = prefer(src, manual, lookup)
        record = dict(surface='speaker_literal', source=src, target=target, count=n, **origin)
        ledger.append(record)
        records.append(record)
    (OUT / 'speaker_key_audit.json').write_text(json.dumps(dict(unkeyed=records, protected=dict(protected)), ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def literals(raw):
    h = struct.unpack_from('<64I', raw)
    assert h[:2] == (4205910959, 31)
    offset, size, start, length = h[2:6]
    assert size % 8 == 0
    out = []
    for pos in range(offset, offset + size, 8):
        n, index = struct.unpack_from('<II', raw, pos)
        assert index + n <= length
        out.append(raw[start + index:start + index + n].decode('utf8'))
    return out

def metadata_bytes(ledger=None):
    source = (DATA / 'Managed/Metadata/global-metadata.dat').read_bytes()
    values = literals(source)
    header = list(struct.unpack_from('<64I', source))
    start, length = header[4:6]
    assert values[8901] == '雛' and values[8875] == '亜麻乃'
    parts = []
    records = []
    offset = 0
    for i, src in enumerate(values):
        target = NATIVE.get(i, src)
        raw = target.encode('utf8')
        assert formats(src) == formats(target), (i, src, target)
        parts.append(raw)
        records.append((len(raw), offset))
        offset += len(raw)
        if i in NATIVE and ledger is not None:
            ledger.append(dict(surface='native_metadata', file='Managed/Metadata/global-metadata.dat', literal=i, source=src, target=target, provenance='native_visible_or_default_initializer', db_ids=[]))
    payload = b''.join(parts)
    old_end = start + length + 3 & ~3
    new_data = payload + bytes(-len(payload) % 4)
    shift = len(new_data) - (old_end - start)
    out = bytearray(source[:start] + new_data + source[old_end:])
    header[5] = len(payload)
    for i in range(2, 64, 2):
        if i != 4 and header[i] >= old_end:
            header[i] += shift
    struct.pack_into('<64I', out, 0, *header)
    for i, (n, offset) in enumerate(records):
        struct.pack_into('<II', out, header[2] + 8 * i, n, offset)
    assert literals(out) == [NATIVE.get(i, s) for i, s in enumerate(values)]
    old_header = struct.unpack_from('<64I', source)
    for i in range(6, 64, 2):
        assert source[old_header[i]:old_header[i] + old_header[i + 1]] == out[header[i]:header[i] + header[i + 1]], i
    return (bytes(out), dict(source_sha256=sha(source), target_sha256=sha(out), changed_literals=sorted(NATIVE), offset_shift=shift, nonliteral_tables_byte_identical=True))

def write_metadata(path):
    raw, report = metadata_bytes()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return report

def apply_ui(envs):
    lookup = lookup_db()
    ledger = []
    modified = collections.defaultdict(list)
    objects = {f: {o.path_id: o for o in env.objects} for f, env in envs.items()}
    shared = objects['sharedassets1.assets']
    for pid in range(182, 187):
        obj = shared[pid]
        tree = obj.read_typetree()
        tree['m_Script'] = table(pid, tree['m_Script'], lookup, ledger)
        obj.save_typetree(tree)
        modified['sharedassets1.assets'].append(pid)
    obj = shared[2768]
    raw = current_raw(obj)
    candidate, ch = chapter_changes(raw, lookup, ledger)
    obj.set_raw_data(candidate)
    modified['sharedassets1.assets'].append(2768)
    fields = json.loads((OUT / 'static_widget_candidates.json').read_text('utf8'))
    custom = json.loads((OUT / 'custom_display_candidates.json').read_text('utf8'))
    custom_targets = {'Auto': '自动', 'No Data': '无数据', 'scene {0:00}': '场景 {0:00}'}
    groups = collections.defaultdict(list)
    for row in fields:
        if row['source']:
            groups[row['file'], row['pid']].append(dict(offset=row['text_offset_candidate'], source=row['source'], component=row['cls'], field='m_Text', manual=static_target(row['source']), surface='static_ui', object=row['object']))
    for row in custom:
        groups[row['file'], row['pid']].append(dict(offset=row['offset'], source=row['source'], component=row['cls'], field='serialized_display_format', manual=custom_targets.get(row['source'], row['source']), surface='serialized_ui_field'))
    for (filename, pid), items in groups.items():
        obj = objects[filename][pid]
        raw = current_raw(obj)
        edits = []
        shift = 0
        written = []
        for item in sorted(items, key=lambda v: v['offset']):
            src = item['source']
            target, origin = prefer(src, item['manual'], lookup)
            pos = item['offset']
            assert formats(src) == formats(target) and styles(src) == styles(target), (src, target)
            stop = pos + len(encode(src))
            assert raw[pos:stop] == encode(src), (filename, pid, pos)
            record = {k: v for k, v in item.items() if k != 'manual'}
            record.update(file=filename, pid=pid, source_offset=pos, offset=pos + shift, target=target, **origin)
            ledger.append(record)
            written.append(record)
            new = encode(target)
            if target != src:
                edits.append((pos, stop, raw[pos:stop], new))
                shift += len(new) - len(encode(src))
        if edits:
            candidate = apply(raw, edits)
            obj.set_raw_data(candidate)
            modified[filename].append(pid)
            for row in written:
                r = Reader(candidate)
                r.pos = row['offset']
                assert r.text() == row['target']
    speaker_audit(lookup, ledger)
    _, meta = metadata_bytes(ledger)
    (OUT / 'ui_ledger.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in ledger)), encoding='utf8')
    report = dict(entries=len(ledger), surfaces=dict(collections.Counter((r['surface'] for r in ledger))), modified_objects={f: sorted(set(ids)) for f, ids in modified.items()}, chapter=ch, metadata=meta, runtime_tested=False)
    (OUT / 'ui_build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return report

def verify_ui(envs, metadata_path=None):
    objects = {f: {o.path_id: o for o in env.objects} for f, env in envs.items()}
    ledger = [json.loads(s) for s in (OUT / 'ui_ledger.jsonl').read_text('utf8').splitlines()]
    shared = objects['sharedassets1.assets']
    _, grids = chapter_spans(shared[2768].get_raw_data())
    table_rows = {}
    checked = collections.Counter()
    metadata = literals(Path(metadata_path).read_bytes()) if metadata_path else None
    for row in ledger:
        kind = row['surface']
        if kind == 'localization':
            pid = row['pid']
            if pid not in table_rows:
                table_rows[pid] = re.split('\\r\\n|\\r|\\n', shared[pid].read_typetree()['m_Script'])
            cells = table_rows[pid][row['row']].split('\t')
            assert cells[0] == row['key'] and cells[1] == row['target'], row
        elif kind in ('Character.csv', 'Param.csv', 'SceneGallery.csv', 'Sound.csv'):
            g = grids[row['grid']]
            h = g['rows'][g['header']]
            assert g['rows'][row['row']][h.index(row['column'])] == row['target'], row
        elif kind in ('static_ui', 'serialized_ui_field'):
            raw = objects[row['file']][row['pid']].get_raw_data()
            reader = Reader(raw)
            reader.pos = row['offset']
            assert reader.text() == row['target'], row
        elif kind == 'native_metadata':
            if metadata:
                assert metadata[row['literal']] == row['target'], row
        elif kind == 'speaker_literal':
            continue
        else:
            raise AssertionError(kind)
        checked[kind] += 1
    for g in grids:
        assert sum((len(s.encode('utf-16-le')) // 2 for row in g['rows'] for s in row)) == g['text_length'], g['name']
    return dict(status='PASS', checked=dict(checked), all_grid_utf16_lengths=True, chapter_exact_eof=True, runtime_tested=False)

def main():
    import UnityPy
    envs = {f: UnityPy.load(str(DATA / f)) for f in ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets')}
    r = apply_ui(envs)
    print(r['entries'], r['surfaces'])
if __name__ == '__main__':
    main()
