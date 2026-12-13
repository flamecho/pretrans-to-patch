"""Independent readback of staged/final runtime resources against exact originals."""
from pathlib import Path, PurePosixPath
from datetime import datetime, timezone, timedelta
import collections
import csv
import gc
import hashlib
import io
import json
import re
import struct
import sys
import zipfile
import UnityPy
from fontTools.ttLib import TTFont
from audit_surfaces import metadata_literals, dump, flow, progress
from csr_native import WORK, parse, rewrite
from build_revision import STAGE, ZIP, BASE, TITLE, VERSION, sha, write

def load(name):
    return json.loads((WORK / name).read_text(encoding='utf-8'))

def verify(read_member, members):
    prefix = f'atmosphere/contents/{TITLE}/romfs/'
    manifest = json.loads(read_member('patch-manifest.json').decode('utf-8'))
    assert manifest['proofreading'] == load('translation_proofreading.json')
    for filename, digest in load('frozen_text_hashes.json').items():
        assert sha((WORK / filename).read_bytes()) == digest
    expected_runtime = set()
    proof = {'runtime_tested': False, 'title_id': TITLE, 'patch_version': VERSION, 'checks': {}, 'bundles': {}}
    frozen = {(r['file'], r['index']): r for r in load('frozen_story.json')}
    layout = {(r['file'], r['index']): r for r in load('story_layout.json')}
    texts = 0
    labels_count = 0
    all_visible = []
    packaged_story = []
    for path in sorted((BASE / 'Data/StreamingAssets/csr').glob('*.CSR')):
        member = prefix + path.relative_to(BASE).as_posix()
        src = path.read_bytes()
        entry = next((x for x in manifest['csr'] if x['file'] == path.name))
        if entry['changed']:
            expected_runtime.add(member)
            target = read_member(member)
        else:
            assert member not in members
            target = src
        a, labels = parse(src)
        b, new_labels = parse(target)
        assert len(a) == len(b) and set(labels) == set(new_labels)
        assert len(flow(a)[0]) == len(flow(b)[0])
        assert sha(target) == entry['target_sha256']
        restore = {}
        for old, new in zip(a, b):
            assert old['op'] == new['op']
            if 'text' in old:
                key = (path.name, old['index'])
                decision = layout[key]
                assert new['text'] == decision['payload']
                assert new['text'].replace('\x01', '') == frozen[key]['target']
                assert all((ord(c) >= 32 or c == '\x01' for c in new['text']))
                assert new.get('target') == old.get('target') and new.get('flag') == old.get('flag')
                assert decision['max_width'] <= (660 if old['op'][0] == 4 else 850)
                assert len(decision['lines']) <= (14 if frozen[key]['name_id'] == 98 else 2 if old['op'][0] == 4 else 3)
                assert all((not ln or ln[0] not in '，。！？、；：」』）】》〉〕”’)]}!?,.;:%％' for ln in decision['lines'][1:]))
                restore[new['index']] = old['text']
                texts += 1
                all_visible.append(frozen[key]['target'])
                packaged_story.append((key, new['text'], frozen[key]['name_id'], old['op']))
            else:
                assert old['raw'] == new['raw']
        assert rewrite(target, restore) == src, 'Inverse must recover all original source bytes and label offsets'
        labels_count += len(labels)
    assert texts == 9806
    proof['checks']['scenario'] = {'records': texts, 'files': 25, 'labels': labels_count, 'all_original_bytes_recovered_by_inverse': True, 'frozen_chinese_body_unchanged': True, 'nontext_commands_identical': True, 'branch_and_choice_targets_valid': True}
    for filename, rows in load('frozen_tables.json').items():
        path = BASE / 'Data/StreamingAssets' / filename
        member = prefix + path.relative_to(BASE).as_posix()
        expected_runtime.add(member)
        original = list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8-sig'))))
        changed = list(csv.DictReader(io.StringIO(read_member(member).decode('utf-8-sig'))))
        assert len(original) == len(changed) == len(rows)
        for before, after, d in zip(original, changed, rows):
            assert before['Jp'] == d['source'] and after['Jp'] == d['target']
            assert sorted(re.findall('\\{\\d+\\}', before['Jp'])) == sorted(re.findall('\\{\\d+\\}', after['Jp']))
            restored = dict(after)
            restored['Jp'] = before['Jp']
            assert restored == before
            all_visible.append(after['Jp'].replace('\\n', ''))
    proof['checks']['tables'] = {k: len(v) for k, v in load('frozen_tables.json').items()}
    ui = load('frozen_ui.json')
    approved = load('font_approval.json')['font_sha256']
    font_count = 0
    ui_count = 0
    for name, record in manifest['bundles'].items():
        path = BASE / 'Data/StreamingAssets/prefab' / name
        member = prefix + path.relative_to(BASE).as_posix()
        expected_runtime.add(member)
        original = UnityPy.load(str(path))
        candidate = UnityPy.load(read_member(member))

        def objects(env):
            result = {}
            for o in env.objects:
                key = (o.assets_file.name, o.path_id)
                assert key not in result
                result[key] = o
            return result
        a = objects(original)
        b = objects(candidate)
        assert a.keys() == b.keys(), name
        expected_fonts = {(f['serialized_file'], f['path_id']): f for f in record['fonts']}
        expected_ui = {(r['serialized_file'], r['path_id']): r for r in ui if Path(r['file']).name == name}
        details = []
        for key, before in a.items():
            after = b[key]
            assert before.type == after.type
            if key in expected_fonts:
                old_tree = before.read_typetree()
                new_tree = after.read_typetree()
                expected = expected_fonts[key]
                raw = bytes(new_tree.pop('m_FontData'))
                old_tree.pop('m_FontData')
                assert sha(raw) == approved[expected['weight']] == expected['approved_font_sha256']
                assert old_tree == new_tree, 'Font metadata/settings changed'
                font_count += 1
                details.append({'path_id': key[1], 'weight': expected['weight'], 'sha256': sha(raw), 'other_font_fields_identical': True})
            elif key in expected_ui:
                old_tree = before.read_typetree()
                new_tree = after.read_typetree()
                d = expected_ui[key]
                assert old_tree['m_Text'] == d['source'] and new_tree['m_Text'] == d['target']
                new_tree['m_Text'] = old_tree['m_Text']
                assert new_tree == old_tree
                all_visible.append(d['target'])
                ui_count += 1
            else:
                assert before.get_raw_data() == after.get_raw_data(), (name, key, 'unrelated object changed')
        assert len(details) == 4, (name, len(details))
        proof['bundles'][name] = details
        print(f'独立回读通过: {name}', flush=True)
        del a, b, original, candidate
        gc.collect()
    assert font_count == 44 and ui_count == 39
    proof['checks']['fonts'] = {'objects': font_count, 'approved_bytes_identical': True, 'unrelated_font_fields_identical': True, 'unrelated_ui_object_bytes_identical': True, 'widget_font_sizes_spacing_overflow_effects_preserved': True}
    proof['checks']['prefab_visible_strings'] = ui_count
    path = BASE / 'Data/Managed/Metadata/global-metadata.dat'
    member = prefix + path.relative_to(BASE).as_posix()
    expected_runtime.add(member)
    raw = path.read_bytes()
    changed = read_member(member)
    old_literals = metadata_literals(raw)
    new_literals = metadata_literals(changed)
    edits = {r['index']: r for r in load('frozen_native.json')}
    assert len(old_literals) == len(new_literals)
    for a, b in zip(old_literals, new_literals):
        assert b['text'] == edits.get(a['index'], {'target': a['text']})['target']
    repaired = bytearray(changed[:len(raw)])
    repaired[16:24] = raw[16:24]
    table = struct.unpack_from('<I', raw, 8)[0]
    for idx, r in edits.items():
        assert old_literals[idx]['text'] == r['source']
        repaired[table + idx * 8:table + idx * 8 + 8] = raw[table + idx * 8:table + idx * 8 + 8]
        all_visible.append(r['target'])
    assert bytes(repaired) == raw
    proof['checks']['native_literals'] = {'updates': len(edits), 'record_count': len(old_literals), 'indices_preserved': True, 'unrelated_original_metadata_bytes_identical': True, 'no_executable_patch': True}
    required = {c for t in all_visible + ['「」（）\u3000'] for c in t if not c.isspace() and ord(c) >= 32}
    first_name = next(iter(manifest['bundles']))
    env = UnityPy.load(read_member(prefix + 'Data/StreamingAssets/prefab/' + first_name))
    coverage = {}
    measured_max = 0
    line_total = 0
    weights = {f['path_id']: f['weight'] for f in manifest['bundles'][first_name]['fonts']}
    for obj in env.objects:
        if obj.type.name != 'Font':
            continue
        raw = bytes(obj.read_typetree()['m_FontData'])
        font = TTFont(io.BytesIO(raw))
        cmap = font.getBestCmap()
        missing = sorted((c for c in required if ord(c) not in cmap or cmap[ord(c)] == '.notdef'))
        assert not missing, (obj.path_id, missing)
        coverage[weights[obj.path_id]] = {'required_characters': len(required), 'missing': missing, 'font_sha256': sha(raw)}
        if weights[obj.path_id] == 'Regular':
            em = font['head'].unitsPerEm
            metrics = font['hmtx'].metrics
            for key, payload, name_id, op in packaged_story:
                lines = payload.split('\x01')
                size = 30 if op[0] == 4 else 32
                limit = 660 if op[0] == 4 else 850
                quoted = name_id not in (None, 0, 97, 98)
                left, right = ('（', '）') if op == (6, 3) else ('「', '」')
                widths = []
                for number, line in enumerate(lines):
                    rendered = (left if quoted and number == 0 else '') + line + (right if quoted and number == len(lines) - 1 else '')
                    advance = sum((round(metrics[cmap[ord(c)]][0] * size / em) for c in rendered))
                    assert advance <= limit, (key, number, advance, limit)
                    widths.append(advance)
                assert widths == layout[key]['line_widths'], (key, widths, layout[key]['line_widths'])
                measured_max = max(measured_max, max(widths))
                line_total += len(lines)
    assert set(coverage) == set(approved)
    proof['checks']['glyph_coverage'] = coverage
    proof['checks']['packaged_font_width_readback'] = {'records': len(packaged_story), 'lines': line_total, 'max_advance': measured_max, 'measured_from_actual_embedded_Regular_font': True, 'native_outer_quotes_included': True}
    runtime = {m for m in members if m.startswith('atmosphere/') and (not m.endswith('/'))}
    assert runtime == expected_runtime, (runtime - expected_runtime, expected_runtime - runtime)
    assert not any((m.lower().endswith(('.nsp', '.nca', '.keys', '.exe')) for m in members))
    proof['checks']['runtime_payload_files'] = len(runtime)
    proof['checks']['layout'] = load('layout_summary.json')
    proof['checks']['proofreading'] = {'traditional_residual_records': 6, 'quotation_records': 1, 'exact_final_frozen_hashes_verified': True}
    proof['pass'] = True
    return proof

def package():
    proof = verify(lambda name: (STAGE / name).read_bytes(), {p.relative_to(STAGE).as_posix() for p in STAGE.rglob('*') if p.is_file()})
    write('verification.json', (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    paths = sorted((p for p in STAGE.rglob('*') if p.is_file() and p.name != 'SHA256SUMS.txt'))
    sums = ''.join((f'{sha(p.read_bytes())}  {p.relative_to(STAGE).as_posix()}\n' for p in paths))
    write('SHA256SUMS.txt', sums.encode('utf-8'))
    ZIP.parent.mkdir(parents=True, exist_ok=True)
    assert not ZIP.exists()
    with zipfile.ZipFile(ZIP, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
        for path in sorted(STAGE.rglob('*')):
            if path.is_file():
                z.write(path, path.relative_to(STAGE).as_posix())
    progress('版本包已写入指定NS成品目录，开始对最终ZIP独立回读；尚未报告完成。保留旧版及工作目录，runtime_tested:false。')
    return proof

def final_zip():
    with zipfile.ZipFile(ZIP) as z:
        members = z.namelist()
        assert len(members) == len(set(members))
        for m in members:
            assert '\\' not in m and (not PurePosixPath(m).is_absolute()) and ('..' not in PurePosixPath(m).parts)
        assert z.testzip() is None
        hashes = {}
        for line in z.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, name = line.split('  ', 1)
            assert name not in hashes
            hashes[name] = digest
        assert set(hashes) == set(members) - {'SHA256SUMS.txt'}
        for name, digest in hashes.items():
            assert sha(z.read(name)) == digest, name
        proof = verify(z.read, set(members))
    identity = load('source_identity.json')
    protected = {}
    for key in ('source', 'donor', 'previous_patch'):
        path = Path(identity[key]['path'])
        actual = hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()
        assert actual == identity[key]['sha256']
        protected[key] = {'path': str(path), 'sha256': actual, 'unchanged': True}
    for entry in load('extracted_members.json'):
        path = BASE / entry['path']
        assert sha(path.read_bytes()) == entry['sha256']
    proof.update({'archive': str(ZIP), 'archive_bytes': ZIP.stat().st_size, 'archive_sha256': hashlib.file_digest(ZIP.open('rb'), 'sha256').hexdigest(), 'zip_crc_paths_duplicates_and_all_member_hashes_pass': True, 'protected_inputs': protected, 'source_extracted_members_unchanged': 63, 'verified_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')})
    dump('final_zip_verification.json', proof)
    print(json.dumps({k: proof[k] for k in ('pass', 'archive', 'archive_bytes', 'archive_sha256', 'runtime_tested')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'zip':
        final_zip()
    else:
        package()
