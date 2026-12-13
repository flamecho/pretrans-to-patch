import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import copy
import hashlib
import json
import shutil
import struct
import sys
import zipfile
ROOT = Path(_ptp_config.value('input_999f1b722c'))
EMPTY = Path(_ptp_config.value('input_10ef7fb708'))
OUT = Path(_ptp_config.value('input_94d8b259a2'))
DOC = Path(_ptp_config.value('input_9f5714b2e5'))
RELEASES = Path(_ptp_config.value('input_db9b6e0524'))
SKILL = Path(_ptp_config.value('input_6fb0569299'))
sys.path[:0] = [str(EMPTY), _ptp_config.value('input_e51aae11a3'), str(SKILL / 'dependencies/python/cp313-win_amd64'), str(SKILL / 'dependencies/python/py3-none-any')]
from empty_common import *
from build_empty import repack_self
from dual_common import Psarc
import UnityPy
TITLES = {'main': {'title_id': 'PCSG01048', 'old_version': '0.2.5', 'version': '0.2.6', 'parent_name': 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.5_移除默认名_Alpha8_A_待实机复测_20261208.zip', 'parent_sha': '1234e792d6d80171fa310c520a47f7adf3e5279a9fdc02435f44ced2c8727a62', 'new_name': 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.6_连续描边右下1px投影_待实机复测_20261208.zip', 'font_id': 4384, 'objects': 4424, 'new_shader': 4425, 'default_proof': 'main/build-proof.json', 'empty_plan': 'main/scoped-plan.json', 'render_plan': 'main/plan.json', 'render_cpu': 'main/isolated-cpu.json', 'native_filename': 'MAIN'}, 'fan': {'title_id': 'PCSG01049', 'old_version': '0.2.2', 'version': '0.2.3', 'parent_name': 'TOKYO_YAMANOTE_BOYS_FAN_PSV_v0.2.2_移除默认名_Alpha8_A_待实机复测_20261208.zip', 'parent_sha': '4392c3af0ab9a2f50ee3be77fd7f14c8516f083b4eacc6ae0d7d4639d8c24a23', 'new_name': 'TOKYO_YAMANOTE_BOYS_FAN_PSV_v0.2.3_连续描边右下1px投影_待实机复测_20261208.zip', 'font_id': 5670, 'objects': 5710, 'new_shader': 5711, 'default_proof': 'fan/build-proof.json', 'empty_plan': 'fan/scoped-plan.json', 'render_plan': 'fan/plan.json', 'render_cpu': 'fan/isolated-cpu.json', 'native_filename': 'FAN'}}
RUNTIME = ['archive.psarc', 'Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx']

def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()

def sha_path(path):
    return sha_bytes(Path(path).read_bytes())

def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')

def ranges(plan, key):
    return [item[key] for item in plan['changes']]

def repack_self_flexible(original_self, baseline, target, allowed):
    require_only_ranges(baseline, target, allowed)
    assert decode_fself(original_self)[0] == baseline
    assert audit_dump_view(original_self)['status'] == 'PASS_STATIC_DUMP_VIEW'
    assert original_self[:4] == b'SCE\x00' and u16(original_self, 8) == 192
    header_length = struct.unpack_from('<Q', original_self, 16)[0]
    assert header_length == 4096
    assert baseline[:224] == target[:224]
    phoff, phsize, phnum = (u32(target, 28), u16(target, 42), u16(target, 44))
    assert (phoff, phsize, phnum) == (52, 32, 5)
    elf_at, ph_at = struct.unpack_from('<2Q', original_self, 64)
    segment_at = struct.unpack_from('<Q', original_self, 88)[0]
    assert (elf_at, ph_at, segment_at) == (160, 224, 384)
    headers = [struct.unpack_from('<8I', target, phoff + i * phsize) for i in range(phnum)]
    descriptors = [struct.unpack_from('<QQIIII', original_self, segment_at + i * 32) for i in range(phnum)]
    assert all((d[2:] == (2, 0, 2, 0) for d in descriptors))
    first = header_length + min((ph[1] for ph in headers if ph[4]))
    assert first == min((d[0] for d in descriptors)) == 4320
    payloads, changed, unchanged = ([], [], [])
    for i, (ph, desc) in enumerate(zip(headers, descriptors)):
        left, right = (ph[1], ph[1] + ph[4])
        if target[left:right] == baseline[left:right]:
            payloads.append(original_self[desc[0]:desc[0] + desc[1]])
            unchanged.append(i)
        else:
            payloads.append(zlib.compress(target[left:right], 9))
            changed.append(i)
    assert changed and set(changed).isdisjoint(unchanged) and (sorted(changed + unchanged) == list(range(phnum)))
    physical_order = sorted(range(phnum), key=lambda i: descriptors[i][0])
    at, positions = (first, {})
    for i in physical_order:
        positions[i] = at
        at = at + len(payloads[i]) + 15 & ~15
    result = bytearray(at + 511 & ~511)
    result[:first] = original_self[:first]
    struct.pack_into('<Q', result, 32, at)
    result[elf_at:elf_at + 52] = target[:52]
    result[ph_at:ph_at + phnum * 32] = target[phoff:phoff + phnum * 32]
    result[header_length:first] = target[:first - header_length]
    for i, payload in enumerate(payloads):
        result[positions[i]:positions[i] + len(payload)] = payload
        struct.pack_into('<QQIIII', result, segment_at + i * 32, positions[i], len(payload), 2, 0, 2, 0)
    control_at, control_size = struct.unpack_from('<2Q', original_self, 104)
    end, count = (control_at + control_size, 0)
    at = control_at
    while at < end:
        kind, size, more = struct.unpack_from('<IIQ', original_self, at)
        assert 16 <= size <= end - at
        if kind == 4:
            assert size == 80 and original_self[at + 36:at + 68] == hashlib.sha256(baseline).digest()
            result[at + 36:at + 68] = hashlib.sha256(target).digest()
            count += 1
        at += size
        if not more:
            break
    assert at == end and count == 1
    result = bytes(result)
    decoded, proof = decode_fself(result)
    assert decoded == target
    mirror = audit_dump_view(result)
    assert mirror['status'] == 'PASS_STATIC_DUMP_VIEW'
    return (result, dict(changed_segment_indices=changed, unchanged_compressed_segment_indices=unchanged, five_segments_decode_exact=True, embedded_and_mirrored_views_pass=True, program_headers_unchanged=True, original_authentication_claimed=False, decoded_elf_sha256=sha_bytes(decoded), self_sha256=sha_bytes(result), runtime_tested=False))

def instructions(label, row):
    return f"TOKYO ヤマノテ BOYS for V {label.upper()} DISC 简体中文补丁\n版本 {row['version']} / 空默认名 / 连续灰描边 / 右下1像素投影 / Alpha8 8 MiB / {row['title_id']}{_ptp_config.value('text_data_0111af0435')}{row['title_id']}/：\n  archive.psarc\n  Media/Managed/Assembly-CSharp.dll\n  Media/Modules/MonoAssembliesPSP2.suprx\n若当前已装匹配的 {row['old_version']}{_ptp_config.value('text_data_2d6480c539')}"

def build_one(label, row):
    out = OUT / label
    stage = out / 'release'
    out.mkdir(parents=True, exist_ok=True)
    assert not stage.exists(), stage
    parent = RELEASES / row['parent_name']
    assert sha_path(parent) == row['parent_sha'], (label, 'parent zip hash')
    with zipfile.ZipFile(parent) as z:
        assert z.testzip() is None
        parent_manifest = json.loads(z.read('manifest.json'))
        prefix = f"app/{row['title_id']}/"
        parent_files = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    assert parent_manifest['version'] == row['old_version']
    assert parent_manifest['default_name'] == '' and parent_manifest['original_game_has_no_default_name']
    parent_archive = parent_files[prefix + 'archive.psarc']
    parent_dll = parent_files[prefix + RUNTIME[1]]
    parent_self = parent_files[prefix + RUNTIME[2]]
    parent_elf, _ = decode_fself(parent_self)
    render_dir = ROOT / 'render_pair_v1' / label
    render_plan = json.loads((render_dir / 'plan.json').read_text('utf8'))
    assert render_plan['baseline']['sha256'] == row['parent_sha']
    assert render_plan['source_dll_sha256'] == sha_bytes(parent_dll)
    assert render_plan['source_native_sha256'] == sha_bytes(parent_elf)
    assert render_plan['default_name_correction_retained'] is True
    target_dll = (render_dir / 'Assembly-CSharp.dll').read_bytes()
    target_elf = (render_dir / 'MonoAssembliesPSP2.elf').read_bytes()
    dll_allowed = ranges(render_plan, 'il_range')
    elf_allowed = [r for item in render_plan['changes'] for r in item['native_ranges']]
    dll_changed = require_only_ranges(parent_dll, target_dll, dll_allowed)
    elf_changed = require_only_ranges(parent_elf, target_elf, elf_allowed)
    empty_plan = json.loads((EMPTY / row['empty_plan']).read_text('utf8'))
    for entry in empty_plan['entries']:
        a, b = entry['dll_range']
        assert target_dll[a:b] == parent_dll[a:b]
        for a, b in entry['elf_ranges']:
            assert target_elf[a:b] == parent_elf[a:b]
    self_data, self_proof = repack_self_flexible(parent_self, parent_elf, target_elf, elf_allowed)
    assert decode_fself(self_data)[0] == target_elf
    proto = ROOT / 'bounded_font_resources_v2' / label / 'Media'
    new_assets = (proto / 'resources.assets').read_bytes()
    new_stream = (proto / 'resources.assets.resS').read_bytes()
    assert len(new_stream) == 8388608
    old_psarc_path = out / 'parent.psarc'
    old_psarc_path.write_bytes(parent_archive)
    old_psarc = Psarc(old_psarc_path)
    assert len(old_psarc.names) == 6
    replacements = {'Media/resources.assets': new_assets, 'Media/resources.assets.resS': new_stream}
    built_psarc_path = out / 'archive.psarc'
    psarc_member_proof = old_psarc.rebuild(built_psarc_path, replacements)
    new_archive = built_psarc_path.read_bytes()
    verify_psarc = Psarc(built_psarc_path)
    changed_members = []
    for member in old_psarc.names:
        before = old_psarc.read(member)
        after = verify_psarc.read(member)
        assert after == replacements.get(member, before), (label, member)
        if after != before:
            changed_members.append(member)
        if member not in replacements:
            assert old_psarc.blocks(old_psarc.byname[member]) == verify_psarc.blocks(verify_psarc.byname[member])
    assert changed_members == ['Media/resources.assets', 'Media/resources.assets.resS'], changed_members
    assert verify_psarc.read('Media/resources.assets') == new_assets
    assert verify_psarc.read('Media/resources.assets.resS') == new_stream
    env = UnityPy.load(new_assets)
    objects = {o.path_id: o for o in env.objects}
    parent_env = UnityPy.load(old_psarc.read('Media/resources.assets'))
    parent_objects = {o.path_id: o for o in parent_env.objects}
    assert set(objects) == set(parent_objects) | {row['new_shader']}
    existing_changed = [pid for pid, obj in parent_objects.items() if obj.get_raw_data() != objects[pid].get_raw_data()]
    assert sorted(existing_changed) == [9, row['font_id']]
    assert parent_objects[10].get_raw_data() == objects[10].get_raw_data()
    parent_font = parent_objects[row['font_id']].read_typetree()
    assert len(objects) == row['objects'] + 1
    assert row['new_shader'] in objects and objects[row['new_shader']].type.name == 'Shader'
    material = objects[9].read_typetree()
    assert material['m_Shader'] == dict(m_FileID=0, m_PathID=row['new_shader'])
    font = objects[row['font_id']].read_typetree()
    assert len(font['m_CharacterRects']) == 14613
    assert {k: v for k, v in font.items() if k != 'm_CharacterRects'} == {k: v for k, v in parent_font.items() if k != 'm_CharacterRects'}
    texture = objects[10].read_typetree()
    assert (texture['m_TextureFormat'], texture['m_Width'], texture['m_Height'], texture['m_MipCount']) == (1, 2048, 4096, 1)
    assert texture['m_StreamData'] == dict(offset=0, size=8388608, path='resources.assets.resS')
    compact = json.loads((ROOT / 'bounded_font_resources_v2' / label / 'resource-readback.json').read_text('utf8'))
    assert compact['status'] == 'PASS_ISOLATED_UNITY_RESOURCE_READBACK'
    assert compact['format'] == 1 and compact['dimensions'] == [2048, 4096] and (compact['external_bytes'] == 8388608)
    assert compact['glyphs'] == 14613 and compact['texture_object_raw_identical_to_original']
    assert compact['all_other_objects_raw_identical']
    cpu = json.loads((ROOT / 'appearance_v1/comparison.json').read_text('utf8'))
    arm = json.loads((ROOT / 'render_pair_v1/dual-cpu.json').read_text('utf8'))
    arm_proof = next((p for p in arm if p['label'] == label))
    assert arm_proof['status'] == 'PASS_ISOLATED_ARM_RENDER_PAIR'
    il = json.loads((render_dir / 'isolated-il.json').read_text('utf8'))
    assert il['status'] == 'PASS_INDEPENDENT_CLI_SUBSET_EXECUTION'
    source_methods = json.loads((ROOT / (label + '_render_methods.json')).read_text('utf8'))

    def layer_colors(name):
        method = next((m for m in source_methods if m['owner'] == 'Objects.TextLetter' and m['name'] == name))
        return [i['operand'].rsplit('::', 1)[-1] for i in method['instructions'] if i['op'] == 'ldfld' and i.get('operand', '').startswith('System.UInt32 Objects.TextLetter::m_') and any((k in i['operand'] for k in ['m_foreColor', 'm_shadowColor', 'm_lineColor']))]
    one_char_colors = layer_colors('Draw_OneChar')
    normal_colors = layer_colors('Draw_Normal')
    assert one_char_colors == ['m_foreColor', 'm_lineColor', 'm_lineColor', 'm_shadowColor']
    assert normal_colors == ['m_foreColor', 'm_shadowColor', 'm_lineColor', 'm_lineColor']
    assert cpu['status'] == 'PASS_ALL_GLYPH_STORAGE_AND_CPU_FORMULA_COMPARISON'
    assert cpu['cpu_approximation_not_pixel_identical_to_target']
    stage.mkdir()
    excluded = {'manifest.json', '使用说明.txt', '说明与许可/原版A方案_实际资源预览.png'}
    for name, data in parent_files.items():
        if name in excluded:
            continue
        path = stage / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (stage / (prefix + 'archive.psarc')).write_bytes(new_archive)
    (stage / (prefix + RUNTIME[1])).write_bytes(target_dll)
    (stage / (prefix + RUNTIME[2])).write_bytes(self_data)
    (stage / '使用说明.txt').write_text(instructions(label, row), 'utf8')
    preview = DOC / 'A连续描边加右下投影1px_预览_v3.png'
    formula_preview = DOC / '原生采样公式与已批准预览_对照_v1.png'
    shutil.copy2(preview, stage / '说明与许可/连续描边加右下1px投影_已批准外观目标.png')
    shutil.copy2(formula_preview, stage / '说明与许可/Shader公式CPU对照_实机前参考.png')
    effect_proof = {'status': 'PASS_STATIC_RESOURCE_AND_RENDERER_READBACK_RUNTIME_UNVERIFIED', 'edition': label.upper(), 'title_id': row['title_id'], 'version': row['version'], 'font_storage': {'format': 'Alpha8', 'unity_format_id': 1, 'dimensions': [2048, 4096], 'external_bytes': 8388608, 'glyphs': 14613, 'atlas_texture_object_byte_identical_to_parent': True, 'glyph_pixel_coverage_preserved': True, 'advance_metrics_preserved': True, 'expanded_quad_padding_pixels': 3, 'metadata_in_transparent_unused_atlas_area': True}, 'appearance': {'continuous_outline': True, 'outline_color_source': 'original per-letter lineColor', 'approved_preview_outline_rgb_sample': [128, 128, 128], 'approved_preview_offset_layer_rgb_sample': [200, 200, 200], 'preserves_approved_A_gray_levels': True, 'shadow_rgb': [0, 0, 0], 'shadow_alpha_8bit': 96, 'shadow_offset_pixels': [1, 1], 'shadow_softening': 'low-sample GPU approximation'}, 'unity_binding': {'shader_path_id': row['new_shader'], 'font_path_id': row['font_id'], 'material_path_id': 9, 'new_shader_object_count': 1, 'new_material_count': 0, 'new_texture_count': 0, 'original_atlas_format_size_mip_unchanged': True, 'other_existing_unity_objects_unchanged': True}, 'renderer': {'managed_methods_changed': [c['signature'] for c in render_plan['changes']], 'managed_bytes_changed': dll_changed, 'aot_bytes_changed': elf_changed, 'role_order': [1, 2, 0], 'vertex_color_fields': {'single_character': one_char_colors, 'normal_text': normal_colors}, 'null_object_cases': 8, 'load_bases': [16777216, 419430400], 'cpu_il_cases': sum((m['cases'] for m in il['methods'])), 'arm_static_cases': len(arm_proof['cases']), 'draw_count_and_xy_preserved': True, 'runtime_tested': False, 'gpu_tested': False}, 'pixel_comparison': {'preview': preview.name, 'cpu_formula_comparison': formula_preview.name, 'cpu_metrics': cpu['metrics'], 'formula_is_pixel_exact_to_approved_preview': False}, 'psarc': {'member_count': 6, 'changed_members': changed_members, 'all_other_members_and_compressed_blocks_preserved': True, 'new_assets_sha256': sha_bytes(new_assets), 'new_stream_sha256': sha_bytes(new_stream), 'archive_sha256': sha_bytes(new_archive)}, 'runtime_tested': False, 'gpu_verified': False, 'game_installed': False, 'save_error_fixed': False, 'ui_images_modified': False, 'known_unverified': ['PSV runtime and GPU output', 'C2-2000-2 save issue', 'peak memory under real workload']}
    write_json(stage / '说明与许可/连续描边投影静态核验.json', effect_proof)
    manifest = copy.deepcopy(parent_manifest)
    manifest.update(version=row['version'], baseline=row['parent_name'], parent_zip_sha256=row['parent_sha'], runtime_whitelist=[prefix + 'archive.psarc', prefix + RUNTIME[1], prefix + RUNTIME[2]], native_font_texture_bytes=8388608, font_texture_format=1, font_dimensions=[2048, 4096], glyphs=14613, default_name='', original_game_has_no_default_name=True, continuous_outline=True, outline_color_source='original per-letter lineColor', preview_outline_rgb_sample=[128, 128, 128], preview_offset_layer_rgb_sample=[200, 200, 200], original_texture_and_material_objects_raw_identical=False, original_alpha8_texture_object_raw_identical_to_parent=True, original_font_rect_mapping_changed=True, glyph_pixels_and_advances_preserved=True, lower_right_shadow_offset_pixels=[1, 1], shadow_alpha_8bit=96, gpu_effect_is_low_sample_approximation=True, ui_images_modified=False, runtime_tested=False, game_installed=False, save_error_fixed=False, native_change_scope='Add three-layer text geometry and role tags; bind one title-specific Alpha8 bounded-effect shader; preserve four empty-name initializers and all other audited text/name/save logic.', archive_unchanged_from_parent=False, archive_only_update_supported=False, update_from_parent_requires=RUNTIME)
    old_file_rows = {x['path']: x for x in parent_manifest['files']}
    file_rows = []
    for path in sorted((p for p in stage.rglob('*') if p.is_file())):
        rel = path.relative_to(stage).as_posix()
        item = {'path': rel, 'size': path.stat().st_size, 'sha256': sha_path(path), 'runtime_payload': rel.startswith('app/')}
        if item['runtime_payload']:
            old = old_file_rows[rel]
            for key, value in old.items():
                if key.startswith('supported_'):
                    item[key] = value
            item['supported_parent_sha256'] = old['sha256']
        file_rows.append(item)
    manifest['files'] = file_rows
    write_json(stage / 'manifest.json', manifest)
    package = out / row['new_name']
    assert not package.exists()
    with zipfile.ZipFile(package, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted((p for p in stage.rglob('*') if p.is_file())):
            z.write(path, path.relative_to(stage).as_posix())
    zip_verifier().verify(package, 'manifest.json', [])
    with zipfile.ZipFile(package) as z:
        assert z.testzip() is None
        package_manifest = json.loads(z.read('manifest.json'))
        assert package_manifest['version'] == row['version']
        assert package_manifest['default_name'] == ''
        assert len(package_manifest['files']) == len(z.namelist()) - 1
        packaged = {n: z.read(n) for n in z.namelist() if n.startswith(prefix)}
    assert packaged[prefix + 'archive.psarc'] == new_archive
    assert packaged[prefix + RUNTIME[1]] == target_dll
    assert packaged[prefix + RUNTIME[2]] == self_data
    report = {'status': 'PASS_SEALED_CANDIDATE_STATIC_READBACK_PENDING_PUBLICATION', 'edition': label.upper(), 'version': row['version'], 'parent_sha256': row['parent_sha'], 'candidate': str(package), 'candidate_sha256': sha_path(package), 'candidate_bytes': package.stat().st_size, 'runtime_whitelist': package_manifest['runtime_whitelist'], 'default_name_remains_empty': True, 'default_name_byte_ranges_unchanged_from_parent': True, 'psarc_changed_members': changed_members, 'psarc_total_members': len(verify_psarc.names), 'font_format': 'Alpha8/1', 'font_dimensions': [2048, 4096], 'font_external_bytes': 8388608, 'font_glyphs': 14613, 'approved_effect_included': True, 'effect_exact_to_cpu_preview': False, 'runtime_tested': False, 'gpu_tested': False, 'installed': False, 'save_error_fixed': False, 'parent_payload_sha256': {prefix + name: old_file_rows[prefix + name]['sha256'] for name in RUNTIME}, 'new_payload_sha256': {name: sha_bytes(data) for name, data in packaged.items()}, 'archive_member_proof': psarc_member_proof, 'self_repack_proof': self_proof, 'managed_bytes_changed_from_parent': dll_changed, 'aot_bytes_changed_from_parent': elf_changed, 'render_plan': str(render_dir / 'plan.json'), 'resource_readback': str(ROOT / 'bounded_font_resources_v2' / label / 'resource-readback.json'), 'cpu_effect_comparison': cpu, 'isolated_managed_test': il, 'isolated_arm_test': arm_proof}
    write_json(out / 'candidate-proof.json', report)
    return (package, report, stage)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for label, row in TITLES.items():
        results.append((label, row, *build_one(label, row)))
    destinations = []
    for label, row, package, report, stage in results:
        destination = RELEASES / package.name
        assert not destination.exists()
        shutil.copy2(package, destination)
        assert sha_path(destination) == report['candidate_sha256']
        zip_verifier().verify(destination, 'manifest.json', [])
        report['status'] = 'PASS_STATIC_PUBLISHED_RUNTIME_UNVERIFIED'
        report['destination'] = str(destination)
        write_json(OUT / label / 'candidate-proof.json', report)
        destinations.append(report)
    write_json(OUT / 'dual-release-report.json', {'status': 'PASS_STATIC_PUBLISHED_RUNTIME_UNVERIFIED', 'date': '2026-12-08', 'releases': destinations, 'installed': False, 'runtime_tested': False, 'gpu_tested': False})
    print(json.dumps([{'edition': r['edition'], 'destination': r['destination'], 'bytes': r['candidate_bytes'], 'sha256': r['candidate_sha256'], 'changed_psarc_members': r['psarc_changed_members'], 'font_bytes': r['font_external_bytes'], 'render_bytes': [r['managed_bytes_changed_from_parent'], r['aot_bytes_changed_from_parent']]} for r in destinations], ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
