"""Restore only the original empty-name sites; stage new, paired releases."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from empty_common import *
from copy import deepcopy

def align(value, boundary):
    return value + boundary - 1 & ~(boundary - 1)

def repack_self(original_self, baseline, target, allowed):
    """Keep the accepted C0 layout, same five segments and unchanged packed blocks."""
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
    assert changed == [0, 1, 2] and unchanged == [3, 4]
    physical_order = sorted(range(phnum), key=lambda i: descriptors[i][0])
    at, positions = (first, {})
    for i in physical_order:
        positions[i] = at
        at = align(at + len(payloads[i]), 16)
    result = bytearray(align(at, 512))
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
    return (result, dict(changed_segment_indices=changed, unchanged_compressed_segment_indices=unchanged, five_segments_decode_exact=True, embedded_and_mirrored_views_pass=True, program_headers_unchanged=True, original_authentication_claimed=False, decoded_elf_sha256=sha(decoded), self_sha256=sha(result), runtime_tested=False))

def instructions(label, row):
    title = row['title_id']
    return f"TOKYO ヤマノテ BOYS for V {label.upper()} DISC 简体中文补丁\n版本 {row['version']} / 移除人为新增默认名 / Alpha8 8 MiB / A原版阴影 / {title}{_ptp_config.value('text_data_8b7d927273')}{row['prior']}{_ptp_config.value('text_data_134b705b90')}{title}/，仅包含：\n  archive.psarc\n  Media/Managed/Assembly-CSharp.dll\n  Media/Modules/MonoAssembliesPSP2.suprx\n已装匹配的上一版{row['prior']}{_ptp_config.value('text_data_d455d4ab23')}"

def main():
    assert (WORK / 'intake.json').exists() and (not (WORK / 'staged-releases.json').exists())
    staged = []
    for label, row in TITLES.items():
        out = WORK / label
        stage = out / 'release'
        assert not stage.exists()
        plan = json.loads((out / 'scoped-plan.json').read_text('utf8'))
        source = RELEASES / row['baseline']
        assert sha(source) == row['baseline_sha256']
        original_dll = (row['source'] / RUNTIME[1]).read_bytes()
        original_elf = row['original_elf'].read_bytes()
        assert sha(original_elf) == row['original_elf_sha256']
        with zipfile.ZipFile(source) as z:
            manifest = json.loads(z.read('manifest.json'))
            baseline_dll = z.read(f"app/{row['title_id']}/{RUNTIME[1]}")
            baseline_self = z.read(f"app/{row['title_id']}/{RUNTIME[2]}")
            baseline_elf = decode_fself(baseline_self)[0]
            target_dll, target_elf = (bytearray(baseline_dll), bytearray(baseline_elf))
            dll_ranges, elf_ranges = ([], [])
            for entry in plan['entries']:
                a, b = entry['dll_range']
                target_dll[a:b] = original_dll[a:b]
                dll_ranges.append((a, b))
                for a, b in entry['elf_ranges']:
                    target_elf[a:b] = original_elf[a:b]
                    elf_ranges.append((a, b))
            dll_changes = require_only_ranges(baseline_dll, target_dll, dll_ranges)
            elf_changes = require_only_ranges(baseline_elf, target_elf, elf_ranges)
            target_dll, target_elf = (bytes(target_dll), bytes(target_elf))
            for entry in plan['entries']:
                method = entry['method']
                a, b = (method['header'], method['end'])
                assert target_dll[a:b] == original_dll[a:b]
                a, b = entry['native_method_range']
                assert target_elf[a:b] == original_elf[a:b]
            abs32 = check_abs32(target_elf)
            assert abs32 == (243323 if label == 'main' else 251200)
            target_self, self_proof = repack_self(baseline_self, baseline_elf, target_elf, elf_ranges)
            stage.mkdir()
            for name in z.namelist():
                if name == 'manifest.json' or name == '使用说明.txt':
                    continue
                data = z.read(name)
                if name.endswith('/Media/Managed/Assembly-CSharp.dll'):
                    data = target_dll
                elif name.endswith('/Media/Modules/MonoAssembliesPSP2.suprx'):
                    data = target_self
                elif name == '说明与许可/本版字库静态核验.json':
                    name = '说明与许可/继承A版字库核验_历史记录.json'
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        (out / 'target.elf').write_bytes(target_elf)
        (stage / '使用说明.txt').write_text(instructions(label, row), 'utf8')
        proof = dict(status='PASS_SCOPED_BUILD_PENDING_SEALED_ZIP_READBACK', label=label, restored_default_name_initializers=4, default_name='', removed_injected_name='千寻', changed_dll_bytes=dll_changes, changed_elf_bytes=elf_changes, dll_allowed_ranges=dll_ranges, elf_allowed_ranges=elf_ranges, four_entire_managed_constructors_identical_to_original=True, four_entire_native_constructors_and_initializers_identical_to_original=True, all_other_dll_and_elf_bytes_equal_A_baseline=True, abs32_records_checked=abs32, two_load_base_reconstructions=abs32 * 2, self_container=self_proof, archive_psarc_byte_identical_to_previous_A=True, original_empty_family_and_modified_values_preserved=True, custom_name_dynamic_macros_and_saved_names_preserved=True, font_rebuilt=False, font_texture_bytes=8388608, shadow='A', runtime_tested=False, game_installed=False, save_error_fixed=False)
        save(out / 'build-proof.json', proof)
        save(stage / '说明与许可/本次移除默认名静态构建核验.json', proof)
        manifest = deepcopy(manifest)
        old_files = {entry['path']: entry for entry in manifest['files']}
        manifest.update(version=row['version'], baseline=row['baseline'], parent_zip_sha256=row['baseline_sha256'], native_code_changed=True, native_change_scope='Restore four given-name initializers to original String.Empty, paired IL/native loads/ABS32/initialization records only', default_name='', injected_default_name_removed=True, original_game_has_no_default_name=True, existing_saved_names_modified=False, archive_unchanged_from_parent=True, archive_only_update_supported=False, update_from_parent_requires=['Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx'])
        files = []
        for path in sorted((p for p in stage.rglob('*') if p.is_file())):
            rel = path.relative_to(stage).as_posix()
            entry = dict(path=rel, size=path.stat().st_size, sha256=sha(path), runtime_payload=rel.startswith('app/'))
            if entry['runtime_payload']:
                old = old_files[rel]
                for key, value in old.items():
                    if key.startswith('supported_'):
                        entry[key] = value
                entry['supported_parent_sha256'] = old['sha256']
            files.append(entry)
        manifest['files'] = files
        save(stage / 'manifest.json', manifest)
        package = out / row['name']
        assert not package.exists()
        with zipfile.ZipFile(package, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for path in sorted((p for p in stage.rglob('*') if p.is_file())):
                z.write(path, path.relative_to(stage).as_posix())
        zip_verifier().verify(package, 'manifest.json', [])
        record = dict(label=label, title_id=row['title_id'], version=row['version'], package=str(package), destination=str(RELEASES / package.name), sha256=sha(package), bytes=package.stat().st_size)
        staged.append(record)
        save(DOC / (label + '_构建核验.json'), proof)
        log(f"{label.upper()}{_ptp_config.value('text_data_95e218795a')}")
    save(WORK / 'staged-releases.json', staged)
if __name__ == '__main__':
    main()
