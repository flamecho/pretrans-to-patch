"""Version-specific visible UI edits with reversible byte-span validation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_62ffe8f04c as _ptp_config
from pathlib import Path
import collections, hashlib, json, re, struct, sys
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(OUT)]
from source_inventory import ROOT
from scan_text import read_db, metadata_literals
from chapter_contract import parse as parse_chapter
from book_contract import Reader
from ui_zh import SYSTEM, EXAMPLE, ADVERROR, ERROR, AUTO_SAVE, caution
from names_zh import NAMES, DEFAULT_NAME, DEFAULT_FAMILY
DATA = ROOT / 'romfs_v102/Data'
NAMES.update(_ptp_config.value('text_mapping_ff013a639b'))
SPEAKERS = _ptp_config.value('speakers_cb125b5deb')
STATIC = _ptp_config.value('static_e5d1bc6999')
SOUND = _ptp_config.value('sound_efd8fdd6f1')
TABLES = {197: ADVERROR, 198: SYSTEM, 199: ERROR, 200: EXAMPLE}
MISSING_RUNTIME = _ptp_config.value('missing_runtime_ac34ec26a5')
NATIVE = _ptp_config.value('text_mapping_e31ced1496')
NATIVE_DEBUG_SOURCES = {2646: 'FPS:{0,3:#0.} Simple:{1,3:#0.00}\n', 3680: 'Language:None', 6033: 'Version:{0}  Unity:{1}  UTAGE:{2} \n', 3869: 'Mem:\nSystem ', 48: '\nGraphic ', 47: '\nGC ', 56: '\nUsedHeap ', 49: '\nMonoHeap ', 50: '\nMonoUsedHeap ', 3679: 'Language: ', 107: '  VoiceLang: ', 3683: 'Languages{ ', 2274: 'DataLang: ', 105: '  DefaultLang: '}
SERIALIZED_UI = [dict(file='level1', pid=1900, offset=144, component='Text', field='m_Text', source='Button1', target='按钮1'), dict(file='level1', pid=1982, offset=144, component='Text', field='m_Text', source='Title', target='标题'), dict(file='level1', pid=2030, offset=144, component='Text', field='m_Text', source='Button2', target='按钮2'), dict(file='level1', pid=2177, offset=144, component='Text', field='m_Text', source='Debug.Log', target='调试日志'), dict(file='sharedassets1.assets', pid=4230, offset=144, component='Text', field='m_Text', source='Toggle', target='切换'), dict(file='sharedassets1.assets', pid=4169, offset=92, component='MyUguiSaveLoadItem', field='UtageUguiSaveLoadItem.formatNoAuto', source='Auto', target='自动'), dict(file='sharedassets1.assets', pid=4169, offset=148, component='MyUguiSaveLoadItem', field='UtageUguiSaveLoadItem.textEmpty', source='No Data', target='无数据'), dict(file='sharedassets1.assets', pid=4354, offset=120, component='MyUguiSceneGalleryItem', field='formatIndexText', source='scene {0:00}', target='场景 {0:00}')]

def sha(b):
    return hashlib.sha256(b).hexdigest()

def norm(s):
    return re.sub('(?:\\\\r\\\\n|\\\\n|[\\u3000\\s])+', '', s)

def encode(s):
    b = s.encode('utf8')
    return struct.pack('<I', len(b)) + b + b'\x00' * (-len(b) % 4)

def apply(raw, changes):
    end = 0
    parts = []
    inverse = []
    cursor = 0
    for start, stop, old, new in sorted(changes):
        assert start >= end and raw[start:stop] == old
        gap = raw[end:start]
        parts.extend((gap, new))
        cursor += len(gap)
        inverse.append((cursor, cursor + len(new), new, old))
        cursor += len(new)
        end = stop
    parts.append(raw[end:])
    out = b''.join(parts)
    restore = []
    end = 0
    for a, b, old, new in inverse:
        assert out[a:b] == old
        restore.extend((out[end:a], new))
        end = b
    restore.append(out[end:])
    assert b''.join(restore) == raw
    return out

def db_lookup():
    lookup = collections.defaultdict(list)
    for i, s, t, origin in read_db():
        if t:
            lookup[norm(s)].append((i, s, t))
    return lookup

def prefer(source, manual, lookup):
    candidates = lookup.get(norm(source), [])
    targets = {r[2] for r in candidates}
    if len(targets) == 1:
        return (next(iter(targets)), dict(provenance='sqlite_rengong', db_ids=[r[0] for r in candidates]))
    return (manual, dict(provenance='direct_context_translation', db_ids=[]))

def table_text(pid, text, lookup, ledger):
    if pid == 198:
        assert text.endswith('\r\n')
        for key, target in MISSING_RUNTIME.items():
            assert '\r\n' + key + '\t' not in text, key
            text += key + '\t' + target + '\t' + target + '\r\n'
    endings = re.findall('\\r\\n|\\r|\\n', text)
    lines = re.split('\\r\\n|\\r|\\n', text)
    assert len(lines) == len(endings) + 1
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
        if pid == 201:
            manual = re.sub('^scene\\s*', '场景 ', src, flags=re.I)
            manual = re.sub('^Ending\\s*', '结局 ', manual, flags=re.I)
            assert manual != src, (key, src)
        elif pid == 198 and key == 'CautionText':
            manual = caution(src)
        elif pid == 198 and key == 'AutoSaveText':
            manual = AUTO_SAVE
        elif pid == 198 and (key in ('LockContentsTitle', 'DownloadCount') or key in MISSING_RUNTIME):
            manual = src
        elif key in TABLES[pid]:
            manual = TABLES[pid][key]
        else:
            assert pid == 200 and re.fullmatch('(Switch|XBox|Key_).*', key), (pid, key, src)
            manual = src
        target, origin = prefer(src, manual, lookup)
        assert collections.Counter(re.findall('\\{\\d+\\}', target)) == collections.Counter(re.findall('\\{\\d+\\}', src)), (pid, key, src, target)
        cells[1] = target
        ledger.append(dict(surface='localization', file='sharedassets1.assets', pid=pid, row=ri, key=key, source=src, target=target, **origin))
        if key in MISSING_RUNTIME:
            ledger[-1]['provenance'] = 'missing_runtime_key_added'
            ledger[-1]['source'] = ''
            ledger[-1]['added'] = True
        output.append('\t'.join(cells))
    result = ''.join((s + (endings[i] if i < len(endings) else '') for i, s in enumerate(output)))
    assert result.count('\n') == text.count('\n')
    assert result.startswith('\ufeff') == text.startswith('\ufeff')
    return result

def chapter_spans(raw):
    r = Reader(raw)
    r.pos = 28
    r.string()
    r.string()
    n = r.u32()
    r.pos += n * 12
    ng = r.u32()
    out = {}
    grids = []
    for gi in range(ng):
        nr = r.u32()
        rows = []
        for ri in range(nr):
            idx = r.u32()
            nc = r.u32()
            cells = []
            for ci in range(nc):
                start = r.pos
                value = r.string()
                out[gi, ri, ci] = (start, r.pos, value)
                cells.append(value)
            empty = r.u32()
            comment = r.u32()
            rows.append(cells)
        name = r.string()
        kind = r.u32()
        length_offset = r.pos
        length = r.u32()
        header = r.u32()
        grids.append(dict(name=Path(name).name, rows=rows, header=header, text_length=length, text_length_offset=length_offset))
    assert len(raw) - r.pos == 4 and raw[r.pos:] == bytes(4)
    return (out, grids)

def chapter_edits(raw, lookup, ledger):
    mapping, grids = chapter_spans(raw)
    changes = []
    selected = {}
    gallery = (OUT / 'gallery_zh.txt').read_text('utf8').splitlines()
    assert len(gallery) == 214
    gallery_index = 0
    style_audit = []
    for gi, g in enumerate(grids):
        headers = g['rows'][g['header']]
        for ri, cells in enumerate(g['rows']):
            if ri == g['header']:
                continue
            f = dict(zip(headers, cells))
            targets = {}
            if g['name'] == 'Character.csv' and f.get('NameText'):
                src = f['NameText']
                assert src in NAMES, src
                targets['NameText'] = NAMES[src]
                if f.get('CharacterName') == 'HIN':
                    assert src == '雛'
                    targets['NameText'] = src
            elif g['name'] == 'SceneGallery.csv':
                target = gallery[gallery_index]
                gallery_index += 1
                targets['Title'] = target
                if f.get('Japanese'):
                    targets['Japanese'] = target
            elif g['name'] == 'Sound.csv' and f.get('Title'):
                src = f['Title']
                assert src in SOUND, src
                targets['Title'] = SOUND[src]
                if f.get('Japanese'):
                    targets['Japanese'] = SOUND[src]
            elif g['name'] == 'Param.csv':
                if f.get('Label') == 'defaultName_Japanese':
                    targets['Value'] = DEFAULT_NAME
                if f.get('Label') == 'defaultFamilyName_Japanese':
                    targets['Value'] = DEFAULT_FAMILY
            for field, manual in targets.items():
                ci = headers.index(field)
                start, stop, src = mapping[gi, ri, ci]
                target, origin = prefer(src, manual, lookup)
                if g['name'] == 'SceneGallery.csv':
                    tags = lambda s: re.findall('</?(?:cspace|scale)(?:=[^>]+)?>', s)
                    if tags(target) != tags(src):
                        target = manual
                        origin = dict(provenance='direct_context_translation_preserved_style', db_ids=[])
                    assert tags(target) == tags(src), (src, target)
                    style_audit.append(dict(row=ri, column=field, source_tags=tags(src), target_tags=tags(target), preserved=True))
                if g['name'] == 'Character.csv' and f.get('CharacterName') == 'HIN':
                    target = src
                    origin = dict(provenance='internal_localize_key_for_dynamic_name', db_ids=[])
                if g['name'] == 'Param.csv':
                    target = manual
                    origin = dict(provenance='default_initializer', db_ids=[])
                selected[gi, ri, ci] = target
                if src != target:
                    changes.append((start, stop, raw[start:stop], encode(target)))
                ledger.append(dict(surface=g['name'], file='sharedassets1.assets', pid=2955, grid=gi, row=ri, column=field, source=src, target=target, **origin))
    assert gallery_index == 214
    counts = []
    for gi, g in enumerate(grids):
        original_count = sum((len(s.encode('utf-16-le')) // 2 for row in g['rows'] for s in row))
        assert original_count == g['text_length'], g['name']
        target_count = sum((len(selected.get((gi, ri, ci), s).encode('utf-16-le')) // 2 for ri, row in enumerate(g['rows']) for ci, s in enumerate(row)))
        if target_count != original_count:
            p = g['text_length_offset']
            changes.append((p, p + 4, raw[p:p + 4], struct.pack('<I', target_count)))
        counts.append(dict(grid=g['name'], source=original_count, target=target_count))
    candidate = apply(raw, changes)
    after, after_grids = chapter_spans(candidate)
    assert set(after) == set(mapping)
    for k, v in mapping.items():
        assert after[k][2] == selected.get(k, v[2]), k
    a, b = (parse_chapter(raw), parse_chapter(candidate))
    assert a['name'] == b['name'] and a['chapter_name'] == b['chapter_name'] and (a['refs'] == b['refs'])
    assert a['length'] - a['end'] == b['length'] - b['end'] == 4
    return (candidate, dict(fields=len(selected), changed=len(changes), inverse_proven=True, text_lengths=counts, gallery_style_controls=style_audit, source_sha256=sha(raw), candidate_sha256=sha(candidate)))

def static_target(src):
    if src in STATIC:
        return STATIC[src]
    if src.startswith('本ゲームは'):
        return AUTO_SAVE + ('\r\n' if src.endswith('\r\n') else '')
    if src.startswith('本作品の内容は'):
        return caution(src) + ('\r' if src.endswith('\r') else '')
    if 'あああ' in src:
        return src.replace('あ', '啊')
    assert not re.search('[\\u3041-\\u30ff]', src), repr(src)
    return src

def metadata_bytes(ledger=None):
    raw = (DATA / 'Managed/Metadata/global-metadata.dat').read_bytes()
    values = metadata_literals(raw)
    assert values[9900] == '亜麻乃' and values[9926] == '雛'
    h = list(struct.unpack_from('<95I', raw))
    start, length = h[5:7]
    offsets = [0]
    parts = []
    for i, s in enumerate(values):
        target = NATIVE.get(i, s)
        b = target.encode('utf8')
        parts.append(b)
        offsets.append(offsets[-1] + len(b))
        if i in NATIVE_DEBUG_SOURCES:
            assert s == NATIVE_DEBUG_SOURCES[i], (i, s)
            assert re.findall('\\{[^{}]+\\}', s) == re.findall('\\{[^{}]+\\}', target), (i, s, target)
        if i in NATIVE and ledger is not None:
            ledger.append(dict(surface='native_metadata', file='Managed/Metadata/global-metadata.dat', literal=i, source=s, target=target, provenance='native_visible_debug_label' if i in NATIVE_DEBUG_SOURCES else 'native_default_and_speed_sample', db_ids=[]))
    data = b''.join(parts)
    delta = len(data) - length
    old_end = start + length + 3 & ~3
    data_pad = data + b'\x00' * (-len(data) % 4)
    shift = len(data_pad) - (old_end - start)
    candidate = bytearray(raw[:start] + data_pad + raw[old_end:])
    h[6] = len(data)
    for idx in range(2, 95, 3):
        if idx not in (2, 5) and h[idx] >= old_end:
            h[idx] += shift
    struct.pack_into('<95I', candidate, 0, *h)
    struct.pack_into(f'<{len(offsets)}I', candidate, h[2], *offsets)
    after = metadata_literals(candidate)
    assert len(after) == len(values)
    assert all((s == NATIVE.get(i, v) for i, (s, v) in enumerate(zip(after, values))))
    oldh = struct.unpack_from('<95I', raw)
    for idx in range(8, 95, 3):
        assert raw[oldh[idx]:oldh[idx] + oldh[idx + 1]] == candidate[h[idx]:h[idx] + h[idx + 1]], idx
    return (bytes(candidate), dict(literals_changed=list(NATIVE), source_sha256=sha(raw), candidate_sha256=sha(candidate), offset_shift=shift, nonliteral_tables_byte_identical=True))

def write_metadata(output_path):
    candidate, report = metadata_bytes()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(candidate)
    return report

def verify_ui(envs, metadata_path=None):
    """Read a serialized output against durable ledger, independent of writes."""
    ledger = [json.loads(s) for s in (OUT / 'ui_ledger.jsonl').read_text('utf8').splitlines()]
    objects = {name: {o.path_id: o for o in env.objects} for name, env in envs.items()}
    chapter_raw = objects['sharedassets1.assets'][2955].get_raw_data()
    _, grids = chapter_spans(chapter_raw)
    text_tables = {}
    checked = collections.Counter()
    for row in ledger:
        kind = row['surface']
        if kind == 'localization':
            pid = row['pid']
            if pid not in text_tables:
                text = objects['sharedassets1.assets'][pid].read_typetree()['m_Script']
                text_tables[pid] = re.split('\\r\\n|\\r|\\n', text)
            cells = text_tables[pid][row['row']].split('\t')
            assert cells[0] == row['key'] and cells[1] == row['target'], row
        elif kind in ('Character.csv', 'Param.csv', 'SceneGallery.csv', 'Sound.csv'):
            g = grids[row['grid']]
            h = g['rows'][g['header']]
            assert g['rows'][row['row']][h.index(row['column'])] == row['target'], row
        elif kind == 'static_ui':
            b = objects[row['file']][row['pid']].get_raw_data()
            old = next((x for x in (json.loads(s) for s in (ROOT / 'ui.jsonl').read_text('utf8').splitlines()) if x['file'] == row['file'] and x['pid'] == row['pid']))
            rr = Reader(b)
            rr.pos = old['offset']
            assert rr.string() == row['target'], row
        elif kind == 'serialized_ui_field':
            b = objects[row['file']][row['pid']].get_raw_data()
            rr = Reader(b)
            rr.pos = row['offset']
            assert rr.string() == row['target'], row
        elif kind == 'native_metadata':
            if metadata_path:
                values = metadata_literals(Path(metadata_path).read_bytes())
                assert values[row['literal']] == row['target'], row
        elif kind == 'speaker_literal':
            continue
        else:
            raise AssertionError(kind)
        checked[kind] += 1
    for g in grids:
        assert sum((len(s.encode('utf-16-le')) // 2 for cells in g['rows'] for s in cells)) == g['text_length'], g['name']
    return dict(status='PASS', checked=dict(checked), all_grid_text_lengths=True, runtime_tested=False)

def apply_ui(envs):
    lookup = db_lookup()
    ledger = []
    reports = []
    modified = collections.defaultdict(list)
    objects = {name: {o.path_id: o for o in env.objects} for name, env in envs.items()}
    shared = objects['sharedassets1.assets']
    for pid in range(197, 202):
        obj = shared[pid]
        tree = obj.read_typetree()
        text = tree['m_Script']
        assert isinstance(text, str)
        candidate = table_text(pid, text, lookup, ledger)
        if candidate != text:
            tree['m_Script'] = candidate
            obj.save_typetree(tree)
            modified['sharedassets1.assets'].append(pid)
    obj = shared[2955]
    candidate, report = chapter_edits(obj.get_raw_data(), lookup, ledger)
    obj.set_raw_data(candidate)
    modified['sharedassets1.assets'].append(2955)
    reports.append(report)
    statics = [json.loads(l) for l in (ROOT / 'ui.jsonl').read_text('utf8').splitlines()]
    for r in statics:
        src = r['source']
        manual = static_target(src)
        target, origin = prefer(src, manual, lookup)
        ledger.append(dict(surface='static_ui', file=r['file'], pid=r['pid'], source=src, target=target, component=r['component'], object=r['object'], **origin))
        if src == target:
            continue
        obj = objects[r['file']][r['pid']]
        raw = obj.get_raw_data()
        p = r['offset']
        end = r['end']
        assert raw[p:end] == encode(src), (r['file'], r['pid'])
        obj.set_raw_data(apply(raw, [(p, end, raw[p:end], encode(target))]))
        modified[r['file']].append(r['pid'])
    custom_groups = collections.defaultdict(list)
    for r in SERIALIZED_UI:
        custom_groups[r['file'], r['pid']].append(r)
    for (filename, pid), rows in custom_groups.items():
        obj = objects[filename][pid]
        raw = obj.get_raw_data()
        changes = []
        shift = 0
        for r in sorted(rows, key=lambda v: v['offset']):
            source = r['source']
            target, origin = prefer(source, r['target'], lookup)
            assert re.findall('\\{[^{}]+\\}', target) == re.findall('\\{[^{}]+\\}', source), (source, target)
            start = r['offset']
            end = start + len(encode(source))
            old = raw[start:end]
            assert old == encode(source), (filename, pid, r)
            new = encode(target)
            item = {**r, 'surface': 'serialized_ui_field', 'source_offset': start, 'offset': start + shift, 'target': target, **origin}
            ledger.append(item)
            changes.append((start, end, old, new))
            shift += len(new) - len(old)
        candidate = apply(raw, changes)
        for item in ledger:
            if item['surface'] == 'serialized_ui_field' and item['file'] == filename and (item['pid'] == pid):
                reader = Reader(candidate)
                reader.pos = item['offset']
                assert reader.string() == item['target']
        obj.set_raw_data(candidate)
        modified[filename].append(pid)
    _, meta = metadata_bytes(ledger)
    speaker_path = ROOT / 'speaker_key_audit.json'
    if speaker_path.exists():
        speakers = json.loads(speaker_path.read_text('utf8'))['unkeyed']
        for r in speakers:
            src = r['source']
            manual = NAMES.get(src, SPEAKERS.get(src))
            assert manual is not None, src
            target, origin = prefer(src, manual, lookup)
            ledger.append(dict(surface='speaker_literal', source=src, target=target, count=r['count'], **origin))
    (OUT / 'ui_ledger.jsonl').write_text(''.join((json.dumps(x, ensure_ascii=False) + '\n' for x in ledger)), encoding='utf8')
    report = dict(entries=len(ledger), surfaces=dict(collections.Counter((x['surface'] for x in ledger))), modified_objects={k: sorted(set(v)) for k, v in modified.items()}, chapter=reports, metadata=meta, runtime_tested=False)
    (OUT / 'ui_build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return report

def main():
    import UnityPy
    envs = {n: UnityPy.load(str(DATA / n)) for n in ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets')}
    report = apply_ui(envs)
    print(json.dumps(report, ensure_ascii=False))
if __name__ == '__main__':
    main()
