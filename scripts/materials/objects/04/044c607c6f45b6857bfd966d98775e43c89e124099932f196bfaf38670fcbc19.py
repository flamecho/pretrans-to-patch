from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_c9859f10b8'))
LAYOUT = WORK / 'layout_v107'
BUILD = LAYOUT / 'build'
OUTPUT_DIR = Path(_ptp_config.value('input_08cc26b1a6'))
SOURCE_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.6_简体中文原生软换行与v1.0.1字库_霞鹜文楷_20261204.zip'
OUTPUT_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.7_简体中文字体与文字显示修复_20261204.zip'
SOURCE_RELEASE_SHA256 = '917be617455b5089fc7d06a04d7f899f4265216900ab7e3b49edac5c95c41188'
SOURCE_SYSTEM_CPK_SHA256 = '87d0670aa7bb0fa9f2a601f5deb8d4f2712129466c118c961a91a430df6bf7ec'
SOURCE_PATCH_FONT_HASHES = {'advfont.ffu': '2254a87b27b81efd1a4b2b56e6207b0087732a9711a06e6f1657597163b68e9d', 'advfont2.ffu': '046a30743b1bb7be910585ee785f14c6dae8de9200208ab4d766932c43185c56', 'sysfont.ffu': 'af327ff169db3434808234abcccefb2940a021c028c2c7226dc54bef299e32dc'}
PATCH_MEMBER = 'atmosphere/exefs_patches/Sullyland_zh_v110/6212E3C0B61DE1F13500FD87CC863F1907C814BB000000000000000000000000.ips'
STORY_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/STORY.cpk'
SYSTEM_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/SYSTEM.cpk'
FONT_FILES = ('advfont.ffu', 'advfont2.ffu', 'sysfont.ffu')
EXPECTED_FONT_SOURCE_HASHES = {'advfont.ffu': 'ea25f92d2af5cb6ef25aa406396da27accdd830d475f446ec9d2d41048fc63cd', 'advfont2.ffu': '09253b1ea3df4a88de62d7e4e077278f42d2c986ec9bc743e4dfbca204c441f1', 'sysfont.ffu': '832a3d94d885c3f20bdfbe322e253d44c6deeb4f4f5a56283262a73816d385ea'}
RESTORE_CALLS = {229024: bytes.fromhex('ac320994'), 364216: bytes.fromhex('a6ae0894'), 372940: bytes.fromhex('21a60894'), 397764: bytes.fromhex('e38d0894'), 397944: bytes.fromhex('b68d0894'), 489040: bytes.fromhex('c0340894')}
IPS_BIAS = 256
FONT_DIRECTORY = 'WINDOW/FONT/'

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def decode_ips(blob: bytes) -> list[tuple[int, bytes]]:
    if not blob.startswith(b'PATCH'):
        raise AssertionError('Invalid IPS header')
    result = []
    position = 5
    while blob[position:position + 3] != b'EOF':
        if position + 5 > len(blob):
            raise AssertionError('Truncated IPS record')
        offset = int.from_bytes(blob[position:position + 3], 'big')
        size = int.from_bytes(blob[position + 3:position + 5], 'big')
        position += 5
        if size:
            payload = blob[position:position + size]
            if len(payload) != size:
                raise AssertionError('Truncated IPS payload')
            position += size
        else:
            if position + 3 > len(blob):
                raise AssertionError('Truncated IPS RLE payload')
            size = int.from_bytes(blob[position:position + 2], 'big')
            if not size:
                raise AssertionError('Empty IPS RLE record')
            payload = bytes([blob[position + 2]]) * size
            position += 3
        result.append((offset, payload))
    if position + 3 != len(blob) or len({offset for offset, _ in result}) != len(result):
        raise AssertionError('Invalid IPS trailer or duplicate offsets')
    return result

def encode_ips(records: list[tuple[int, bytes]]) -> bytes:
    result = bytearray(b'PATCH')
    for offset, payload in sorted(records):
        if not payload or len(payload) > 65535 or offset > 16777215:
            raise AssertionError((hex(offset), len(payload)))
        result.extend(offset.to_bytes(3, 'big'))
        result.extend(len(payload).to_bytes(2, 'big'))
        result.extend(payload)
    result.extend(b'EOF')
    return bytes(result)

def apply_ips(image: bytes, records: list[tuple[int, bytes]]) -> bytes:
    output = bytearray(image)
    for offset, payload in records:
        start = offset - IPS_BIAS
        if start < 0 or start + len(payload) > len(output):
            raise AssertionError((hex(offset), len(payload), len(output)))
        output[start:start + len(payload)] = payload
    return bytes(output)

def relative_bl_target(address: int, instruction: bytes) -> int:
    word = struct.unpack('<I', instruction)[0]
    if word >> 26 != 37:
        raise AssertionError((hex(address), instruction.hex(), 'expected BL'))
    imm = word & 67108863
    if imm & 1 << 25:
        imm -= 1 << 26
    return address + imm * 4

def update_executable(source_ips: bytes) -> tuple[bytes, dict, bytes]:
    layout104 = WORK / 'layout_v104'
    original_image = (layout104 / 'main_original.bin').read_bytes()
    old_records = decode_ips(source_ips)
    old_image = apply_ips(original_image, old_records)
    records_by_offset = {offset: bytearray(payload) for offset, payload in old_records}
    restorations = []
    for address, expected in RESTORE_CALLS.items():
        ips_offset = address + IPS_BIAS
        if ips_offset not in records_by_offset:
            raise AssertionError((hex(address), 'missing dialogue call patch'))
        payload = records_by_offset[ips_offset]
        relative = address - (ips_offset - IPS_BIAS)
        before = bytes(payload[relative:relative + 4])
        if relative_bl_target(address, before) != 232464:
            raise AssertionError((hex(address), before.hex(), 'v1.0.6 call target changed'))
        if relative_bl_target(address, expected) != 2640208:
            raise AssertionError((hex(address), expected.hex(), 'wrapper BL is invalid'))
        payload[relative:relative + 4] = expected
        restorations.append({'address': hex(address), 'before': before.hex(), 'after': expected.hex(), 'target': '0x284950'})
    code_record_offset = 2640464
    code_record = records_by_offset.get(code_record_offset)
    if code_record is None:
        raise AssertionError('Missing original injected-code IPS record')
    code_memory_start = code_record_offset - IPS_BIAS
    branch_relative = 2640844 - code_memory_start
    branch_before = bytes(code_record[branch_relative:branch_relative + 4])
    if branch_before != bytes.fromhex('3f240071'):
        raise AssertionError((branch_before.hex(), 'unexpected #W marker-wrapper branch'))
    branch_after = bytes.fromhex('96ffff17')
    code_record[branch_relative:branch_relative + 4] = branch_after
    word = struct.unpack('<I', branch_after)[0]
    immediate = word & 67108863
    if immediate & 1 << 25:
        immediate -= 1 << 26
    if 2640844 + immediate * 4 != 2640420:
        raise AssertionError('The bypass does not return to the marker preprocessor')
    updated = encode_ips([(offset, bytes(payload)) for offset, payload in records_by_offset.items()])
    new_image = apply_ips(original_image, decode_ips(updated))
    allowed = {address + delta for address in (*RESTORE_CALLS.keys(), 2640844) for delta in range(4)}
    changed = [i for i, (left, right) in enumerate(zip(old_image, new_image)) if left != right]
    if not set(changed) <= allowed:
        raise AssertionError({'unexpected_byte_differences': [hex(i) for i in changed if i not in allowed]})
    for address, expected in RESTORE_CALLS.items():
        if new_image[address:address + 4] != expected:
            raise AssertionError((hex(address), 'wrapper call readback mismatch'))
    if new_image[2640844:2640848] != branch_after:
        raise AssertionError('Marker-preprocessor branch readback mismatch')
    if new_image[2640528:2640536] != bytes.fromhex('48018052c0080011'):
        raise AssertionError('Native #n-to-LF preprocessing was lost')
    if new_image[2641456:2641460] != bytes.fromhex('1f2003d5'):
        raise AssertionError('Automatic wrapping bypass was lost')
    return (updated, {'source_ips_sha256': sha256(source_ips), 'output_ips_sha256': sha256(updated), 'restored_wrapper_calls': restorations, 'marker_cleanup_branch': {'address': '0x284bcc', 'before': branch_before.hex(), 'after': branch_after.hex(), 'branch_target': '0x284a24', 'purpose': 'continue marker and #n preprocessing; skip width-based wrap loop'}, 'retained_instructions': {'hash_n_to_native_lf': new_image[2640528:2640536].hex(), 'automatic_wrap_bypass': new_image[2641456:2641460].hex()}, 'changed_executable_instruction_addresses': [hex(x) for x in (*RESTORE_CALLS, 2640844)], 'only_expected_bytes_changed': True, 'patched_image': new_image}, new_image)

def verify_native_text_path(image: bytes) -> dict:
    vendor = WORK / 'layout_v104' / 'vendor'
    sys.path.insert(0, str(vendor))
    probe_path = WORK / 'layout_v105' / 'verify_native_softbreak_v105.py'
    namespace = {'__name__': 'sullyland_v107_native_probe', '__file__': str(probe_path)}
    exec(compile(probe_path.read_text(encoding='utf-8'), str(probe_path), 'exec'), namespace)
    wrap_plan = json.loads((WORK / 'layout_v102' / 'wrap_plan.json').read_text(encoding='utf-8'))
    selections = [next((row for row in wrap_plan['plans'] if row['file'] == '050.DAT' and row['offset'] == offset)) for offset in (1032784, 1033076, 1033380)]
    results = []
    for row in selections:
        submitted, auto_wrap_entered = namespace['run_setter_hook'](image, row['wrapped'].encode('utf-8'))
        expected_text = row['wrapped'].replace('#W25[]', '').replace('#WEnd[]', '').replace('#n', '\n').encode('utf-8')
        if submitted != expected_text:
            raise AssertionError((hex(row['offset']), 'marker/soft-break processing mismatch', submitted, expected_text))
        if auto_wrap_entered:
            raise AssertionError((hex(row['offset']), 'automatic wrap loop was entered'))
        rendered = namespace['run_native_renderer'](image, submitted)
        breaks = row['wrapped'].count('#n')
        if rendered['native_lf_events'] != breaks:
            raise AssertionError((hex(row['offset']), 'native line-break count mismatch', rendered))
        visible = ''.join(row['wrapped'].replace('#W25[]', '').replace('#WEnd[]', '').replace('#n', ''))
        actual = b''.join(rendered['glyph_events']).decode('utf-8')
        if actual != visible:
            raise AssertionError((hex(row['offset']), 'visible text differs', actual, visible))
        if '#W25' in actual or '#WEnd' in actual:
            raise AssertionError('Wrapper markers leaked into rendered glyph events')
        results.append({'script_text_offset': hex(row['offset']), 'raw_start_marker_present': row['wrapped'].startswith('#W25[]'), 'raw_end_marker_present': row['wrapped'].endswith('#WEnd[]'), 'processed_start_marker_visible': False, 'processed_end_marker_visible': False, 'soft_marker_count': breaks, 'native_line_break_events': rendered['native_lf_events'], 'automatic_wrap_entered': False, 'flattened_visible_text_unchanged': True})
    return {'method': 'isolated AArch64 CPU execution of the active patched dialogue setter and native text parser', 'samples': results, 'rendered_pixels_simulated': False, 'runtime_tested': False}

def build_system_cpk(source_cpk: bytes, font_dir: Path) -> tuple[bytes, dict]:
    if sha256(source_cpk) != SOURCE_SYSTEM_CPK_SHA256:
        raise AssertionError('v1.0.6 SYSTEM.cpk does not match its verified baseline')
    BUILD.mkdir(parents=True, exist_ok=True)
    source_path = BUILD / 'source_SYSTEM.cpk'
    output_path = BUILD / 'SYSTEM.cpk'
    if output_path.exists():
        raise FileExistsError(output_path)
    source_path.write_bytes(source_cpk)
    scripts = Path(_ptp_config.value('input_2eb8d25e41'))
    library = scripts / '_lib'
    sys.path.insert(0, str(scripts))
    sys.path.insert(0, str(library))
    import cpk_stream_repack
    from cri_cpk_reader import CPK
    import uf_font
    replacements = {FONT_DIRECTORY + name: font_dir / name for name in FONT_FILES}
    repack_report = cpk_stream_repack.repack(source_path, output_path, replacements)
    if not output_path.is_file():
        raise AssertionError('SYSTEM.cpk repacker did not create its output')
    source_archive = CPK(str(source_path))
    output_archive = CPK(str(output_path))
    try:
        source_entries = {entry['name']: entry for entry in source_archive.entries}
        output_entries = {entry['name']: entry for entry in output_archive.entries}
        if set(source_entries) != set(output_entries):
            raise AssertionError('SYSTEM.cpk member set changed')
        expected_updates = set(replacements)
        changed_members = []
        font_rows = {}
        coverage = json.loads((WORK / 'font_coverage_audit.json').read_text(encoding='utf-8'))
        required = [row['character'] for row in coverage['required_characters']]
        han = [ch for ch in required if 13312 <= ord(ch) <= 19903 or 19968 <= ord(ch) <= 40959 or 63744 <= ord(ch) <= 64255]
        for member in source_entries:
            before = source_archive.raw(source_entries[member])
            after = output_archive.raw(output_entries[member])
            if member.startswith(FONT_DIRECTORY) and member.rsplit('/', 1)[-1] in SOURCE_PATCH_FONT_HASHES:
                filename = member.rsplit('/', 1)[-1]
                if sha256(before) != SOURCE_PATCH_FONT_HASHES[filename]:
                    raise AssertionError(f'v1.0.6 source font does not match its verified baseline: {filename}')
            if before != after:
                changed_members.append(member)
            if member in expected_updates:
                if after != replacements[member].read_bytes():
                    raise AssertionError(f'Updated font member mismatch: {member}')
                parsed = uf_font.read_font(after)
                if uf_font.write_font(parsed) != after:
                    raise AssertionError(f'Updated FFU does not round-trip: {member}')
                missing = [ch for ch in required if uf_font.utf8key(ch) not in parsed.mapping]
                if missing:
                    raise AssertionError(f'{member} lacks mapped required characters: {missing[:12]!r}')
                blank_han = []
                transparent = next((i for i in range(16) if parsed.prefix[8 + 4 * i + 3] == 0), None)
                if transparent is None:
                    raise AssertionError(f'{member} has no transparent palette entry')
                for ch in han:
                    width, height, packed = parsed.glyphs[parsed.mapping[uf_font.utf8key(ch)]]
                    stride = (width + 7) // 8 * 4
                    ink = 0
                    for y in range(height):
                        for x in range(width):
                            value = packed[y * stride + x // 2]
                            index = value >> 4 if x % 2 == 0 else value & 15
                            ink += index != transparent
                    if not ink:
                        blank_han.append(f'U+{ord(ch):04X}')
                if blank_han:
                    raise AssertionError(f'{member} has blank Han glyphs: {blank_han[:12]!r}')
                filename = member.rsplit('/', 1)[-1]
                source_font = next((row for row in json.loads((LAYOUT / 'preview' / 'font_build_masks.json').read_text(encoding='utf-8-sig'))['source_fonts'] if row['file'] == filename))
                if source_font['sha256'] != EXPECTED_FONT_SOURCE_HASHES[filename]:
                    raise AssertionError(f'Source font hash differs from approved preview: {filename}')
                font_rows[filename] = {'sha256': sha256(after), 'bytes': len(after), 'glyphs': len(parsed.glyphs), 'mapped_codepoints': len(parsed.mapping), 'required_characters': len(required), 'required_han_glyphs': len(han), 'missing_mappings': 0, 'blank_han_glyphs': 0, 'preview_mask_hashes_verified': 20, 'candidate': source_font['candidate'], 'raster_size_px': source_font['raster_size_px'], 'outline_width_native_px': source_font['outline_width_native_px']}
        if set(changed_members) != expected_updates:
            raise AssertionError(('Unexpected CPK member changes', changed_members, expected_updates))
        return (output_path.read_bytes(), {'source_sha256': sha256(source_cpk), 'output_sha256': sha256(output_path.read_bytes()), 'members': len(source_entries), 'changed_members': changed_members, 'unchanged_members': len(source_entries) - len(changed_members), 'repack': repack_report, 'fonts': font_rows})
    finally:
        source_archive.f.close()
        output_archive.f.close()

def font_sources_text(font_build: dict) -> str:
    descriptions = _ptp_config.value('descriptions_7a70261f7e')
    lines = _ptp_config.value('lines_d244a9edbb')
    for filename, (face, url, license_text, settings) in descriptions.items():
        item = font_build['fonts'][filename]
        lines.extend([f'{filename} — {face}', f'来源：{url}', f'授权：{license_text}', f'参数：{settings}', f"输出 SHA-256：{item['sha256']}", f"字符覆盖：{item['required_han_glyphs']} 个所需汉字；{item['missing_mappings']} 个缺少映射。", ''])
    lines.extend(['白字黑边、黑字白边分别使用同一原生字体资源的两种游戏显示色彩效果；不重复打包两份字库。', '本补丁只携带游戏所需的 FFU 栅格字库及相应许可证，不附带 OTF/TTF 源字体文件。', '原有中文字体资源与授权文本继续保留于包中。'])
    return '\n'.join(lines) + '\n'

def build_readme() -> bytes:
    text = _ptp_config.value('text_data_d573abdfae')
    return text.encode('utf-8')

def main() -> None:
    if OUTPUT_RELEASE.exists():
        raise FileExistsError(f'Refusing to overwrite release: {OUTPUT_RELEASE}')
    if sha256(SOURCE_RELEASE.read_bytes()) != SOURCE_RELEASE_SHA256:
        raise AssertionError('v1.0.6 source release hash mismatch')
    font_build = json.loads((LAYOUT / 'font_build_audit.json').read_text(encoding='utf-8'))
    for name in FONT_FILES:
        item = font_build['fonts'][name]
        if item['required_han_masks'] != 3231 or item['preview_mask_hashes_verified'] != 20:
            raise AssertionError(f'Unapproved or incomplete full-font build: {name}')
    BUILD.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(SOURCE_RELEASE, 'r') as source:
        if source.testzip() is not None:
            raise AssertionError('v1.0.6 ZIP CRC check failed')
        infos = source.infolist()
        names = [entry.filename for entry in infos]
        if len(names) != len(set(names)):
            raise AssertionError('v1.0.6 contains duplicate members')
        payloads = {entry.filename: source.read(entry.filename) for entry in infos if not entry.is_dir()}
    for required in (PATCH_MEMBER, STORY_MEMBER, SYSTEM_MEMBER):
        if required not in payloads:
            raise AssertionError(f'Missing runtime payload: {required}')
    source_image = WORK / 'layout_v104' / 'main_original.bin'
    source_cpk_path = BUILD / 'source_SYSTEM.cpk'
    source_cpk_path.write_bytes(payloads[SYSTEM_MEMBER])
    replacement_dir = LAYOUT / 'build' / 'patched_system' / 'WINDOW' / 'FONT'
    system_bytes, system_report = build_system_cpk(payloads[SYSTEM_MEMBER], replacement_dir)
    updated_ips, executable_report, main_image = update_executable(payloads[PATCH_MEMBER])
    native_report = verify_native_text_path(main_image)
    names_by_prefix = {'readme': next((name for name in payloads if name.startswith('README_') and name.endswith('.txt'))), 'font_sources': 'FONT_SOURCES_AND_LICENSES.txt', 'font_audit': 'FONT_BUILD_AUDIT.json', 'layout_audit': 'TEXT_LAYOUT_FIX_AUDIT.json', 'checksum': 'SHA256SUMS.txt'}
    payloads[SYSTEM_MEMBER] = system_bytes
    payloads[PATCH_MEMBER] = updated_ips
    payloads[names_by_prefix['readme']] = build_readme()
    font_sources = font_sources_text(system_report)
    payloads[names_by_prefix['font_sources']] = font_sources.encode('utf-8')
    audit_fonts = {'revision': 'v1.0.7', 'preview_approved': True, 'glyph_scale_factor': 1.05, 'preview': str(LAYOUT / 'preview' / 'Sullyland_10glyph_white-black_outline_preview.png'), 'white_black_preview': str(LAYOUT / 'preview' / 'Sullyland_10glyph_white-black_outline_preview.png'), 'black_white_preview': str(LAYOUT / 'preview' / 'Sullyland_10glyph_black-white_outline_preview.png'), 'fonts': system_report['fonts'], 'cpk': {'source_sha256': system_report['source_sha256'], 'output_sha256': system_report['output_sha256'], 'members': system_report['members'], 'changed_members': system_report['changed_members'], 'unchanged_members': system_report['unchanged_members']}, 'runtime_tested': False}
    payloads[names_by_prefix['font_audit']] = (json.dumps(audit_fonts, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    layout_audit = _ptp_config.value('text_mapping_69471631df')
    payloads[names_by_prefix['layout_audit']] = (json.dumps(layout_audit, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    runtime = {name: data for name, data in payloads.items() if name.startswith('atmosphere/') and (not name.endswith('/'))}
    sums = ''.join((f'{sha256(data)}  {name}\n' for name, data in sorted(runtime.items())))
    payloads[names_by_prefix['checksum']] = sums.encode('utf-8')
    candidate = BUILD / 'v1.0.7_candidate.zip'
    if candidate.exists():
        raise FileExistsError(candidate)
    with zipfile.ZipFile(candidate, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for info in infos:
            if info.is_dir():
                output.writestr(info, b'')
            else:
                output.writestr(info, payloads[info.filename])
    with zipfile.ZipFile(candidate, 'r') as archive:
        if archive.testzip() is not None:
            raise AssertionError('Candidate ZIP CRC check failed')
        actual_names = archive.namelist()
        if len(actual_names) != len(set(actual_names)) or set(actual_names) != set(payloads) | {i.filename for i in infos if i.is_dir()}:
            raise AssertionError('Candidate member set mismatch')
        if archive.read(STORY_MEMBER) != payloads[STORY_MEMBER]:
            raise AssertionError('STORY.cpk differs from the v1.0.6 source')
        if sha256(archive.read(SYSTEM_MEMBER)) != sha256(system_bytes):
            raise AssertionError('SYSTEM.cpk readback hash mismatch')
        patched_image = apply_ips(source_image.read_bytes(), decode_ips(archive.read(PATCH_MEMBER)))
        if patched_image != main_image:
            raise AssertionError('Packaged IPS output differs from the tested executable image')
        manifest_lines = archive.read(names_by_prefix['checksum']).decode('utf-8').splitlines()
        manifest = {line[66:]: line[:64] for line in manifest_lines}
        if set(manifest) != set(runtime):
            raise AssertionError('SHA256SUMS coverage does not match runtime files')
        for name, digest in manifest.items():
            if sha256(archive.read(name)) != digest:
                raise AssertionError(('SHA256SUMS mismatch', name))
        packaged_audit = json.loads(archive.read(names_by_prefix['layout_audit']))
        if packaged_audit['control_marker_and_soft_wrap_fix']['native_cpu_probe']['runtime_tested']:
            raise AssertionError('Static validation was incorrectly marked as runtime-tested')
    candidate_hash = sha256(candidate.read_bytes())
    candidate_size = candidate.stat().st_size
    candidate.replace(OUTPUT_RELEASE)
    if sha256(OUTPUT_RELEASE.read_bytes()) != candidate_hash:
        raise AssertionError('Release hash changed during final placement')
    report = {'title': '[NS-JP] Sullyland Nursery Rhyme', 'revision': 'v1.0.7', 'source_release_sha256': SOURCE_RELEASE_SHA256, 'release': str(OUTPUT_RELEASE), 'release_bytes': candidate_size, 'release_sha256': candidate_hash, 'zip_members': len(actual_names), 'zip_crc': 'PASS', 'duplicate_members': 0, 'runtime_payloads': {name: sha256(data) for name, data in sorted(runtime.items())}, 'font_cpk': system_report, 'executable_patch': {k: v for k, v in executable_report.items() if k != 'patched_image'}, 'native_cpu_probe': native_report, 'runtime_tested': False}
    (LAYOUT / 'FINAL_READBACK_AUDIT.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
