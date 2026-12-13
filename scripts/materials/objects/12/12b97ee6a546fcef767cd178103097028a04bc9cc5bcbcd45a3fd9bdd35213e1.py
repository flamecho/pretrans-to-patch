from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import collections
import contextlib
import hashlib
import json
import re
import struct
import sys
import tempfile
import types
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_4c8170ca6f'))
LAYOUT = WORK / 'layout_v104'
OUTPUT_DIR = Path(_ptp_config.value('input_21d5133248'))
SOURCE_RELEASE = next(OUTPUT_DIR.glob('*Sullyland Nursery Rhyme_v1.0.3*20261204.zip'))
SOURCE_RELEASE_SHA256 = 'd01684f0225188da1c44d55c0c41627ee5e841ca89ba87bccb12c98a6eaa6bf8'
OUTPUT_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.4_简体中文字距与软换行修订_霞鹜文楷_20261204.zip'
OUTPUT_CPK = LAYOUT / 'SYSTEM_v104.cpk'
OUTPUT_AUDIT = LAYOUT / 'TEXT_LAYOUT_FIX_AUDIT.json'
FONT_OUTPUT_DIR = LAYOUT / 'fonts_advance42'
MAIN_V104 = LAYOUT / 'main_patched_v104.bin'
FONT_CELL_WIDTH = 42
FONT_CROP_LEFT = 3
FONT_CROP_RIGHT = 3
FONT_CELL_HEIGHT = 48
FONT_FILENAMES = ('advfont.ffu', 'advfont2.ffu')
PATCH_MEMBER = 'atmosphere/exefs_patches/Sullyland_zh_v110/6212E3C0B61DE1F13500FD87CC863F1907C814BB000000000000000000000000.ips'
STORY_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/STORY.cpk'
SYSTEM_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/SYSTEM.cpk'
CHECKSUM_MEMBER = 'SHA256SUMS.txt'
AUDIT_MEMBER = 'TEXT_LAYOUT_FIX_AUDIT.json'
README_MEMBER = 'README_简体中文.txt'
FONT_AUDIT_MEMBER = 'FONT_BUILD_AUDIT.json'
FONT_LICENSE_MEMBER = 'FONT_SOURCES_AND_LICENSES.txt'
CPK_SCRIPTS = Path(_ptp_config.value('input_be783a7984'))
CPK_LIBRARY = Path(_ptp_config.value('input_13793e2c80'))
FONT_LIBRARY = Path(_ptp_config.value('input_ca3b5ae11a'))
SWITCH_VERIFY = Path(_ptp_config.value('input_d3eccc0be4'))
BYTECODE_TOOLS = Path(_ptp_config.value('input_54c21e2f66'))
MASKS_PATH = WORK / 'font_build_masks.json'
PLAN_PATH = WORK / 'layout_v102' / 'wrap_plan.json'
IMAGE_PATH = LAYOUT / 'main_original.bin'
BASELINE_IMAGE_PATH = LAYOUT / 'main_baseline_patched.bin'

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def unavailable_font_operation(*_args, **_kwargs):
    raise RuntimeError('Font-only helpers are outside this CPK operation.')

def import_cpk_tools():
    font_module = types.ModuleType('bws_ffu_font')
    font_module.read_uf = unavailable_font_operation
    font_module.utf8key = unavailable_font_operation
    sys.modules['bws_ffu_font'] = font_module
    sys.path.insert(0, str(CPK_SCRIPTS))
    sys.path.insert(0, str(CPK_LIBRARY))
    import cpk_stream_repack
    return cpk_stream_repack

def read_cpk_members(cpk_path: Path) -> tuple[object, dict[str, object]]:
    if str(CPK_LIBRARY) not in sys.path:
        sys.path.insert(0, str(CPK_LIBRARY))
    from cpk import CPK
    archive = CPK(str(cpk_path))
    return (archive, {row['name']: row for row in archive.entries})

def pack_4bpp_rows(rows: list[list[int]], stride_pixels: int) -> bytes:
    output = bytearray()
    for row in rows:
        if len(row) > stride_pixels:
            raise AssertionError((len(row), stride_pixels))
        padded = [*row, *[15] * (stride_pixels - len(row))]
        if len(padded) % 2:
            padded.append(15)
        output.extend((padded[index] << 4 | padded[index + 1] for index in range(0, len(padded), 2)))
    return bytes(output)

def compress_dialogue_font(source: bytes, filename: str, mask_records: list[dict]):
    sys.path.insert(0, str(FONT_LIBRARY))
    import uf_font
    font = uf_font.read_font(source)
    source_sha256 = sha256(source)
    transparent = {index for index in range(16) if font.prefix[8 + index * 4 + 3] == 0}
    if not transparent:
        raise AssertionError((filename, 'font palette has no transparent colour'))
    transparent_index = min(transparent)
    expected_codepoints = {row['codepoint'] for row in mask_records}
    if len(expected_codepoints) != len(mask_records):
        raise AssertionError((filename, 'duplicate mask codepoints'))
    changed = clipped = 0
    original_widths = collections.Counter()
    for row in mask_records:
        codepoint = row['codepoint']
        key = uf_font.utf8key(chr(codepoint))
        if key not in font.mapping:
            raise AssertionError((filename, 'missing mapped glyph', codepoint))
        glyph_index = font.mapping[key]
        old_width, height, packed = font.glyphs[glyph_index]
        original_widths[str(old_width)] += 1
        if old_width != 48 or height != FONT_CELL_HEIGHT:
            raise AssertionError((filename, codepoint, old_width, height))
        old_stride = (old_width + 7) // 8 * 8
        old_bytes_per_row = old_stride // 2
        new_stride = (FONT_CELL_WIDTH + 7) // 8 * 8
        rows: list[list[int]] = []
        pixels: list[list[int]] = []
        for y in range(height):
            blob = packed[y * old_bytes_per_row:(y + 1) * old_bytes_per_row]
            values = [nibble for byte in blob for nibble in (byte >> 4, byte & 15)]
            active = [x for x in range(old_width) if values[x] not in transparent]
            if active and (min(active) < FONT_CROP_LEFT or max(active) >= old_width - FONT_CROP_RIGHT):
                clipped += 1
                raise AssertionError((filename, codepoint, 'crop would clip visible pixels', min(active), max(active)))
            row = values[FONT_CROP_LEFT:old_width - FONT_CROP_RIGHT]
            rows.append(row)
            pixels.append(values)
        output_data = pack_4bpp_rows(rows, new_stride)
        if len(output_data) != len(packed):
            raise AssertionError((filename, codepoint, len(packed), len(output_data)))
        font.glyphs[glyph_index] = (FONT_CELL_WIDTH, height, output_data)
        changed += 1
    result = uf_font.write_font(font)
    readback = uf_font.read_font(result)
    if uf_font.write_font(readback) != result:
        raise AssertionError((filename, 'FFU output failed byte-stable readback'))
    if len(readback.mapping) != len(font.mapping):
        raise AssertionError((filename, 'font mapping changed'))
    for codepoint in expected_codepoints:
        index = readback.mapping[uf_font.utf8key(chr(codepoint))]
        width, height, _pixels = readback.glyphs[index]
        if (width, height) != (FONT_CELL_WIDTH, FONT_CELL_HEIGHT):
            raise AssertionError((filename, codepoint, width, height))
    report = {'source_sha256': source_sha256, 'output_sha256': sha256(result), 'source_glyphs': len(font.glyphs), 'output_glyphs': len(readback.glyphs), 'source_codepoints': len(font.mapping), 'output_codepoints': len(readback.mapping), 'han_glyphs_with_reduced_advance': changed, 'cell_width_before_px': 48, 'cell_width_after_px': FONT_CELL_WIDTH, 'cell_height_px': FONT_CELL_HEIGHT, 'ink_pixels_clipped': clipped, 'source_width_distribution': dict(original_widths)}
    return (result, report)

def decode_ips(blob: bytes) -> list[tuple[int, bytes]]:
    if not blob.startswith(b'PATCH'):
        raise AssertionError('Invalid IPS signature')
    pos = 5
    records: list[tuple[int, bytes]] = []
    while blob[pos:pos + 3] != b'EOF':
        if pos + 5 > len(blob):
            raise AssertionError('Truncated IPS record header')
        offset = int.from_bytes(blob[pos:pos + 3], 'big')
        length = int.from_bytes(blob[pos + 3:pos + 5], 'big')
        pos += 5
        if length:
            payload = blob[pos:pos + length]
            if len(payload) != length:
                raise AssertionError('Truncated IPS payload')
            pos += length
        else:
            if pos + 3 > len(blob):
                raise AssertionError('Truncated IPS RLE record')
            count = int.from_bytes(blob[pos:pos + 2], 'big')
            if count == 0:
                raise AssertionError('Empty IPS RLE record')
            payload = bytes([blob[pos + 2]]) * count
            pos += 3
        records.append((offset, payload))
    pos += 3
    if pos != len(blob):
        raise AssertionError(('unexpected IPS trailing bytes', len(blob) - pos))
    return records

def encode_ips(records: list[tuple[int, bytes]]) -> bytes:
    output = bytearray(b'PATCH')
    for offset, payload in records:
        if not 0 <= offset < 16777216 or not 0 < len(payload) <= 65535:
            raise AssertionError((offset, len(payload)))
        output.extend(offset.to_bytes(3, 'big'))
        output.extend(len(payload).to_bytes(2, 'big'))
        output.extend(payload)
    output.extend(b'EOF')
    return bytes(output)

def patch_ips(baseline: bytes) -> tuple[bytes, dict]:
    records = decode_ips(baseline)
    target_ips_offset = 2640464
    matches = [index for index, (offset, _payload) in enumerate(records) if offset == target_ips_offset]
    if len(matches) != 1:
        raise AssertionError(('unexpected code-cave IPS record', matches))
    index = matches[0]
    start, original = records[index]
    payload = bytearray(original)
    add_offset = 2640528 - (target_ips_offset - 256)
    branch_offset = 2640532 - (target_ips_offset - 256)
    if payload[add_offset:add_offset + 4] != bytes.fromhex('c0080011'):
        raise AssertionError("The installed build's #n skip instruction differs")
    if payload[branch_offset:branch_offset + 4] != bytes.fromhex('0c000014'):
        raise AssertionError("The installed build's #n skip branch differs")
    payload[add_offset:add_offset + 4] = bytes.fromhex('c0040011')
    payload[branch_offset:branch_offset + 4] = bytes.fromhex('1f2003d5')
    records[index] = (start, bytes(payload))
    updated = encode_ips(records)
    original_image = bytearray(IMAGE_PATH.read_bytes())
    baseline_image = bytearray(original_image)
    fixed_image = bytearray(original_image)
    for offset, data in decode_ips(baseline):
        memory = offset - 256
        baseline_image[memory:memory + len(data)] = data
    for offset, data in decode_ips(updated):
        memory = offset - 256
        fixed_image[memory:memory + len(data)] = data
    expected_baseline = bytearray(BASELINE_IMAGE_PATH.read_bytes())
    if bytes(baseline_image) != bytes(expected_baseline):
        raise AssertionError('v1.0.3 IPS did not reconstruct its verified NSO baseline')
    expected_fixed = bytearray(baseline_image)
    expected_fixed[2640528:2640536] = bytes.fromhex('c00400111f2003d5')
    if bytes(fixed_image) != bytes(expected_fixed):
        raise AssertionError('The updated IPS changes bytes outside the #n parser fix')
    if fixed_image[2640528:2640536] != bytes.fromhex('c00400111f2003d5'):
        raise AssertionError('The updated IPS does not preserve the #n control')
    MAIN_V104.write_bytes(fixed_image)
    return (updated, {'baseline_sha256': sha256(baseline), 'output_sha256': sha256(updated), 'patched_ips_record_offset': target_ips_offset, 'patched_memory_address': '0x284a90', 'baseline_code_bytes': 'c00800110c000014', 'output_code_bytes': 'c00400111f2003d5', 'all_other_executable_bytes_unchanged': True, 'record_count': len(records)})

def build_audit(source_zip_hash: str, source_story_hash: str, output_story_hash: str, source_system_hash: str, output_system_hash: str, font_reports: dict, ips_report: dict, cpk_report: dict, marker_report: dict) -> dict:
    return _ptp_config.value('text_mapping_b6071cc44f')

def update_readme(data: bytes) -> bytes:
    text = data.decode('utf-8')
    text = text.replace(_ptp_config.value('original_text_6c3599dd78'), _ptp_config.value('replacement_text_bab4444924'))
    old = _ptp_config.value('text_data_d6bb811d9f')
    new = _ptp_config.value('text_data_46f6d87081')
    if old not in text:
        raise AssertionError('Unexpected source README layout')
    text = text.replace(old, new)
    text = text.replace(_ptp_config.value('original_text_799e8c4616'), _ptp_config.value('replacement_text_799e8c4616'))
    return text.encode('utf-8')

def update_font_audit(data: bytes, font_reports: dict) -> bytes:
    audit = json.loads(data.decode('utf-8'))
    for filename, report in font_reports.items():
        row = audit['fonts'][filename]
        row['output_sha256'] = report['output_sha256']
        row['output_glyphs'] = report['output_glyphs']
        row['output_codepoints'] = report['output_codepoints']
        row['han_glyphs_with_reduced_advance'] = report['han_glyphs_with_reduced_advance']
        row['horizontal_advance_px_before'] = 48
        row['horizontal_advance_px_after'] = FONT_CELL_WIDTH
    audit['revision'] = 'v1.0.4'
    audit['layout_adjustment'] = {'scope': 'Chinese dialogue glyphs only', 'horizontal_advance_before_px': 48, 'horizontal_advance_after_px': FONT_CELL_WIDTH, 'clipped_glyphs': 0}
    return (json.dumps(audit, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def update_font_sources(data: bytes) -> bytes:
    text = data.decode('utf-8')
    text = text.replace(_ptp_config.value('original_text_8af064c958'), _ptp_config.value('replacement_text_39f5598f88'))
    text = text.replace(_ptp_config.value('original_text_16702c7575'), _ptp_config.value('replacement_text_cb4626f8cf'))
    return text.encode('utf-8')

def make_manifest(payloads: dict[str, bytes], directories: set[str]) -> bytes:
    rows = []
    for name, data in sorted(payloads.items()):
        if name.startswith('atmosphere/') and name not in directories:
            rows.append(f'{sha256(data)}  {name}\n')
    return ''.join(rows).encode('utf-8')

def package_release(source_infos: list[zipfile.ZipInfo], payloads: dict[str, bytes], directories: set[str], audit_bytes: bytes) -> dict:
    if OUTPUT_RELEASE.exists():
        raise FileExistsError(OUTPUT_RELEASE)
    candidate = OUTPUT_RELEASE.with_name(OUTPUT_RELEASE.stem + '_candidate.zip')
    if candidate.exists():
        raise FileExistsError(candidate)
    payloads[AUDIT_MEMBER] = audit_bytes
    payloads[CHECKSUM_MEMBER] = make_manifest(payloads, directories)
    names_expected = set(payloads) | directories
    with zipfile.ZipFile(candidate, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as target:
        for info in source_infos:
            if info.is_dir():
                target.writestr(info, b'')
                continue
            target.writestr(info, payloads[info.filename])
        target.writestr(AUDIT_MEMBER, audit_bytes, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(candidate) as archive:
        if archive.testzip() is not None:
            raise AssertionError('release ZIP CRC failure')
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != names_expected:
            raise AssertionError(('ZIP member list mismatch', names, names_expected))
        for name, expected in payloads.items():
            if archive.read(name) != expected:
                raise AssertionError(('ZIP readback differs', name))
        manifest = archive.read(CHECKSUM_MEMBER).decode('utf-8').splitlines()
        listed = {row[66:]: row[:64] for row in manifest if row}
        runtime_members = {name for name in names if name.startswith('atmosphere/') and name not in directories}
        if set(listed) != runtime_members:
            raise AssertionError(('manifest scope mismatch', set(listed), runtime_members))
        for name, digest in listed.items():
            if sha256(archive.read(name)) != digest:
                raise AssertionError(('manifest hash mismatch', name))
    sys.path.insert(0, str(SWITCH_VERIFY.parent))
    import verify_switch_patch_zip
    checksum_report = verify_switch_patch_zip.verify(candidate, CHECKSUM_MEMBER, ['atmosphere/'])
    candidate_sha = sha256(candidate.read_bytes())
    candidate.replace(OUTPUT_RELEASE)
    if sha256(OUTPUT_RELEASE.read_bytes()) != candidate_sha:
        raise AssertionError('release hash changed on final rename')
    return {'release': str(OUTPUT_RELEASE), 'release_sha256': sha256(OUTPUT_RELEASE.read_bytes()), 'release_bytes': OUTPUT_RELEASE.stat().st_size, 'zip_members': len(names_expected), 'checksum_verifier': checksum_report, 'runtime_tested': False}

def main() -> None:
    if sha256(SOURCE_RELEASE.read_bytes()) != SOURCE_RELEASE_SHA256:
        raise AssertionError('The source v1.0.3 release hash is unexpected')
    sys.path.insert(0, str(WORK / 'layout_v102'))
    from plan_sullyland_wrap import parse_visible
    wrap_plan = json.loads(PLAN_PATH.read_text(encoding='utf-8'))
    target_rows = [row for row in wrap_plan['plans'] if row['file'] == '050.DAT' and row['offset'] == 1033380]
    if len(target_rows) != 1:
        raise AssertionError(('screenshot sentence selector mismatch', len(target_rows)))
    selected = target_rows[0]
    if '#n' not in selected['wrapped'] or selected['wrapped'].count('#n') != 1:
        raise AssertionError('The screenshot sentence has no unique soft-break marker')
    with zipfile.ZipFile(SOURCE_RELEASE) as source:
        if source.testzip() is not None:
            raise AssertionError('source release ZIP CRC failure')
        source_infos = source.infolist()
        source_names = [item.filename for item in source_infos]
        if len(source_names) != len(set(source_names)):
            raise AssertionError('source release contains duplicate entries')
        directories = {item.filename for item in source_infos if item.is_dir()}
        payloads = {item.filename: source.read(item.filename) for item in source_infos if not item.is_dir()}
    source_story = payloads[STORY_MEMBER]
    source_system = payloads[SYSTEM_MEMBER]
    source_ips = payloads[PATCH_MEMBER]
    if sha256(source_story) != json.loads((WORK / 'soft_wrap_v103_audit.json').read_text('utf-8'))['cpk']['output_sha256']:
        raise AssertionError('The v1.0.3 story CPK hash differs from its verified audit')
    system_path = LAYOUT / 'v1.0.3_SYSTEM.cpk'
    story_path = LAYOUT / 'v1.0.3_STORY.cpk'
    system_path.write_bytes(source_system)
    story_path.write_bytes(source_story)
    ips_out, ips_report = patch_ips(source_ips)
    masks = json.loads(MASKS_PATH.read_text(encoding='utf-8-sig'))
    source_fonts = {}
    font_reports = {}
    FONT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename in FONT_FILENAMES:
        font_archive, members = read_cpk_members(system_path)
        try:
            raw_font = font_archive.raw(members['WINDOW/FONT/' + filename])
        finally:
            font_archive.f.close()
        if len(masks['records']) < 2:
            raise AssertionError('font mask manifest missing dialogue faces')
        mask_record = next((record for record in masks['records'] if record['font'] == filename))
        new_font, report = compress_dialogue_font(raw_font, filename, mask_record['masks'])
        path = FONT_OUTPUT_DIR / filename
        path.write_bytes(new_font)
        source_fonts[filename] = raw_font
        font_reports[filename] = report
    cpk_stream_repack = import_cpk_tools()
    replacements = {'WINDOW/FONT/advfont.ffu': FONT_OUTPUT_DIR / 'advfont.ffu', 'WINDOW/FONT/advfont2.ffu': FONT_OUTPUT_DIR / 'advfont2.ffu'}
    if OUTPUT_CPK.exists():
        cpk_report = cpk_stream_repack.verify(system_path, OUTPUT_CPK, replacements)
        verify_report = cpk_report
    else:
        cpk_report = cpk_stream_repack.repack(system_path, OUTPUT_CPK, replacements)
        verify_report = cpk_stream_repack.verify(system_path, OUTPUT_CPK, replacements)
    if cpk_report != verify_report:
        raise AssertionError('SYSTEM.cpk repack and readback reports differ')
    image_test = Path(__file__).with_name('verify_marker_preservation.py')
    test_globals = {'__name__': 'marker_probe', '__file__': str(image_test)}
    exec(compile(image_test.read_text(encoding='utf-8'), str(image_test), 'exec'), test_globals)
    emulator_transform = test_globals['transform']
    baseline_image = BASELINE_IMAGE_PATH.read_bytes()
    fixed_image = MAIN_V104.read_bytes()
    baseline_message = emulator_transform(baseline_image, marker=False)
    fixed_message = emulator_transform(fixed_image, marker=True)
    if baseline_message.replace(b'#n', b'') != fixed_message.replace(b'#n', b''):
        raise AssertionError('AArch64 preprocessing changed bytes beyond #n preservation')
    marker_report = {'execution': 'Production AArch64 hook/preprocessor executed with an isolated CPU emulator and allocator-free helper stubs.', 'baseline_preprocessed_contains_soft_marker': b'#n' in baseline_message, 'fixed_preprocessed_contains_soft_marker': b'#n' in fixed_message, 'fixed_soft_marker_count': fixed_message.count(b'#n'), 'visible_text_otherwise_identical': baseline_message.replace(b'#n', b'') == fixed_message.replace(b'#n', b'')}
    if marker_report['baseline_preprocessed_contains_soft_marker'] or not marker_report['fixed_preprocessed_contains_soft_marker']:
        raise AssertionError(marker_report)
    payloads[SYSTEM_MEMBER] = OUTPUT_CPK.read_bytes()
    payloads[PATCH_MEMBER] = ips_out
    payloads[README_MEMBER] = update_readme(payloads[README_MEMBER])
    payloads[FONT_AUDIT_MEMBER] = update_font_audit(payloads[FONT_AUDIT_MEMBER], font_reports)
    payloads[FONT_LICENSE_MEMBER] = update_font_sources(payloads[FONT_LICENSE_MEMBER])
    source_manifest = payloads[CHECKSUM_MEMBER].decode('utf-8').splitlines()
    source_digests = {line[66:]: line[:64] for line in source_manifest if line}
    if source_digests.get(STORY_MEMBER) != sha256(source_story):
        raise AssertionError('Source ZIP manifest does not cover the baseline story CPK')
    with tempfile.TemporaryDirectory(prefix='sully_v104_storycheck_') as temp:
        temp_path = Path(temp)
        sys.path.insert(0, str(BYTECODE_TOOLS))
        import stcm2
        story_archive, story_members = read_cpk_members(story_path)
        try:
            target_bytes = story_archive.raw(story_members['SCRIPT/050.DAT'])
        finally:
            story_archive.f.close()
        dat = temp_path / '050.DAT'
        dat.write_bytes(target_bytes)
        rows = stcm2.scan(str(dat))
        source_row = [row for row in rows if row[0] == selected['offset']]
        wrapped_rows = [row for row in rows if row[2] == selected['wrapped']]
        if len(source_row) != 1 or source_row[0][2] != selected['original']:
            raise AssertionError('packaged source string record differs from the v1.0.3 baseline')
        if len(wrapped_rows) != 1:
            raise AssertionError(('packaged wrapped string record count differs', len(wrapped_rows)))
        sys.path.insert(0, str(WORK / 'layout_v102'))
        import build_sullyland_v103 as wrap_builder
        valid_pointers = {row[0] - 12 for row in rows}
        _command_count, arg_fields, typed_extra_fields = wrap_builder.parse_commands(target_bytes, '050.DAT', valid_pointers)
        reference_fields = [*arg_fields, *typed_extra_fields]
        wrapped_pointer = wrapped_rows[0][0] - 12
        wrapped_references = [field for field in reference_fields if struct.unpack_from('<I', target_bytes, field)[0] == wrapped_pointer]
        source_pointer = selected['offset'] - 12
        stale_references = [field for field in reference_fields if struct.unpack_from('<I', target_bytes, field)[0] == source_pointer]
        if not wrapped_references or stale_references:
            raise AssertionError(('packaged display pointer does not target the wrapped record', wrapped_references, stale_references))
        wrapped_text = wrapped_rows[0][2]
        wrapped_parts = wrapped_text.split('#n')
        if len(wrapped_parts) != 2:
            raise AssertionError('packaged active dialogue row has an unexpected soft-break count')
        parsed_parts = [parse_visible(part) for part in wrapped_parts]
        if any((not parsed[2] for parsed in parsed_parts)):
            raise AssertionError('packaged active dialogue row lacks soft wrap')
    audit = build_audit(SOURCE_RELEASE_SHA256, sha256(source_story), sha256(source_story), sha256(source_system), sha256(OUTPUT_CPK.read_bytes()), font_reports, ips_report, cpk_report, marker_report)
    audit['story']['selected_record_readback'] = {'source_text_offset': hex(selected['offset']), 'wrapped_text_offset': hex(wrapped_rows[0][0]), 'wrapped_pointer': hex(wrapped_pointer), 'active_command_reference_fields': [hex(field) for field in wrapped_references], 'stale_source_pointer_fields': stale_references}
    audit['release'] = str(OUTPUT_RELEASE)
    audit['release_sha256'] = 'computed_after_packaging'
    audit_bytes = (json.dumps(audit, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    package_report = package_release(source_infos, payloads, directories, audit_bytes)
    OUTPUT_AUDIT.write_bytes(audit_bytes)
    package_report['cpk_verification'] = cpk_report
    package_report['font_reports'] = font_reports
    package_report['ips_report'] = ips_report
    package_report['marker_test'] = marker_report
    print(json.dumps(package_report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
