"""Read packaged native resources independently against baseline/original."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter, defaultdict
import copy
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import sys
import zipfile
import numpy as np
import UnityPy
from PIL import Image
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from audit_consumers import RELS, schemas, tree_for, literals, leaves
from inspect_baseline import progress
from prepare_font_preview import obj_find, render_sdf
from reflow_release import pages, flat, tokens_for, width_function, WIDTH, MAX_ROWS, MACRO, CLOSE
from prepare_release_text import NATIVE, path_set, path_get
from plan_supplements import visible_json
PREFIX = 'atmosphere/contents/01006530151F0000/romfs/'
METADATA = 'Data/Managed/Metadata/global-metadata.dat'
SCENARIOS = ['Data/StreamingAssets/scenario/scenario00', 'Data/StreamingAssets/scenario/scenario01']

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main(package):
    donors = schemas()
    plans = json.loads((WORK / 'reports/supplement_applied_release_v2.json').read_text(encoding='utf-8'))
    edits = defaultdict(list)
    for row in plans:
        edits[row['bundle'], row['file'], row['id']].append(row)
    corrections = [json.loads(s) for s in (WORK / 'reports/translation_corrections.jsonl').read_text(encoding='utf-8').splitlines()]
    fonts = json.loads((WORK / 'reports/font_production.json').read_text(encoding='utf-8'))
    tables = json.loads((WORK / 'reports/final_sdf_tables.json').read_text(encoding='utf-8'))
    alpha = Image.open(WORK / 'reports/final_sdf_atlas.png').convert('L')
    font_payload = (WORK / 'preview/user_neo_zhisong_bold_20261206_v2/font/KamigamiSerif-Medium.ttf').read_bytes()
    required = set()
    stats = Counter()
    report = {'runtime_tested': False, 'package': str(package), 'checks': {}, 'resources': [], 'layout_exceptions': []}
    bindings = json.loads((WORK / 'reports/default_font_bindings.json').read_text(encoding='utf-8'))
    width = width_function()
    with zipfile.ZipFile(package) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) and archive.testzip() is None
        assert all((not n.startswith(('/', '\\')) and '..' not in Path(n).parts for n in names))
        expected_payloads = {PREFIX + p for p in (*RELS, *SCENARIOS, METADATA)}
        assert {n for n in names if n.startswith('atmosphere/')} == expected_payloads
        release_manifest = json.loads(archive.read('发布清单.json'))
        assert release_manifest['title_id'] == '01006530151F0000'
        assert release_manifest['version'] == '1.1.2'
        assert release_manifest['runtime_tested'] is False
        declared = {PREFIX + r['path']: r for r in release_manifest['payloads']}
        assert len(release_manifest['payloads']) == 7 and set(declared) == expected_payloads
        manifest = {}
        for line in archive.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, name = line.split('  ', 1)
            manifest[name] = digest
        assert set(manifest) == expected_payloads
        for name, digest in manifest.items():
            data = archive.read(name)
            assert sha(data) == digest == declared[name]['sha256']
            assert len(data) == declared[name]['bytes']
            assert sha((WORK / 'original' / declared[name]['path']).read_bytes()) == declared[name]['original_sha256']
        assert release_manifest['sdf_characters'] == len(tables['characters'])
        assert release_manifest['font_sha256'] == sha(font_payload)
        report['checks']['release_manifest_matches_exact_payloads_and_originals'] = True
        report['checks']['zip_crc_paths_manifest'] = True
        late_layout = json.loads(archive.read('审计/late_layout_ledger.json'))
        for row in late_layout:
            clean = lambda s: s.replace('\r\n', '\n').replace('\r', '\n')
            first, last = (clean(row['frozen']), clean(row['target']))
            assert first.replace('\n', '') == last.replace('\n', '')
            assert [s.replace('\n', '') for s in first.split('\n\n')] == [s.replace('\n', '') for s in last.split('\n\n')]
        report['checks']['auxiliary_layout_preserves_text_and_paragraph_boundaries'] = True
        for rel in SCENARIOS:
            baseline = UnityPy.load(str(WORK / 'baseline' / rel))
            final = UnityPy.load(archive.read(PREFIX + rel))
            before = {(o.assets_file.name, o.path_id): o for o in baseline.objects}
            after = {(o.assets_file.name, o.path_id): o for o in final.objects}
            assert set(before) == set(after)
            changed = 0
            for key, obj in after.items():
                original = before[key]
                if obj.type.name != 'TextAsset':
                    assert obj.get_raw_data() == original.get_raw_data()
                    continue
                a, b = (original.read(), obj.read())
                assert a.m_Name == b.m_Name
                first = a.m_Script.decode('utf-8') if isinstance(a.m_Script, bytes) else a.m_Script
                last = b.m_Script.decode('utf-8') if isinstance(b.m_Script, bytes) else b.m_Script
                old_events, new_events = (list(pages(first)), list(pages(last)))
                assert len(old_events) == len(new_events)
                page_index = 0
                for (ak, al), (bk, bl) in zip(old_events, new_events):
                    assert ak == bk
                    if ak == 'control':
                        assert al == bl
                        continue
                    frozen = flat(al)
                    for row in corrections:
                        frozen = frozen.replace(row['before'], row['after'])
                    assert flat(bl) == frozen, (rel, a.m_Name, page_index)
                    assert MACRO.findall(flat(bl)) == MACRO.findall(flat(al))
                    assert len(bl) <= MAX_ROWS
                    for row_index, line in enumerate(bl):
                        body = line.rstrip('\r\n')
                        measured = sum((width(t) for t in tokens_for(body)))
                        assert measured <= WIDTH + 0.01, (rel, a.m_Name, page_index, body, measured)
                        required.update(MACRO.sub('结衣', body))
                        if row_index and body and (body[0] in CLOSE):
                            assert body.startswith('…'), (rel, a.m_Name, page_index, body)
                    if any((s.startswith('…') for s in bl[1:])):
                        report['layout_exceptions'].append({'bundle': rel, 'script': a.m_Name, 'page': page_index, 'reason': '原作长停顿或省略号引导的独立句；逐项语义复核，保留原文标点'})
                    stats['pages'] += 1
                    page_index += 1
                changed += obj.get_raw_data() != original.get_raw_data()
                stats['scripts'] += 1
            report['resources'].append({'path': rel, 'changed_script_objects': changed})
            progress(f'成品ZIP独立回读：{rel}全部正文/指令/宏/页界及宽高约束通过。')
        for rel in RELS:
            baseline = UnityPy.load(str(WORK / 'baseline' / rel))
            original = UnityPy.load(str(WORK / 'original' / rel))
            final = UnityPy.load(archive.read(PREFIX + rel))
            before = {(o.assets_file.name, o.path_id): o for o in baseline.objects}
            original_objects = {(o.assets_file.name, o.path_id): o for o in original.objects}
            after = {(o.assets_file.name, o.path_id): o for o in final.objects}
            assert set(before) == set(after) == set(original_objects)
            for filename, asset_file in next(iter(final.files.values())).files.items():
                if not hasattr(asset_file, 'externals'):
                    continue
                baseline_file = next(iter(baseline.files.values())).files[filename]
                descriptor = lambda x: (x.path, bytes(x.guid), x.type)
                previous = [descriptor(x) for x in baseline_file.externals]
                current = [descriptor(x) for x in asset_file.externals]
                append = [r for r in bindings['external_appends'] if rel == RELS[0] and r['file'] == filename]
                assert current[:len(previous)] == previous
                if append:
                    assert len(append) == 1 and len(current) == len(previous) + 1
                    assert current[-1][0] == append[0]['path'] and append[0]['index'] == len(current)
                else:
                    assert current == previous
            for row in bindings['bindings']:
                if row['bundle'] != rel:
                    continue
                component = after[row['file'], row['id']]
                pointer = path_get(tree_for(component, donors), row['path'])
                assert pointer == row['target']
                owner = component.assets_file
                assert 1 <= pointer['m_FileID'] <= len(owner.externals)
                external = owner.externals[pointer['m_FileID'] - 1].path
                target_file = external.replace('\\', '/').rsplit('/', 1)[-1]
                target = after[target_file, pointer['m_PathID']]
                assert target.type.name == 'Font'
                assert bytes(target.read_typetree()['m_FontData']) == font_payload
            font_keys = {}
            for row in fonts['copies']:
                if row['bundle'] == rel:
                    font_keys[row['file'], row['id']] = row['kind']
                    if row['kind'] == 'sdf':
                        font_keys[row['file'], row['texture_id']] = 'atlas'
                        tree = tree_for(original_objects[row['file'], row['id']], donors)
                        font_keys[row['file'], tree['material']['m_PathID']] = 'material'
            changed = 0
            for key, obj in after.items():
                base = before[key]
                source = original_objects[key]
                identity = (rel, *key)
                kind = font_keys.get(key)
                if kind == 'dynamic':
                    tree = obj.read_typetree()
                    expected = source.read_typetree()
                    expected['m_FontData'] = font_payload
                    expected['m_FontNames'] = ['Kamigami Serif', 'KamigamiSerif-Medium']
                    tree['m_FontData'] = bytes(tree['m_FontData'])
                    assert tree == expected, ('Dynamic font fields differ', rel, key)
                elif kind == 'sdf':
                    tree = tree_for(obj, donors)
                    expected = copy.deepcopy(tree_for(source, donors))
                    expected['m_GlyphTable'] = tables['glyphs']
                    expected['m_CharacterTable'] = tables['characters']
                    expected['m_UsedGlyphRects'] = tables['used']
                    expected['m_FreeGlyphRects'] = []
                    expected['m_FontFeatureTable']['m_GlyphPairAdjustmentRecords'] = []
                    expected['m_FaceInfo']['m_FamilyName'] = 'Kamigami Serif'
                    expected['m_FaceInfo']['m_StyleName'] = 'Medium'
                    assert tree == expected
                elif kind == 'atlas':
                    tree = obj.read_typetree()
                    expected = source.read_typetree()
                    if not expected['m_StreamData']['size']:
                        expected['image data'] = alpha.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
                    assert tree == expected
                    actual = obj.read().image.convert('RGBA').getchannel('A')
                    assert actual.tobytes() == alpha.tobytes()
                elif kind == 'material':
                    assert obj.get_raw_data() == source.get_raw_data()
                elif identity in edits:
                    rows = edits[identity]
                    if rows[0]['kind'] == 'json':
                        expected = json.loads(base.read().m_Script, strict=False)
                        for row in rows:
                            path_set(expected, row['path'], row['target'])
                        actual = json.loads(obj.read().m_Script, strict=False)
                        assert actual == expected
                        for path, text in leaves(actual):
                            required.update(text)
                    else:
                        expected = copy.deepcopy(tree_for(base, donors))
                        for row in rows:
                            path_set(expected, row['path'], row['target'])
                        assert tree_for(obj, donors) == expected
                else:
                    assert obj.get_raw_data() == base.get_raw_data(), ('Unapproved object edit', rel, key)
                if obj.type.name == 'TextAsset':
                    try:
                        data = json.loads(obj.read().m_Script, strict=False)
                    except (ValueError, TypeError):
                        data = None
                    if data is not None:
                        for path, text in leaves(data):
                            if visible_json(obj.read().m_Name, path):
                                required.update(text)
                if obj.type.name == 'MonoBehaviour' and kind != 'sdf':
                    try:
                        tree = tree_for(obj, donors)
                    except Exception:
                        tree = {}
                    for field in ('m_text', 'm_Text', 'pageTitle', 'initname', 'initnickname', 'playerdefaultname'):
                        if isinstance(tree.get(field), str):
                            required.update(tree[field])
                changed += obj.get_raw_data() != base.get_raw_data()
            base_bundle = next(iter(baseline.files.values()))
            orig_bundle = next(iter(original.files.values()))
            final_bundle = next(iter(final.files.values()))
            streams = [n for n, v in base_bundle.files.items() if n.endswith('.resS')]
            for name in streams:
                old = bytes(base_bundle.files[name].bytes)
                now = bytes(final_bundle.files[name].bytes)
                assert len(now) == len(old)
                if rel == RELS[0] and name == 'resources.assets.resS':
                    raw = alpha.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
                    assert now[:len(raw)] == raw
                    assert now[len(raw):] == old[len(raw):] == bytes(orig_bundle.files[name].bytes)[len(raw):]
                else:
                    assert now == old
            report['resources'].append({'path': rel, 'changed_objects': changed, 'unchanged_streams': len(streams) - (rel == RELS[0])})
            progress(f'成品ZIP独立回读：{rel}字段白名单、TTF/SDF、原生材质、纹理流和无关对象通过。')
        before = (WORK / 'baseline' / METADATA).read_bytes()
        final = archive.read(PREFIX + METADATA)
        a, b = (literals(before), literals(final))
        assert len(a) == len(b)
        assert b == [NATIVE.get(s, s) for s in a]
        masked = bytearray(final[:len(before)])
        tableoff, tablebytes = struct.unpack_from('<II', before, 8)
        masked[tableoff:tableoff + tablebytes] = before[tableoff:tableoff + tablebytes]
        masked[16:24] = before[16:24]
        assert masked == before
        for s, t in zip(a, b):
            if s != t:
                required.update(t)
        report['checks']['native_same_index_pool_and_unchanged_sections'] = True
        with TTFont(io.BytesIO(font_payload)) as font:
            cmap = font.getBestCmap()
        required = {c for c in required if ord(c) >= 32 and c not in '㌣㌫㍊'}
        mapped = {chr(r['m_Unicode']) for r in tables['characters']}
        assert not required - mapped, sorted(required - mapped)
        assert all((ord(c) in cmap for c in required))
        occupancy = np.zeros((4096, 8192), dtype=np.uint8)
        for row in tables['used']:
            x, y, w, h = (row[k] for k in ('m_X', 'm_Y', 'm_Width', 'm_Height'))
            assert x >= 0 and y >= 0 and (x + w <= 8192) and (y + h <= 4096)
            area = occupancy[y:y + h, x:x + w]
            assert not area.any()
            area[:] = 1
        report['checks']['all_visible_codepoints_in_dynamic_and_sdf'] = True
        report['checks']['padded_glyph_rectangles_nonoverlapping'] = True
        report['required_visible_characters'] = len(required)
        report['sdf_characters'] = len(mapped)
        report['stats'] = dict(stats)
        preview = UnityPy.load(str(WORK / 'preview/user_neo_zhisong_bold_20261206_v2/Bold32u/approval_sdf_sample.bundle'))
        preview_obj = next((o for o in preview.objects if o.type.name == 'MonoBehaviour' and 'm_CharacterTable' in o.read_typetree()))
        pt = preview_obj.read_typetree()
        pa = obj_find(preview, preview_obj.assets_file.name, pt['m_AtlasTextures'][0]['m_PathID']).read().image.convert('RGBA').getchannel('A')
        production = dict(pt)
        production['m_GlyphTable'] = tables['glyphs']
        production['m_CharacterTable'] = tables['characters']
        a = render_sdf(pt, pa, '春夏秋冬花月星空物語', 48)
        b = render_sdf(production, alpha, '春夏秋冬花月星空物語', 48)
        assert a.tobytes() == b.tobytes(), 'Approved preview baked glyph pixel mismatch'
        pc = {r['m_Unicode']: r['m_GlyphIndex'] for r in pt['m_CharacterTable']}
        pg = {r['m_Index']: r for r in pt['m_GlyphTable']}
        fc = {r['m_Unicode']: r['m_GlyphIndex'] for r in tables['characters']}
        fg = {r['m_Index']: r for r in tables['glyphs']}
        for ch in '春夏秋冬花月星空物語':
            assert pg[pc[ord(ch)]]['m_Metrics']['m_HorizontalAdvance'] == fg[fc[ord(ch)]]['m_Metrics']['m_HorizontalAdvance']
        report['checks']['approved_ten_glyphs_pixels_and_advances'] = True
        report['checks']['approved_font_bindings_and_external_tables'] = True
    report['checks']['all_resources_read_back'] = True
    report['package_bytes'] = package.stat().st_size
    with package.open('rb') as source:
        report['package_sha256'] = hashlib.file_digest(source, 'sha256').hexdigest()
    (WORK / 'reports/final_package_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('resources', 'layout_exceptions')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main(Path(sys.argv[1]))
