"""Rebuild only frozen voice-routing CMsg fields and four nameplate literals."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import defaultdict
import copy
import json
from pathlib import Path
import struct
import sys
import zipfile
from audit_voice_route_revision_20261205 import progress, dump, digest, load_script
from audit_addressables_crc_v2 import find_bundle_records
from build_addressables_catalog_v2 import bundle_fingerprint, verify_catalog_bytes
from build_nameplate_romfs_only_2026_12_03 import replace_existing_literal_ids
from redirect_static_native_literals import literals
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'nameplate_voice_revision_20261205'
STAGE = WORK / 'candidate_v0.3.10'
OLD = ROOT / 'hardware_startup_audit_2026-12-05/payload'

def object_bytes(environment):
    return {(str(obj.assets_file.name), obj.path_id, obj.type.name): obj.get_raw_data() for obj in environment.objects}

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    assert json.loads((WORK / 'voice_cpu_probe.json').read_text('utf-8'))['status'] == 'PASS'
    assert not STAGE.exists(), 'Candidate already exists; inspect it rather than overwrite.'
    plan = json.loads((WORK / 'voice_route_frozen_plan.json').read_text('utf-8'))
    by_bundle = defaultdict(list)
    for row in plan['records']:
        by_bundle[row['bundle']].append(row)
    STAGE.mkdir()
    changed_bundles, counts = ([], 0)
    for info in plan['bundles']:
        rows = by_bundle[info['path']]
        if not rows:
            continue
        baseline_bytes = Path(info['baseline_path']).read_bytes()
        assert digest(baseline_bytes) == info['baseline_sha256']
        env, mono, tree = load_script(baseline_bytes)
        before_objects = object_bytes(env)
        expected = copy.deepcopy(tree)
        refs = {item['rid']: item for item in expected['references']['RefIds']}
        for row in rows:
            command = refs[row['rid']]
            assert command['type']['class'] == 'CMsg'
            assert command['data']['Text']['value'] == row['baseline']
            assert command['data']['playbackSpot'] == row['spot']
            command['data']['Text']['value'] = row['candidate']
        mono.save_typetree(expected)
        candidate = env.file.save(packer='original')
        reopened, reopened_mono, readback = load_script(candidate)
        assert readback == expected
        after_objects = object_bytes(reopened)
        assert before_objects.keys() == after_objects.keys()
        changed_objects = [key for key in before_objects if before_objects[key] != after_objects[key]]
        assert len(changed_objects) == 1 and changed_objects[0][1] == mono.path_id
        check = copy.deepcopy(readback)
        check_refs = {item['rid']: item for item in check['references']['RefIds']}
        for row in rows:
            check_refs[row['rid']]['data']['Text']['value'] = row['baseline']
        assert check == tree
        target = STAGE / 'romfs' / info['romfs_path']
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(candidate)
        assert target.read_bytes() == candidate
        counts += len(rows)
        changed_bundles.append({'path': info['romfs_path'], 'cmsg': len(rows), 'old_sha256': digest(baseline_bytes), 'sha256': digest(candidate), 'bytes': len(candidate), 'one_object_only': True})
        if len(changed_bundles) % 5 == 0:
            progress(f'已重建并回读{len(changed_bundles)}/39个剧本包，{counts}条对白编号已恢复；其他对象保持一致。')
    assert counts == 33776 and len(changed_bundles) == 39
    relative = 'Data/Managed/Metadata/global-metadata.dat'
    old_meta = (OLD / relative).read_bytes()
    source_literals = literals(old_meta)
    replacements = {}
    for active, copy_id in [(97425, 101775), (97429, 101767)]:
        assert source_literals[active].startswith('幼年')
        assert source_literals[active] == source_literals[copy_id]
        replacements[active] = '小' + source_literals[active][2:]
        replacements[copy_id] = replacements[active]
    new_meta, meta_report = replace_existing_literal_ids(old_meta, replacements)
    meta_literals = literals(new_meta)
    changed_ids = [index for index, (a, b) in enumerate(zip(source_literals, meta_literals)) if a != b]
    assert set(changed_ids) == set(replacements)
    for index in (89861, 90933, 96202, 97169, 98247, 98533):
        assert meta_literals[index] == source_literals[index]
    target = STAGE / 'romfs' / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(new_meta)
    meta_report.update({'active_ids': [97425, 97429], 'dedicated_legacy_copy_ids': [101775, 101767], 'changed_ids': changed_ids, 'before': {str(i): source_literals[i] for i in changed_ids}, 'after': replacements, 'narrative_literals_preserved': True, 'old_sha256': digest(old_meta), 'sha256': digest(new_meta)})
    dump(WORK / 'nameplate_small_revision.json', meta_report)
    catalog_relative = 'Data/StreamingAssets/aa/catalog.bin'
    original_catalog = (OLD / catalog_relative).read_bytes()
    catalog = bytearray(original_catalog)
    writable, catalog_records = (set(), [])
    for bundle in changed_bundles:
        name = Path(bundle['path']).name
        records = find_bundle_records(original_catalog, name)
        assert records
        before = bundle_fingerprint(OLD / bundle['path'])
        after = bundle_fingerprint(STAGE / 'romfs' / bundle['path'])
        for record in records:
            assert record['catalog_crc32'] == before['payload_crc32']
            assert record['catalog_bundle_size'] == before['file_size']
            crc_offset, size_offset = (record['crc_field_offset'], record['bundle_size_field_offset'])
            assert crc_offset + 4 == size_offset
            struct.pack_into('<II', catalog, crc_offset, after['payload_crc32'], after['file_size'])
            writable.update(range(crc_offset, crc_offset + 8))
        catalog_records.append({'path': bundle['path'], 'fingerprint': after, 'records': records})
    verify_catalog_bytes(original_catalog, bytes(catalog), writable)
    from build_switch_release_v8_final import unity_hash
    assert unity_hash(original_catalog).hex().encode('ascii') == (OLD / 'Data/StreamingAssets/aa/catalog.hash').read_bytes()
    target = STAGE / 'romfs' / catalog_relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(catalog)
    target.with_name('catalog.hash').write_bytes(unity_hash(bytes(catalog)).hex().encode('ascii'))
    for entry in catalog_records:
        for record in find_bundle_records(bytes(catalog), Path(entry['path']).name):
            assert record['catalog_crc32'] == entry['fingerprint']['payload_crc32']
            assert record['catalog_bundle_size'] == entry['fingerprint']['file_size']
    dump(WORK / 'voice_resource_build.json', {'status': 'PASS', 'changed_cmsg': counts, 'story_bundles': changed_bundles, 'changed_metadata_literal_ids': changed_ids, 'catalog_only_story_crc_size_changed': True, 'catalog_sha256': digest(catalog), 'catalog_records': catalog_records, 'runtime_tested': False})
    progress('39个剧本包、四条名札文字、catalog CRC/大小与Hash128均已重建并回读；音频资源和目录中的语音条目未改动。')
if __name__ == '__main__':
    main()
