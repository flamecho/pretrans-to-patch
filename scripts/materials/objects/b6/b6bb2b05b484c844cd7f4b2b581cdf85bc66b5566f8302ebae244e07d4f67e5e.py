"""Independent final ZIP checks for the catalog/name/system repair candidate."""
from pathlib import Path
from collections import Counter
import argparse
import base64
import copy
import hashlib
import json
import re
import struct
import zipfile
import UnityPy
from unity_addressables_catalog import bundle_crc, extra_records
from verify_volonte_patch import objects, script_check, font_check, split_managed, clean, sha
from volonte_ui import NAMES, UI, DEFAULT_TARGET, serialized_string

def verify(work, patch):
    manifest = json.loads((work / 'source_manifest.json').read_text('utf-8'))
    resources = work / 'resources'
    prefix = 'atmosphere/contents/' + manifest['application_id'] + '/romfs/'
    stats = Counter()
    all_chars = set()
    font_payload = []
    with zipfile.ZipFile(patch) as z:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        report = json.loads(z.read('校验报告.json'))
        assert report['patch_version'] in ('0.5.0', '0.5.1', '0.6.0', '0.6.1') and (not report['runtime_tested'])
        payload = {n[len(prefix):]: z.read(n) for n in z.namelist() if n.startswith(prefix)}
        assert len(payload) == 6
        sums = {n: s for s, n in (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert sums == {prefix + n: sha(b) for n, b in payload.items()}
        for row in manifest['resources']:
            assert sha((resources / row['name']).read_bytes()) == row['sha256']
        for name, data in payload.items():
            if name.endswith('catalog.json'):
                continue
            old = objects(UnityPy.load(str(resources / name)), name.endswith('resources.assets'))
            new = objects(UnityPy.load(data), name.endswith('resources.assets'))
            assert set(old) == set(new)
            if 'naninovel-scripts_' in name:
                counts, chars = script_check(old, new)
                stats.update(counts)
                all_chars.update(chars)
            elif name.endswith('resources.assets'):
                changed = {k for k in old if old[k].get_raw_data() != new[k].get_raw_data()}
                expected_names = {'CharacterNames', 'DefaultUI', 'Tips', 'Script'}
                seen = set()
                for k in changed:
                    a, b = (old[k], new[k])
                    if a.type.name == 'MonoBehaviour':
                        assert k[1] == 399 and b'CharactersConfiguration' in a.get_raw_data()[:80]
                        source = a.get_raw_data()
                        target = b.get_raw_data()
                        cursor = 0
                        out = []
                        changes = 0
                        names = next((o.read_typetree()['m_Script'] for o in old.values() if o.type.name == 'TextAsset' and o.path_id == 134))
                        mapping = {s.strip(): NAMES[key] for key, s in (line.split(':', 1) for line in names.splitlines())}
                        edits = []
                        for s, t in mapping.items():
                            if s == t or s == '{g_name}':
                                continue
                            left = serialized_string(s)
                            right = serialized_string(t)
                            for m in re.finditer(re.escape(left), source):
                                edits.append((m.start(), left, right))
                        for pos, left, right in sorted(edits):
                            assert pos >= cursor
                            out.extend((source[cursor:pos], right))
                            cursor = pos + len(left)
                            changes += 1
                        out.append(source[cursor:])
                        assert b''.join(out) == target
                        stats['fallback_names'] = changes
                        continue
                    assert a.type.name == b.type.name == 'TextAsset'
                    at, bt = (a.read_typetree(), b.read_typetree())
                    name = at['m_Name']
                    assert name in expected_names
                    source = at.pop('m_Script')
                    target = bt.pop('m_Script')
                    assert at == bt
                    if isinstance(source, bytes):
                        source = source.decode('utf-8')
                    if isinstance(target, bytes):
                        target = target.decode('utf-8')
                    orig, mod = (split_managed(source), split_managed(target))
                    assert list(orig) == list(mod)
                    assert re.findall('\\r?\\n', source) == re.findall('\\r?\\n', target)
                    if name == 'CharacterNames':
                        assert mod == NAMES
                        stats['nameplates'] = len(mod)
                    elif name == 'DefaultUI':
                        audit = {r['key']: r['translation'] for r in report['ui_and_name_translations'] if r.get('asset') == 'DefaultUI'}
                        assert mod == audit and set(mod) == set(UI)
                        stats['system_ui'] = len(mod)
                    elif name == 'Script':
                        assert mod['t_name'] == DEFAULT_TARGET
                        stats['default_names'] = 1
                        assert sum((orig[k] != mod[k] for k in orig)) == 58
                    elif name == 'Tips':
                        assert len(mod) == 47 and all((len(v.split(' | ')) == 3 for v in mod.values()))
                        stats['glossary'] = 47
                    seen.add(name)
                    all_chars.update((c for v in mod.values() for c in clean(v) if ord(c) >= 32))
                assert seen == expected_names
            else:
                edits = {}
                tmp_audit = {r['object']: r for r in report.get('tmp_consumer_repair', []) if r['file'] == name}
                new_fonts = [o for o in new.values() if o.type.name == 'MonoBehaviour' and o.path_id == next((r['fields']['m_fontAsset']['target']['m_PathID'] for r in tmp_audit.values() if 'm_fontAsset' in r['fields']), 0)]
                for k, a in old.items():
                    b = new[k]
                    if a.type.name != 'MonoBehaviour' or a.get_raw_data() == b.get_raw_data():
                        continue
                    try:
                        at, bt = (a.read_typetree(), b.read_typetree())
                    except Exception:
                        continue
                    if 'm_text' not in at:
                        continue
                    source, target = (at['m_text'], bt['m_text'])
                    allowed_fields = set()
                    if source != target:
                        allowed = [r for r in report['ui_and_name_translations'] if r.get('object') == a.path_id and r['source'] == source and (r['translation'] == target)]
                        assert allowed, (name, k, source, target)
                        bt['m_text'] = source
                        allowed_fields.add('m_text')
                        stats['static_ui_texts'] += 1
                    consumer = tmp_audit.get(a.path_id)
                    if consumer:
                        for field, values in consumer['fields'].items():
                            assert field in ('m_fontAsset', 'm_sharedMaterial', 'm_fontSize', 'm_fontSizeBase')
                            assert at[field] == values['source'] and bt[field] == values['target']
                            if field == 'm_fontAsset':
                                font_key = (b.assets_file.name, bt[field]['m_PathID'])
                                font_tree = new[font_key].read_typetree()
                                assert font_tree['m_Name'] == 'Volonte WenKai SDF'
                            if field in ('m_fontSize', 'm_fontSizeBase'):
                                expected_size = 72 if report['patch_version'] == '0.6.1' else 48
                                assert a.path_id in (-6498413229978309178, -6133769363328790633) and at[field] == 40 and (bt[field] == expected_size)
                            bt[field] = at[field]
                            allowed_fields.add(field)
                        stats['tmp_consumers'] += 1
                        if consumer['body_role']:
                            assert bt['m_enableWordWrapping'] == 1 and bt['m_overflowMode'] == 5 and (bt['m_enableAutoSizing'] == 0)
                            stats['enlarged_body_printers'] += 1
                    assert at == bt, (name, k, allowed_fields)
                    all_chars.update((c for c in clean(target) if ord(c) >= 32))
                    edits[k] = allowed_fields
                font_payload.append((old, new, edits))
                stats['static_ui'] += len(edits)
        assert stats['nameplates'] == 57 and stats['system_ui'] == 80 and (stats['static_ui_texts'] == 77)
        if report['patch_version'] in ('0.5.1', '0.6.0', '0.6.1'):
            assert stats['localized_default_voice_conditions'] == 116
        if report['patch_version'] in ('0.6.0', '0.6.1'):
            assert stats['enlarged_body_printers'] == 2 and stats['tmp_consumers'] == len(report['tmp_consumer_repair'])
        if report['patch_version'] == '0.6.1':
            request = report['dialogue_size_request']
            assert request['previous_font_size'] == 48 and request['multiplier'] == 1.5 and (request['font_size'] == request['previous_font_size'] * request['multiplier'] == 72)
        for old, new, edits in font_payload:
            result = font_check(old, new, all_chars, tuple(report['atlas']), edits)
            stats['font_glyph_checks'] += result['glyphs']
        catalog = json.loads(payload['Data/StreamingAssets/aa/catalog.json'])
        options = {r['value']['m_Hash']: r['value'] for r in extra_records(base64.b64decode(catalog['m_ExtraDataString']))}
        records = {r['offset'] for r in extra_records(base64.b64decode(catalog['m_ExtraDataString']))}
        entry = base64.b64decode(catalog['m_EntryDataString'])
        count = struct.unpack_from('<I', entry)[0]
        assert len(entry) == 4 + count * 28
        for i in range(count):
            off = struct.unpack_from('<i', entry, 4 + 28 * i + 16)[0]
            assert off < 0 or off in records
        for proof in report['addressables_catalog_repair']:
            name = proof['path']
            key = Path(name).stem.rsplit('_', 1)[-1]
            o = options[key]
            assert o['m_Crc'] == bundle_crc(payload[name]) == proof['output_crc32']
            assert o['m_BundleSize'] == len(payload[name]) == proof['output_size']
            stats['catalog_bundle_crc_checks'] += 1
    result = {'checks': dict(stats), 'sha256': sha(patch.read_bytes()), 'bytes': patch.stat().st_size, 'runtime_tested': False}
    (work / ('repair_v' + report['patch_version'].replace('.', '') + '_verification.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('work', type=Path)
    p.add_argument('patch', type=Path)
    a = p.parse_args()
    verify(a.work, a.patch)
