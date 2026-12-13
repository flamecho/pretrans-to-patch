from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import gc
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import struct
import time
import zipfile
import numpy as np
import spookyhash
import UnityPy
import build_addressables_catalog_v2 as catalog
import build_font_geometry_v0_3_7 as geometry
from build_font_replacements import SDF_TYPE_GUID, read_tree_node, save_container
import prepare_wraps_v0_3_8 as layout
import reflow_soft_wrap_v0_3_6 as wrap
ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'
DATE = '2026-12-05'
VERSION = '0.3.8'
BASE_REPORT = REPORTS / 'complete_release_2026-12-04_v0.3.7.json'
BASE_STAGE = ROOT / 'stage_font_geometry_2026-12-04_v0.3.7_from_v0.3.6_116_retry3'
BASE_PAYLOAD = BASE_STAGE / 'payload'
STAGE = ROOT / 'stage_complete_eden_2026-12-05_v0.3.8_from_v0.3.7'
PAYLOAD = STAGE / 'payload'
DOCUMENTS = STAGE / 'documents'
PACKAGE = Path(_ptp_config.value('input_cc2697d2ad')) / f'sins_of_KALEIDO_简体中文补丁_v{VERSION}_{DATE}_完整Eden版.zip'
FONT_AUDIT = REPORTS / f'punctuation_metrics_audit_{DATE}_v{VERSION}.json'
PLAN = REPORTS / f'soft_wrap_final_plan_{DATE}_v{VERSION}.json'
RELEASE = REPORTS / f'complete_release_{DATE}_v{VERSION}.json'
PROGRESS = Path(_ptp_config.value('input_e6490c7d76'))
CENTRE_SAMPLE = '我的命运也许会被改变诶真拿你没办法天地中文'
PUNCTUATION = (183, 12539, 12290, 8212)
LAST_LOG = 0.0

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))

def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def file_sha(path: Path) -> str:
    return geometry.file_sha(path)

def progress(message: str, force: bool=False) -> None:
    global LAST_LOG
    print(message, flush=True)
    if force or time.monotonic() - LAST_LOG > 120:
        stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
        with PROGRESS.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp}《sins of KALEIDO》v0.3.8：{message}\n')
        LAST_LOG = time.monotonic()

def baseline() -> dict:
    report = read_json(BASE_REPORT)
    if report.get('status') != 'PASS' or report.get('runtime_tested') is not False:
        raise ValueError('Unexpected v0.3.7 baseline report')
    return report

def prepare() -> None:
    if STAGE.exists() or PACKAGE.exists():
        raise FileExistsError('Candidate directory or package already exists')
    report = baseline()
    archive_path = Path(report['package'])
    if file_sha(archive_path) != report['sha256']:
        raise ValueError('Baseline ZIP hash differs from release report')
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError('Baseline ZIP integrity failure')
        manifest = json.loads(archive.read('patch_manifest.json'))
        expected = {r['path']: r for r in manifest['payloads']}
        if len(expected) != 90:
            raise ValueError('Expected 90 runtime payloads')
        for name in names:
            member = PurePosixPath(name)
            if member.is_absolute() or '..' in member.parts or '\\' in name:
                raise ValueError(f'Unsafe archive path: {name}')
            if name.endswith('/'):
                continue
            data = archive.read(name)
            runtime = name.startswith(('romfs/', 'exefs/'))
            if runtime:
                entry = expected.get(name)
                if not entry or len(data) != entry['size'] or sha(data) != entry['sha256']:
                    raise ValueError(f'Baseline payload mismatch: {name}')
                source = BASE_PAYLOAD / name
                if not source.is_file() or file_sha(source) != entry['sha256']:
                    raise ValueError(f'Baseline working copy drift: {name}')
            elif len(member.parts) != 1:
                raise ValueError(f'Unexpected documentation path: {name}')
            target = (PAYLOAD if runtime else DOCUMENTS) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    write_json(STAGE / 'baseline_verified.json', {'package': str(archive_path), 'sha256': report['sha256'], 'manifest': expected, 'runtime_tested': False})
    progress('v0.3.7 ZIP及90个原始载荷哈希已核对，新候选目录已建立。', True)

def atlas_measurements(env, obj, tree: dict):
    chars = {int(c['m_Unicode']): int(c['m_GlyphIndex']) for c in tree['m_CharacterTable']}
    glyphs = {int(g['m_Index']): g for g in tree['m_GlyphTable']}
    ordinals = geometry.file_ordinals(env)
    textures = {}
    external_environments = {}

    def measure(cp: int):
        glyph = glyphs[chars[cp]]
        page = int(glyph.get('m_AtlasIndex', 0))
        ref = tree['m_AtlasTextures'][page]
        atlas_id = int(ref['m_PathID'])
        if atlas_id not in textures:
            file_id = int(ref['m_FileID'])
            if file_id == 0:
                matches = [o for o in env.objects if o.assets_file is obj.assets_file and o.type.name == 'Texture2D' and (int(o.path_id) == atlas_id)]
            else:
                external_name = str(obj.assets_file.externals[file_id - 1].path).replace('\\', '/').rsplit('/', 1)[-1]
                matches = [o for o in env.objects if str(o.assets_file.name) == external_name and o.type.name == 'Texture2D' and (int(o.path_id) == atlas_id)]
                if not matches:
                    inventory = read_json(REPORTS / 'romfs_font_inventory_2026-11-30.json')
                    owners = {owner for font in inventory['tmp_font_asset_instances_list'] for atlas in font.get('atlas_refs', []) if atlas.get('external_cab') == external_name and atlas.get('owner_unique') for owner in atlas.get('owner_candidates', [])}
                    if len(owners) != 1:
                        raise ValueError(f'Unresolved external atlas owner: {external_name}')
                    member = 'romfs/' + next(iter(owners))
                    path = BASE_PAYLOAD / member
                    expected = read_json(STAGE / 'baseline_verified.json')['manifest'][member]
                    if file_sha(path) != expected['sha256']:
                        raise ValueError('External atlas owner hash differs from verified baseline')
                    if member not in external_environments:
                        external_environments[member] = UnityPy.load(str(path))
                    external_env = external_environments[member]
                    matches = [o for o in external_env.objects if str(o.assets_file.name) == external_name and o.type.name == 'Texture2D' and (int(o.path_id) == atlas_id)]
            if len(matches) != 1:
                raise ValueError(f"Atlas resolution failed for {tree['m_Name']}: {ref}")
            textures[atlas_id] = matches[0].read().image.convert('RGBA').getchannel('A')
        image = textures[atlas_id]
        rect = glyph['m_GlyphRect']
        x, y, width, height = (int(rect[k]) for k in ('m_X', 'm_Y', 'm_Width', 'm_Height'))
        if width < 1 or height < 1:
            raise ValueError(f'Empty measurement glyph U+{cp:04X}')
        crop = image.crop((x, image.height - y - height, x + width, image.height - y))
        yy, xx = np.where(np.asarray(crop) > 128)
        if len(xx) == 0:
            raise ValueError(f'Blank measurement glyph U+{cp:04X}')
        return {'fx': float((xx.mean() + 0.5) / width), 'fy': float((yy.mean() + 0.5) / height), 'ink_aspect': float((xx.max() - xx.min() + 1) / (yy.max() - yy.min() + 1)), 'rect_width': width, 'rect_height': height}
    centres = []
    for char in CENTRE_SAMPLE:
        if ord(char) not in chars:
            continue
        metric = glyphs[chars[ord(char)]]['m_Metrics']
        measured = measure(ord(char))
        centres.append(-float(metric['m_HorizontalBearingY']) + measured['fy'] * float(metric['m_Height']))
    if len(centres) < 8:
        raise ValueError('Insufficient Han glyphs for a common face baseline')
    centre = float(np.mean(centres))
    result = {cp: measure(cp) for cp in PUNCTUATION if cp in chars}
    return (chars, glyphs, centre, result)

def fonts() -> None:
    base = read_json(STAGE / 'baseline_verified.json')
    validation = read_json(DOCUMENTS / 'FONT-STATIC-VALIDATION.json')
    resources = [r['romfs_path'] for r in validation['stage_file_checks']]
    checkpoint = STAGE / 'punctuation_font_checkpoint.json'
    completed = read_json(checkpoint) if checkpoint.exists() else []
    done = {r['path']: r for r in completed}
    node = read_tree_node()
    for index, relative in enumerate(resources, 1):
        member = 'romfs/' + relative
        if member in done:
            if file_sha(PAYLOAD / member) != done[member]['candidate_sha256']:
                raise ValueError(f'Completed font resource changed: {member}')
            continue
        source = BASE_PAYLOAD / member
        if file_sha(source) != base['manifest'][member]['sha256']:
            raise ValueError(f'Baseline resource drift: {member}')
        env = UnityPy.load(str(source))
        original = geometry.stable_objects(env)
        before = {k: o.get_raw_data() for k, o in original.items()}
        streams = geometry.stream_hashes(env)
        ordinals = geometry.file_ordinals(env)
        edits = []
        empty = 0
        for obj in list(env.objects):
            if obj.type.name != 'MonoBehaviour' or getattr(obj.serialized_type, 'script_id', None) != SDF_TYPE_GUID:
                continue
            tree = obj.read_typetree(nodes=node)
            if not tree.get('m_GlyphTable'):
                empty += 1
                continue
            target = deepcopy(tree)
            chars, glyphs, han_centre, measures = atlas_measurements(env, obj, tree)
            targets = {int(g['m_Index']): g for g in target['m_GlyphTable']}
            glyph_edits = []
            seen = set()
            for cp in PUNCTUATION:
                if cp not in chars or chars[cp] in seen:
                    continue
                gi = chars[cp]
                seen.add(gi)
                old = glyphs[gi]['m_Metrics']
                metric = targets[gi]['m_Metrics']
                m = measures[cp]
                if cp == 12290:
                    width = float(old['m_Height']) * m['rect_width'] / m['rect_height'] / m['ink_aspect']
                    metric['m_Width'] = geometry.f32(width)
                    metric['m_HorizontalBearingX'] = geometry.f32(float(old['m_HorizontalBearingX']) + m['fx'] * (float(old['m_Width']) - width))
                else:
                    metric['m_HorizontalBearingX'] = geometry.f32(float(old['m_HorizontalAdvance']) / 2 - m['fx'] * float(old['m_Width']))
                    metric['m_HorizontalBearingY'] = geometry.f32(m['fy'] * float(old['m_Height']) - han_centre)
                if metric == old:
                    continue
                if metric['m_HorizontalAdvance'] != old['m_HorizontalAdvance']:
                    raise ValueError('Punctuation advance changed')
                glyph_edits.append({'codepoint': f'U+{cp:04X}', 'glyph_index': gi, 'before': old, 'after': deepcopy(metric), 'atlas_ink': m, 'target_han_ink_centre_y': han_centre})
            key = (ordinals[str(obj.assets_file.name)], int(obj.path_id), obj.type.name)
            raw = before[key]
            normalized = obj.save_typetree(tree, nodes=node)
            wanted = obj.save_typetree(target, nodes=node)
            if len(raw) != len(normalized) or len(raw) != len(wanted):
                raise ValueError('Font object size changed')
            offsets = sorted({i // 4 * 4 for i, (a, b) in enumerate(zip(normalized, wanted)) if a != b})
            allowed = Counter()
            for edit in glyph_edits:
                for field in geometry.GEOMETRY_FIELDS:
                    old, new = (edit['before'][field], edit['after'][field])
                    if old != new:
                        allowed[struct.pack('<f', old), struct.pack('<f', new)] += 1
            patched = bytearray(raw)
            raw_edits = []
            for offset in offsets:
                old, new = (normalized[offset:offset + 4], wanted[offset:offset + 4])
                if raw[offset:offset + 4] != old or allowed[old, new] < 1:
                    raise ValueError(f'Font field guard failed: {member}:{key}:{offset}')
                allowed[old, new] -= 1
                patched[offset:offset + 4] = new
                raw_edits.append({'offset': offset, 'before': old.hex(), 'after': new.hex()})
            if any(allowed.values()):
                raise ValueError('Metric edit coverage differs')
            obj.set_raw_data(bytes(patched))
            edits.append({'object_key': list(key), 'path_id': int(obj.path_id), 'name': tree.get('m_Name'), 'glyph_edits': glyph_edits, 'raw_field_edits': raw_edits})
        candidate = save_container(env, source) if edits else source.read_bytes()
        target_path = PAYLOAD / member
        target_path.write_bytes(candidate)
        check = UnityPy.load(str(target_path))
        verify_font_resource(member, check, before, streams, edits, node)
        record = {'path': member, 'source_sha256': file_sha(source), 'candidate_sha256': sha(candidate), 'font_faces': len(edits), 'empty_font_faces': empty, 'font_edits': edits, 'atlas_and_other_objects_unchanged': True}
        completed.append(record)
        write_json(checkpoint, completed)
        progress(f'字形度量回读 {index}/{len(resources)}，本资源已核对字体{len(edits)}套。')
        del env, check, original, before
        gc.collect()
    result = {'date': DATE, 'baseline_release': 'v0.3.7', 'runtime_tested': False, 'method': 'Original SDF alpha atlas pixels, common Han ink centroid per face, preserved horizontal advance; U+3002 aspect corrected without moving its ink centre.', 'resources': completed, 'font_faces_changed': sum((r['font_faces'] for r in completed)), 'empty_faces_unchanged': sum((r['empty_font_faces'] for r in completed)), 'glyph_records_changed': sum((len(f['glyph_edits']) for r in completed for f in r['font_edits'])), 'checks': {'raw_inverse_reconstruction': True, 'non_target_objects_unchanged': True, 'atlas_streams_unchanged': True, 'all_advances_unchanged': True, 'component_font_sizes_and_spacing_unchanged': True}}
    write_json(FONT_AUDIT, result)
    progress(f"标点修订完成：{result['font_faces_changed']}套非空TMP字库，{result['glyph_records_changed']}条标点字形度量，原图集与字形步进保留。", True)

def verify_font_resource(member, env, before, streams, edits, node) -> None:
    objects = geometry.stable_objects(env)
    if objects.keys() != before.keys() or geometry.stream_hashes(env) != streams:
        raise ValueError(f'Font object set or stream differs: {member}')
    by_key = {tuple(e['object_key']): e for e in edits}
    for key, obj in objects.items():
        raw = obj.get_raw_data()
        edit = by_key.get(key)
        if not edit:
            if raw != before[key]:
                raise ValueError(f'Non-target font object changed: {member}:{key}')
            continue
        restored = bytearray(raw)
        for change in edit['raw_field_edits']:
            offset = change['offset']
            if restored[offset:offset + 4] != bytes.fromhex(change['after']):
                raise ValueError('Font raw edit did not read back')
            restored[offset:offset + 4] = bytes.fromhex(change['before'])
        if bytes(restored) != before[key]:
            raise ValueError(f'Font raw inverse failed: {member}:{key}')
        tree = obj.read_typetree(nodes=node)
        glyphs = {int(g['m_Index']): g for g in tree['m_GlyphTable']}
        for row in edit['glyph_edits']:
            if glyphs[row['glyph_index']]['m_Metrics'] != row['after']:
                raise ValueError('Punctuation metrics do not match the audit')

def wraps() -> None:
    plan = read_json(PLAN)
    if plan['unresolved_or_skipped'] or plan['baseline_package_sha256'] != baseline()['sha256']:
        raise ValueError('Unresolved or stale soft-wrap plan')
    by_script = defaultdict(list)
    for row in plan['changed_records']:
        by_script[row['script']].append(row)
    files = []
    for record in plan['changed_script_files']:
        member, script = (record['path'], record['script'])
        if any((r['path'] == member and r['font_faces'] for r in read_json(FONT_AUDIT)['resources'])):
            raise ValueError('Story/font bundle overlap needs explicit merging')
        old = wrap.script_container(BASE_PAYLOAD / member)
        expected = deepcopy(old['tree'])
        refs, lines = wrap.tree_ref_map(expected)
        target = {**old, 'tree': expected, 'references': refs, 'lines': lines}
        for row in by_script[script]:
            command = wrap.command_at(target, int(row['line']), 'CMsg')
            parts = wrap.extract_body_parts(command['data']['Text']['value'])
            if parts[1] != row['baseline_break_text'] or parts[1].replace('\n', '') != row['break_text'].replace('\n', ''):
                raise ValueError(f"Stale or lossy wrap: {script}:{row['line']}")
            command['data']['Text']['value'] = ','.join([parts[0], row['break_text'], *parts[2:]])
        old['mono_object'].save_typetree(expected)
        candidate = old['bundle_file'].save(packer='original')
        (PAYLOAD / member).write_bytes(candidate)
        check = wrap.script_container(PAYLOAD / member)
        if check['tree'] != expected or old['payloads'].keys() != check['payloads'].keys():
            raise ValueError(f'Story tree readback failed: {script}')
        changed = {key for key, raw in old['payloads'].items() if raw != check['payloads'][key]}
        if changed != {(old['mono_object'].path_id, 'MonoBehaviour')}:
            raise ValueError(f'Unexpected story object changes: {script}')
        files.append({**record, 'source_sha256': sha(candidate), 'baseline_sha256': file_sha(BASE_PAYLOAD / member), 'other_objects_unchanged': True})
        progress(f"对白脚本回读 {script}：{record['changed_records']}条换行已写入，控制字段和其他对象一致。")
        del old, check
        gc.collect()
    plan['changed_script_files'] = files
    write_json(STAGE / 'soft_wrap_applied.json', plan)
    progress(f"{len(plan['changed_records'])}条对白软换行已写入并逐条回读。", True)

def update_catalog() -> dict:
    path = PAYLOAD / 'romfs/Data/StreamingAssets/aa/catalog.bin'
    original = (BASE_PAYLOAD / path.relative_to(PAYLOAD)).read_bytes()
    candidate, audit = catalog.build_candidate(original, BASE_PAYLOAD / 'romfs', [PAYLOAD / 'romfs'])
    if audit['unlisted_bundle_count'] or not audit['only_crc_size_fields_changed']:
        raise ValueError('Catalog scope check failed')
    path.write_bytes(candidate)
    path.with_name('catalog.hash').write_bytes(spookyhash.hash128(candidate).to_bytes(16, 'little').hex().encode('ascii'))
    verified = verify_catalog(PAYLOAD)
    result = {'audit': audit, 'bundle_files_verified': verified, 'runtime_tested': False}
    write_json(STAGE / 'catalog_audit.json', result)
    return result

def verify_catalog(payload: Path) -> int:
    path = payload / 'romfs/Data/StreamingAssets/aa/catalog.bin'
    data = path.read_bytes()
    expected_hash = spookyhash.hash128(data).to_bytes(16, 'little').hex().encode('ascii')
    if path.with_name('catalog.hash').read_bytes() != expected_hash:
        raise ValueError('Catalog hash mismatch')
    paths = sorted((payload / 'romfs').rglob('*.bundle'))
    if len(paths) != 71:
        raise ValueError(f'Expected 71 bundle files: {len(paths)}')
    for bundle in paths:
        fingerprint = catalog.bundle_fingerprint(bundle)
        records = catalog.find_bundle_records(data, bundle.name)
        if not records or any((r['catalog_crc32'] != fingerprint['payload_crc32'] or r['catalog_bundle_size'] != fingerprint['file_size'] for r in records)):
            raise ValueError(f'Catalog CRC/size mismatch: {bundle.name}')
    return len(paths)

def payload_entries() -> list[dict]:
    return [{'path': p.relative_to(PAYLOAD).as_posix(), 'size': p.stat().st_size, 'sha256': file_sha(p)} for folder in ('exefs', 'romfs') for p in sorted((PAYLOAD / folder).rglob('*')) if p.is_file()]

def documents(entries: list[dict], catalog_audit: dict) -> None:
    plan = read_json(STAGE / 'soft_wrap_applied.json')
    font_audit = read_json(FONT_AUDIT)
    old = read_json(DOCUMENTS / 'patch_manifest.json')
    limitations = [s for s in old.get('known_limitations', []) if 'Soft-wrap' not in s and 'Soft wraps' not in s]
    limitations.extend(['v0.3.8 punctuation and 45pt NORMAL layout were statically verified; no game or emulator was launched.', 'The source-identical long ellipsis at EV27_01:5320 remains unchanged and exceeds the ordinary three-row audit budget; its runtime behavior is unverified.', 'The 45pt horizontal audit uses the default dynamic given name. Longer custom names can consume more width; the original macro remains intact.'])
    old.update({'patch_version': VERSION, 'release_date': DATE, 'base_release': 'v0.3.7_20261204', 'built_from_release': 'v0.3.7_20261204', 'base_package_sha256': baseline()['sha256'], 'runtime_tested': False, 'payloads': entries, 'runtime_payload_count': len(entries), 'known_limitations': limitations, 'artifact': {'filename': PACKAGE.name, 'bytes': None, 'sha256': None, 'package_hash_recorded_in': str(RELEASE), 'runtime_tested': False}})
    old['translation_policy']['soft_wrap'] = 'v0.3.8 changes only LF soft breaks against v0.3.7. Flattened translations, macros, actor/key fields, choices, script commands and click/page boundaries are unchanged. The earlier approved ASCII-hyphen term spelling is preserved.'
    old['soft_wrap_checks'] = {'audit_document': 'SOFT-WRAP-AUDIT.json', 'normal_records_reviewed': plan['counts']['normal_CMsg_reviewed'], 'changed_CMsg': len(plan['changed_records']), 'font_size_for_horizontal_audit': 45, 'preserved_source_pause_exceptions': len(plan['preserved_exceptions']), 'runtime_tested': False}
    old['typography']['punctuation_revision'] = {'audit_document': 'PUNCTUATION-METRICS-AUDIT.json', 'font_faces': font_audit['font_faces_changed'], 'glyph_records': font_audit['glyph_records_changed'], 'all_advances_preserved': True, 'atlases_and_other_geometry_preserved': True}
    old['catalog_checks'].update({'catalog_records_verified': 71, 'catalog_hash_verified': True, 'v0.3.8_updated_bundles': catalog_audit['audit']['updated_bundle_count']})
    old['checks'].update({'v0.3.8_font_raw_inverse_reconstruction': True, 'v0.3.8_full_story_tree_readback': True, 'runtime_tested': False})
    write_json(DOCUMENTS / 'patch_manifest.json', old)
    historic = DOCUMENTS / 'SOFT-WRAP-AUDIT-v0.3.6-HISTORY.json'
    if not historic.exists():
        (DOCUMENTS / 'SOFT-WRAP-AUDIT.json').replace(historic)
    write_json(DOCUMENTS / 'SOFT-WRAP-AUDIT.json', plan)
    write_json(DOCUMENTS / 'PUNCTUATION-METRICS-AUDIT.json', font_audit)
    write_json(DOCUMENTS / 'CATALOG-v0.3.8-AUDIT.json', catalog_audit)
    write_json(DOCUMENTS / 'RUNTIME-VALIDATION.json', {'runtime_tested': False, 'date': DATE, 'status': 'Static-only revision; no game or emulator launched.', 'unverified': ['startup', 'nameplate and punctuation appearance', 'voice-settings labels', 'custom-name expansion', 'source extended ellipsis pause']})
    typography = read_json(DOCUMENTS / 'TYPOGRAPHY-AUDIT.json')
    typography['v0.3.8_punctuation_revision'] = old['typography']['punctuation_revision']
    typography['historical_geometry_audit'] = 'GLYPH-GEOMETRY-AUDIT.json documents v0.3.7 1.16x baseline; punctuation metrics are subsequently amended by PUNCTUATION-METRICS-AUDIT.json.'
    write_json(DOCUMENTS / 'TYPOGRAPHY-AUDIT.json', typography)
    (DOCUMENTS / 'SHA256SUMS.txt').write_text(''.join((f"{e['sha256']}  {e['path']}\n" for e in entries)), encoding='utf-8')
    (DOCUMENTS / 'README.txt').write_text(f"《sins of KALEIDO 塔巡りし因果の魔女》简体中文补丁 v{VERSION}\n日期：{DATE}{_ptp_config.value('text_data_ebb87a2408')}{len(plan['changed_records'])}{_ptp_config.value('text_data_02282c4920')}", encoding='utf-8')

def package() -> None:
    if PACKAGE.exists() or PACKAGE.with_suffix('.building').exists():
        raise FileExistsError(PACKAGE)
    audit = update_catalog()
    entries = payload_entries()
    expected = read_json(STAGE / 'baseline_verified.json')['manifest']
    if len(entries) != 90 or {e['path'] for e in entries} != set(expected):
        raise ValueError('Runtime file set differs from baseline')
    changed = {e['path'] for e in entries if e['sha256'] != expected[e['path']]['sha256']}
    font_changed = {r['path'] for r in read_json(FONT_AUDIT)['resources'] if r['candidate_sha256'] != r['source_sha256']}
    script_changed = {r['path'] for r in read_json(STAGE / 'soft_wrap_applied.json')['changed_script_files']}
    allowed = font_changed | script_changed | {'romfs/Data/StreamingAssets/aa/catalog.bin', 'romfs/Data/StreamingAssets/aa/catalog.hash'}
    if changed != allowed:
        raise ValueError(f'Unexpected changed payloads: {changed ^ allowed}')
    documents(entries, audit)
    building = PACKAGE.with_suffix('.building')
    progress('字体和对白候选均已回读；Catalog 71个资源包校验通过，开始生成完整ZIP。', True)
    with zipfile.ZipFile(building, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for entry in entries:
            archive.write(PAYLOAD / entry['path'], entry['path'])
        for path in sorted(DOCUMENTS.iterdir()):
            if path.is_file():
                archive.write(path, path.name)
    with zipfile.ZipFile(building) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError('ZIP CRC or duplicate member failure')
        for entry in entries:
            if sha(archive.read(entry['path'])) != entry['sha256']:
                raise ValueError('ZIP payload hash failure')
    building.replace(PACKAGE)
    result = {'package': str(PACKAGE), 'bytes': PACKAGE.stat().st_size, 'sha256': file_sha(PACKAGE), 'date': DATE, 'status': 'PACKAGED; independent readback pending', 'runtime_tested': False, 'base_release': 'v0.3.7_20261204', 'base_package_sha256': baseline()['sha256'], 'payload_root': str(PAYLOAD), 'documents_root': str(DOCUMENTS), 'runtime_payload_count': len(entries), 'documentation_count': len(list(DOCUMENTS.iterdir())), 'changed_payloads': sorted(changed), 'catalog': {'bundle_files_verified': 71}, 'soft_wrap_counts': read_json(STAGE / 'soft_wrap_applied.json')['counts']}
    write_json(RELEASE, result)
    progress(f"完整ZIP已生成，SHA-256 {result['sha256']}；继续对ZIP内资源独立解析。", True)

def verify() -> None:
    report = read_json(RELEASE)
    if file_sha(PACKAGE) != report['sha256']:
        raise ValueError('Release ZIP changed')
    readback = STAGE / 'zip_readback'
    with zipfile.ZipFile(PACKAGE) as archive:
        names = archive.namelist()
        if archive.testzip() is not None or len(names) != len(set(names)):
            raise ValueError('ZIP CRC or duplicate check failed')
        manifest = json.loads(archive.read('patch_manifest.json'))
        entries = {r['path']: r for r in manifest['payloads']}
        sums = dict(((line.split(None, 1)[1].strip(), line.split(None, 1)[0]) for line in archive.read('SHA256SUMS.txt').decode('utf-8').splitlines() if line.strip()))
        if len(entries) != 90 or set(entries) != set(sums) or set(entries) != {n for n in names if n.startswith(('romfs/', 'exefs/'))}:
            raise ValueError('ZIP manifest coverage failed')
        for name, entry in entries.items():
            data = archive.read(name)
            if sha(data) != entry['sha256'] or sums[name] != entry['sha256'] or len(data) != entry['size']:
                raise ValueError(f'ZIP SHA or size failure: {name}')
            output = readback / name
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(data)
    node = read_tree_node()
    font_audit = read_json(FONT_AUDIT)
    for index, record in enumerate(font_audit['resources'], 1):
        member = record['path']
        if file_sha(readback / member) != record['candidate_sha256']:
            raise ValueError('ZIP font differs from the metric audit')
        original = UnityPy.load(str(BASE_PAYLOAD / member))
        before = {k: o.get_raw_data() for k, o in geometry.stable_objects(original).items()}
        streams = geometry.stream_hashes(original)
        actual = UnityPy.load(str(readback / member))
        verify_font_resource(member, actual, before, streams, record['font_edits'], node)
        progress(f"ZIP字体独立回读 {index}/{len(font_audit['resources'])}。")
        del original, actual, before
        gc.collect()
    plan = read_json(STAGE / 'soft_wrap_applied.json')
    by_script = defaultdict(list)
    for row in plan['changed_records']:
        by_script[row['script']].append(row)
    metrics, _, profiles, components = layout.audited_profiles(readback)
    if components != plan['original_component_properties']:
        raise ValueError('Dialogue component font size/spacing/wrap/overflow changed')
    names_for_font = wrap.build_protected_names()
    script_count, row_count = (0, 0)
    for entry in read_json(wrap.UNPACK_SUMMARY)['script_bundles']:
        member = 'romfs/' + entry['romfs_path']
        if not (readback / member).is_file():
            continue
        original = wrap.script_container(BASE_PAYLOAD / member)
        actual = wrap.script_container(readback / member)
        expected = deepcopy(original['tree'])
        refs, lines = wrap.tree_ref_map(expected)
        target = {**original, 'tree': expected, 'references': refs, 'lines': lines}
        script = expected['m_Name']
        for row in by_script[script]:
            before = wrap.command_at(target, row['line'], 'CMsg')
            parts = wrap.extract_body_parts(before['data']['Text']['value'])
            after_parts = wrap.extract_body_parts(wrap.command_at(actual, row['line'], 'CMsg')['data']['Text']['value'])
            if parts[1] != row['baseline_break_text'] or after_parts[1] != row['break_text'] or parts[0] != after_parts[0] or (parts[2:] != after_parts[2:]):
                raise ValueError(f"Packaged CMsg identity or controls differ: {script}:{row['line']}")
            if parts[1].replace('\n', '') != after_parts[1].replace('\n', '') or sha(after_parts[1].replace('\n', '').encode('utf-8')) != row['flattened_text_sha256']:
                raise ValueError('Packaged flattened translation differs')
            if not layout.fits(after_parts[1], profiles, metrics, names_for_font) or len(after_parts[1].split('\n')) > 3:
                raise ValueError('Packaged dialogue exceeds horizontal or row limits')
            before['data']['Text']['value'] = ','.join([parts[0], row['break_text'], *parts[2:]])
            row_count += 1
        if actual['tree'] != expected or original['payloads'].keys() != actual['payloads'].keys():
            raise ValueError(f'Packaged full story tree differs: {script}')
        for key, raw in original['payloads'].items():
            if key != (original['mono_object'].path_id, 'MonoBehaviour') and actual['payloads'][key] != raw:
                raise ValueError('Unexpected packaged story object change')
        script_count += 1
        del original, actual
        gc.collect()
    if row_count != len(plan['changed_records']):
        raise ValueError('Not every changed dialogue was parsed from the ZIP')
    catalog_count = verify_catalog(readback)
    result = {'status': 'PASS', 'zip_crc_and_no_duplicate_names': True, 'all_90_payload_hashes_and_manifest_coverage': True, 'font_resource_files_reparsed': len(font_audit['resources']), 'font_faces_reparsed': font_audit['font_faces_changed'], 'font_raw_inverse_and_unchanged_atlases': True, 'all_packaged_story_bundles_reparsed': script_count, 'changed_CMsg_read_back': row_count, 'flattened_translation_controls_choices_and_page_commands_preserved': True, 'dialogue_component_geometry_wrap_and_overflow_unchanged': True, 'changed_lines_fit_45pt_three_rows': True, 'catalog_bundle_files_verified': catalog_count, 'preserved_source_ellipsis_exceptions': plan['preserved_exceptions'], 'runtime_tested': False}
    report.update({'status': 'PASS', 'independent_package_readback': result})
    write_json(RELEASE, report)
    write_json(REPORTS / 'independent_readback_2026-12-05_v0.3.8.json', result)
    progress(f"ZIP独立回读通过：90项哈希、{len(font_audit['resources'])}个字体资源、{script_count}个剧情包、{row_count}条修订对白、71个Catalog资源包；未启动游戏。", True)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('prepare', 'fonts', 'wraps', 'package', 'verify'))
    args = parser.parse_args()
    {'prepare': prepare, 'fonts': fonts, 'wraps': wraps, 'package': package, 'verify': verify}[args.phase]()
if __name__ == '__main__':
    main()
