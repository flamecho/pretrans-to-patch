"""Repair native Unity wrapping, name literals and system prompts in Vinculum."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import copy
import hashlib
import json
import re
import struct
import zipfile
import UnityPy
from build_vinculum_zh import translations, font_bundle, NAMES
from vinculum_csr import parse, verify_flow
ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'atmosphere/contents/0100AD300B786000/romfs/'
META = 'Data/Managed/Metadata/global-metadata.dat'
SYSTEM = _ptp_config.value('system_b9b92835de')

def sha(b):
    return hashlib.sha256(b).hexdigest()

def name_table(tables):
    exact = tables[0]
    result = {}
    proof = []
    for index, name in NAMES.items():
        if not name:
            continue
        variants = Counter()
        for source, values in exact.items():
            if not source.startswith((name + '「', name + '（')):
                continue
            for tr in values:
                m = re.match('^([^「（\\r\\n]+)[「（]', tr)
                if m:
                    variants[m[1]] += 1
        if variants:
            assert len(variants) == 1, (name, variants)
            target = next(iter(variants))
            origin = '提供的 NS 人工译文名札前缀'
        else:
            target = _ptp_config.value('text_mapping_0bc0c75b4e')[name]
            origin = '2026-11-21 用户授权上下文补译'
        result[name] = target
        proof.append({'id': index, 'source': name, 'translation': target, 'origin': origin})
    result['クライド＆'] = result['クライド'] + '＆'
    result['Ａジェイ＆'] = result['Ａジェイ'] + '＆'
    return (result, proof)

def literal_table(raw):
    magic, version, table, size, pool, nbytes = struct.unpack_from('<6I', raw)
    assert magic == 4205910959 and version == 24 and (size % 8 == 0)
    rows = []
    for i, (n, off) in enumerate(struct.iter_unpack('<II', raw[table:table + size])):
        assert off + n <= nbytes
        rows.append({'index': i, 'offset': off, 'length': n, 'bytes': raw[pool + off:pool + off + n]})
    return (table, pool, nbytes, rows)

def patch_metadata(raw, translations):
    table, pool, nbytes, rows = literal_table(raw)
    out = bytearray(raw)
    selected = {}
    holes = []
    audit = []
    for row in rows:
        try:
            source = row['bytes'].decode('utf-8')
        except UnicodeError:
            continue
        if source not in translations or source == translations[source]:
            continue
        target = translations[source].encode('utf-8')
        selected[row['index']] = (source, target)
    ranges = sorted(set(((r['offset'], r['offset'] + r['length']) for r in rows if r['length'])))
    assert all((a[1] <= b[0] for a, b in zip(ranges, ranges[1:])))
    groups = {}
    for row in rows:
        groups.setdefault(row['offset'], []).append(row)
    for row in rows:
        item = selected.get(row['index'])
        if not item:
            continue
        source, target = item
        off = row['offset']
        old = row['length']
        if len(target) <= old:
            out[pool + off:pool + off + old] = target + b'\x00' * (old - len(target))
            if all((r['index'] in selected for r in groups[off])) and old > len(target):
                holes.append([off + len(target), old - len(target)])
            struct.pack_into('<I', out, table + 8 * row['index'], len(target))
    placements = {}
    for row in rows:
        item = selected.get(row['index'])
        if not item:
            continue
        source, target = item
        off = row['offset']
        if len(target) > row['length']:
            if target not in placements:
                hole = next((h for h in holes if h[1] >= len(target)), None)
                assert hole is not None, ('insufficient checked metadata pool space', source, target)
                placements[target] = hole[0]
                hole[0] += len(target)
                hole[1] -= len(target)
            off = placements[target]
            out[pool + off:pool + off + len(target)] = target
            struct.pack_into('<II', out, table + 8 * row['index'], len(target), off)
        audit.append({'index': row['index'], 'source': source, 'translation': target.decode('utf-8'), 'old_offset': row['offset'], 'new_offset': off, 'origin': 'NS 人工译文优先；2026-11-21 用户授权补译系统提示及姓名片段'})
    nt, np, nn, check = literal_table(out)
    assert (nt, np, nn) == (table, pool, nbytes) and len(out) == len(raw)
    for before, after in zip(rows, check):
        assert after['bytes'] == selected[before['index']][1] if before['index'] in selected else after == before
    assert out[:table] == raw[:table]
    return (bytes(out), audit)

def patch_ui(blob, name, lookup):
    env = UnityPy.load(blob)
    objects = {o.path_id: o for o in env.objects}
    expected = {}
    audit = []
    wraps = 0
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            d = obj.read_typetree()
        except Exception:
            continue
        old = copy.deepcopy(d)
        changes = {}
        if 'm_Text' in d and d['m_Text'] in lookup:
            changes['m_Text'] = {'source': d['m_Text'], 'target': lookup[d['m_Text']]}
            d['m_Text'] = lookup[d['m_Text']]
        elif d.get('m_Text') == '氏名は『アリア＝オースティン』でよろしいですか？':
            value = '姓名为「' + lookup['アリア'] + '·奥斯汀」，确定吗？'
            changes['m_Text'] = {'source': d['m_Text'], 'target': value}
            d['m_Text'] = value
        go_ref = d.get('m_GameObject', {}).get('m_PathID')
        go = objects.get(go_ref)
        go_name = go.read_typetree()['m_Name'] if go else ''
        if name == 'advui.jp' and isinstance(d.get('m_FontData'), dict) and (go_name == 'MainText'):
            assert name == 'advui.jp' and d['m_FontData']['m_FontSize'] == 32 and (d['m_FontData']['m_HorizontalOverflow'] == 1)
            refs = go.read_typetree()['m_Component']
            rects = []
            for r in refs:
                obj2 = objects[r['component']['m_PathID']]
                if obj2.type.name == 'RectTransform':
                    rects.append(obj2.read_typetree())
            rect, = rects
            assert rect['m_SizeDelta'] == {'x': 850.0, 'y': 150.0}
            changes['m_FontData.m_HorizontalOverflow'] = {'source': 1, 'target': 0}
            d['m_FontData']['m_HorizontalOverflow'] = 0
            wraps += 1
        if changes:
            obj.save_typetree(d)
            expected[obj.path_id] = d
            audit.append({'file': name, 'object': obj.path_id, 'game_object': go_name, 'changes': changes})
    output = next(iter(env.files.values())).save(packer='original')
    new = {o.path_id: o for o in UnityPy.load(output).objects}
    for pid, value in expected.items():
        assert new[pid].read_typetree() == value
    return (output, audit, wraps)

def main():
    w = ROOT / _ptp_config.value('input_801a0e6c2d')
    source = w / 'unpacked/romfs'
    database, = Path(_ptp_config.value('input_10d3094321')).glob('*Vinculum*.zip')
    tables = translations(database)
    names, names_proof = name_table(tables)
    lookup = dict(SYSTEM)
    lookup.update(names)
    for name in ('クライド', 'マティアス', 'Ａジェイ', 'シリル', 'キース', 'レオノーレ'):
        lookup['Chapter{0:D} ' + name] = '第{0:D}章 ' + names[name]
        lookup[name + 'の章を始めます。よろしいですか？'] = names[name] + '篇章。确定开始吗？'
    metadata, meta_proof = patch_metadata((source / META).read_bytes(), lookup)
    with zipfile.ZipFile(w / 'final.zip') as z:
        payload = {n[len(PREFIX):]: z.read(n) for n in z.namelist() if n.startswith(PREFIX)}
        original_report = json.loads(z.read('校验报告.json'))
    assert len([n for n in payload if n.endswith('.CSR')]) == 26
    chars = set(map(ord, ''.join(lookup.values())))
    for name, data in payload.items():
        if not name.endswith('.CSR'):
            continue
        records, _ = parse(data)
        verify_flow(records)
        chars.update((ord(c) for r in records for c in r.get('text', '') if ord(c) >= 32))
    font = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
    ui_proof = []
    fonts = wraps = 0
    for p in sorted((source / 'Data/StreamingAssets/prefab').glob('*.jp')):
        data, count, missing = font_bundle(p, font, chars)
        assert not missing & chars, (p, missing & chars)
        if data is None:
            data = p.read_bytes()
        data, proof, count_wrap = patch_ui(data, p.name, lookup)
        if count or proof:
            payload[p.relative_to(source).as_posix()] = data
        fonts += count
        wraps += count_wrap
        ui_proof.extend(proof)
    assert fonts == 12 and wraps == 1
    payload[META] = metadata
    report = {'title_id': '0100AD300B786000', 'patch_version': '0.2.0', 'runtime_tested': False, 'source_patch': original_report, 'nameplates': names_proof, 'metadata_literals': meta_proof, 'ui_changes': ui_proof, 'native_layout': {'dialogue_rect_width': 850, 'dialogue_rect_height': 150, 'font_size': 32, 'horizontal_overflow': 0, 'native_word_wrap': True, 'original_rect_geometry_preserved': True, 'line_width_source': 'advui.jp/MainText RectTransform；保留原生Unity TextGenerator按真实advance自动分行'}, 'font_objects': fonts, 'metadata_input_sha256': sha((source / META).read_bytes()), 'database_sha256': sha(database.read_bytes())}
    out = w / 'repair_v0.2.0.zip'
    with zipfile.ZipFile(out, 'x', zipfile.ZIP_DEFLATED) as z:
        for name, data in payload.items():
            z.writestr(PREFIX + name, data)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2))
        z.writestr('姓名与系统补译.json', json.dumps({'nameplates': names_proof, 'metadata': meta_proof, 'prefabs': ui_proof}, ensure_ascii=False, indent=2))
        z.writestr('SHA256SUMS.txt', ''.join((sha(b) + '  ' + PREFIX + n + '\n' for n, b in payload.items())))
        z.write(font.with_name('OFL.txt'), '霞鹜文楷_OFL.txt')
        z.writestr('安装说明.txt', _ptp_config.value('text_data_a52b5aa9b5'))
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        for name, data in payload.items():
            assert z.read(PREFIX + name) == data
    print('Vinculum repair candidate', len(payload), 'files', fonts, 'fonts', len(meta_proof), 'native literal changes', len(ui_proof), 'UI fields', out, flush=True)
if __name__ == '__main__':
    main()
