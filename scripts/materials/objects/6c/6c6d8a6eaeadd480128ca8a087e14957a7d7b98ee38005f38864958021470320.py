from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import collections
import hashlib
import json
import struct
import sys
import tempfile
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_0c8d5f63b4'))
LAYOUT = WORK / 'layout_v106'
OUTPUT_DIR = Path(_ptp_config.value('input_5e025ccf11'))
SOURCE_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.5_简体中文手动换行与v1.0.1字库_霞鹜文楷_20261204.zip'
SOURCE_SHA256 = 'eaf0c41a683433eb1f16e858c4afcec1fbc1b4dfb3f3496536aa00ce54d8035c'
FONT_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.1_简体中文补丁_霞鹜文楷_20261204.zip'
FONT_RELEASE_SHA256 = '1ac4b49733e42dce98de2518dbf076a523e5bf8e08376e4a7f8e9fe1922f0e2f'
OUTPUT_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.6_简体中文原生软换行与v1.0.1字库_霞鹜文楷_20261204.zip'
OUTPUT_AUDIT = LAYOUT / 'TEXT_LAYOUT_FIX_AUDIT.json'
FINAL_AUDIT = LAYOUT / 'FINAL_READBACK_AUDIT.json'
PATCH_MEMBER = 'atmosphere/exefs_patches/Sullyland_zh_v110/6212E3C0B61DE1F13500FD87CC863F1907C814BB000000000000000000000000.ips'
STORY_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/STORY.cpk'
SYSTEM_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/SYSTEM.cpk'
README_MEMBER = 'README_简体中文.txt'
CHECKSUM_MEMBER = 'SHA256SUMS.txt'
AUDIT_MEMBER = 'TEXT_LAYOUT_FIX_AUDIT.json'
FONT_AUDIT_MEMBER = 'FONT_BUILD_AUDIT.json'
BASE_PATCHED = WORK / 'layout_v105' / 'main_patched_v105.bin'
ORIGINAL_MAIN = WORK / 'layout_v104' / 'main_original.bin'
V105_LAYOUT_AUDIT = WORK / 'layout_v105' / 'TEXT_LAYOUT_FIX_AUDIT.json'
PLAN_PATH = WORK / 'layout_v102' / 'wrap_plan.json'
BYTECODE_TOOLS = Path(_ptp_config.value('input_be29e1d54d'))
CPK_LIBRARY = Path(_ptp_config.value('input_7e241038eb'))
FONT_LIBRARY = Path(_ptp_config.value('input_4cbedc482e'))
NATIVE_PROBE = WORK / 'layout_v105' / 'verify_native_softbreak_v105.py'
FONT_HASHES = {'advfont.ffu': '2254a87b27b81efd1a4b2b56e6207b0087732a9711a06e6f1657597163b68e9d', 'advfont2.ffu': '046a30743b1bb7be910585ee785f14c6dae8de9200208ab4d766932c43185c56', 'sysfont.ffu': 'af327ff169db3434808234abcccefb2940a021c028c2c7226dc54bef299e32dc'}
RESTORE_CALLS = {229024: bytes.fromhex('5c030094'), 364216: bytes.fromhex('567fff97'), 372940: bytes.fromhex('d176ff97'), 397764: bytes.fromhex('935eff97'), 397944: bytes.fromhex('665eff97'), 489040: bytes.fromhex('7005ff97')}
IPS_ADDRESS_BIAS = 256

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def decode_ips(blob: bytes) -> list[tuple[int, bytes]]:
    if not blob.startswith(b'PATCH'):
        raise AssertionError('invalid IPS header')
    records = []
    pos = 5
    while blob[pos:pos + 3] != b'EOF':
        if pos + 5 > len(blob):
            raise AssertionError('truncated IPS record')
        offset = int.from_bytes(blob[pos:pos + 3], 'big')
        count = int.from_bytes(blob[pos + 3:pos + 5], 'big')
        pos += 5
        if count:
            payload = blob[pos:pos + count]
            if len(payload) != count:
                raise AssertionError('truncated IPS payload')
            pos += count
        else:
            if pos + 3 > len(blob):
                raise AssertionError('truncated IPS RLE record')
            count = int.from_bytes(blob[pos:pos + 2], 'big')
            value = blob[pos + 2]
            pos += 3
            payload = bytes([value]) * count
        records.append((offset, payload))
    if blob[pos:pos + 3] != b'EOF' or pos + 3 != len(blob):
        raise AssertionError('unexpected IPS trailer')
    if len({offset for offset, _ in records}) != len(records):
        raise AssertionError('duplicate IPS record offsets')
    return records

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
        memory_offset = offset - IPS_ADDRESS_BIAS
        if memory_offset < 0 or memory_offset + len(payload) > len(output):
            raise AssertionError((hex(offset), len(payload), len(output)))
        output[memory_offset:memory_offset + len(payload)] = payload
    return bytes(output)

def branch_target(address: int, data: bytes) -> int:
    word = struct.unpack('<I', data)[0]
    if word >> 26 != 37:
        raise AssertionError((hex(address), data.hex(), 'not BL'))
    immediate = word & 67108863
    if immediate & 1 << 25:
        immediate -= 1 << 26
    return address + immediate * 4

def update_ips(source_ips: bytes) -> tuple[bytes, dict]:
    records = decode_ips(source_ips)
    by_offset = {offset: bytearray(data) for offset, data in records}
    changed = []
    for address, expected in RESTORE_CALLS.items():
        ips_offset = address + IPS_ADDRESS_BIAS
        payload = by_offset.get(ips_offset)
        if payload is None or len(payload) != 4:
            raise AssertionError((hex(address), 'expected a four-byte IPS record'))
        previous = bytes(payload)
        if branch_target(address, previous) != 2640208:
            raise AssertionError((hex(address), previous.hex(), 'unexpected v1.0.5 call target'))
        if branch_target(address, expected) != 232464:
            raise AssertionError((hex(address), expected.hex(), 'bad restored call target'))
        by_offset[ips_offset] = bytearray(expected)
        changed.append({'memory_address': hex(address), 'ips_record_offset': hex(ips_offset), 'before_bytes': previous.hex(), 'after_bytes': expected.hex(), 'before_target': '0x284950', 'after_target': '0x38c10'})
    updated = encode_ips([(offset, bytes(data)) for offset, data in by_offset.items()])
    original_main = ORIGINAL_MAIN.read_bytes()
    old_main = apply_ips(original_main, records)
    new_records = decode_ips(updated)
    new_main = apply_ips(original_main, new_records)
    diff_offsets = [i for i, (a, b) in enumerate(zip(old_main, new_main)) if a != b]
    allowed_diff_bytes = set((address + displacement for address in RESTORE_CALLS for displacement in range(4)))
    unexpected_diff = [offset for offset in diff_offsets if offset not in allowed_diff_bytes]
    if unexpected_diff:
        raise AssertionError(('unexpected executable diffs', [hex(x) for x in unexpected_diff]))
    for address, expected in RESTORE_CALLS.items():
        if new_main[address:address + 4] != expected:
            raise AssertionError((hex(address), 'restored bytes differ'))
    if new_main[2640528:2640536] != bytes.fromhex('48018052c0080011'):
        raise AssertionError('v1.0.5 native-LF handling was not retained')
    if new_main[2641456:2641460] != bytes.fromhex('1f2003d5'):
        raise AssertionError('v1.0.5 secondary auto-wrap disable was not retained')
    return (updated, {'source_sha256': sha256(source_ips), 'output_sha256': sha256(updated), 'record_count': len(records), 'restored_dialogue_buffer_calls': changed, 'only_executable_changes_from_v1_0_5': [hex(x) for x in sorted(RESTORE_CALLS)], 'secondary_wrapper_auto_wrap_bypassed': True, 'native_lf_preprocessor_retained_for_secondary_path': True})

def load_story_row(story_cpk: bytes, expected_original: str, expected_wrapped: str) -> dict:
    sys.path.insert(0, str(CPK_LIBRARY))
    sys.path.insert(0, str(BYTECODE_TOOLS))
    from cpk import CPK
    import stcm2
    with tempfile.TemporaryDirectory(prefix='sully_v106_story_') as temp:
        cpk_path = Path(temp) / 'STORY.cpk'
        cpk_path.write_bytes(story_cpk)
        archive = CPK(str(cpk_path))
        try:
            entries = {row['name']: row for row in archive.entries}
            script = archive.raw(entries['SCRIPT/050.DAT'])
        finally:
            archive.f.close()
        dat_path = Path(temp) / '050.DAT'
        dat_path.write_bytes(script)
        rows = stcm2.scan(str(dat_path))
        base_rows = [row for row in rows if row[0] == 1032784]
        wrapped_rows = [row for row in rows if row[2] == expected_wrapped]
        if len(base_rows) != 1 or base_rows[0][2] != expected_original:
            raise AssertionError('source text record moved or changed unexpectedly')
        if len(wrapped_rows) != 1:
            raise AssertionError(('active wrapped record missing/duplicated', len(wrapped_rows)))
        wrapped_pointer = wrapped_rows[0][0] - 12
        source_pointer = base_rows[0][0] - 12
        export = struct.unpack_from('<I', script, 32)[0]
        code_marker = script.find(b'CODE_START_')
        if code_marker < 0:
            raise AssertionError('missing STCM2 command marker')
        position = code_marker + 16
        references = collections.defaultdict(list)
        target_command = None
        while position < export - 8:
            opcode, parameter_count, length = struct.unpack_from('<3I', script, position)
            if length < 12 + parameter_count * 12 or length % 4 or position + length > export - 8:
                raise AssertionError(('invalid command stream', hex(position)))
            for index in range(parameter_count):
                argument = position + 12 + index * 12
                for displacement in (0, 4, 8):
                    field = argument + displacement
                    value = struct.unpack_from('<I', script, field)[0]
                    references[value].append((field, position, opcode))
                    if value == wrapped_pointer:
                        target_command = (position, opcode, parameter_count, length, field)
            if (opcode, parameter_count, length) == (157480, 2, 96):
                field = position + 68
                value = struct.unpack_from('<I', script, field)[0]
                references[value].append((field, position, opcode))
                if value == wrapped_pointer:
                    target_command = (position, opcode, parameter_count, length, field)
            position += length
        if position != export - 8:
            raise AssertionError('command stream end mismatch')
        if target_command is None:
            raise AssertionError('wrapped string has no active command reference')
        if references.get(source_pointer):
            raise AssertionError(('stale source pointer remains active', references[source_pointer]))
        visible_original = expected_original.replace('#W25[]', '').replace('#WEnd[]', '')
        visible_wrapped = expected_wrapped.replace('#W25[]', '').replace('#WEnd[]', '').replace('#n', '')
        if visible_original != visible_wrapped:
            raise AssertionError('wrap changes visible text')
        if expected_wrapped.count('#n') != 2:
            raise AssertionError('expected screenshot sentence to have two manual line breaks')
        return {'script': '050.DAT', 'source_text_offset': '0xfc250', 'wrapped_text_offset': hex(wrapped_rows[0][0] + 4), 'wrapped_object_pointer': hex(wrapped_pointer), 'active_command_reference_fields': [hex(field) for field, *_ in references[wrapped_pointer]], 'active_command': {'offset': hex(target_command[0]), 'opcode': hex(target_command[1]), 'parameter_count': target_command[2], 'length': target_command[3]}, 'stale_source_pointer_fields': [], 'planned_breaks': 2, 'visible_text_unchanged': True, 'native_renderer_handles_raw_hash_n': True}

def native_active_path_probe(main_image: bytes, expected_wrapped: str) -> dict:
    sys.path.insert(0, str(WORK / 'layout_v105' / 'vendor'))
    probe_globals = {'__name__': 'native_softbreak_v106_probe', '__file__': str(NATIVE_PROBE)}
    exec(compile(NATIVE_PROBE.read_text(encoding='utf-8'), str(NATIVE_PROBE), 'exec'), probe_globals)
    Uc = probe_globals['Uc']
    UC_HOOK_CODE = probe_globals['UC_HOOK_CODE']
    from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X19, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_W0, UC_ARM64_REG_W1
    BASE = probe_globals['BASE']
    CONTEXT = probe_globals['CONTEXT']
    STACK = probe_globals['STACK']
    RETURN = probe_globals['RETURN']
    c_string = probe_globals['c_string']
    emulator = Uc(probe_globals['UC_ARCH_ARM64'], probe_globals['UC_MODE_ARM'])
    emulator.mem_map(BASE, len(main_image) + 4095 & ~4095)
    emulator.mem_write(BASE, main_image)
    emulator.mem_map(CONTEXT, 65536)
    emulator.mem_map(STACK, 131072)
    emulator.mem_map(RETURN, 4096)
    emulator.reg_write(UC_ARM64_REG_SP, STACK + 98304)
    emulator.reg_write(UC_ARM64_REG_LR, RETURN)
    emulator.mem_write(CONTEXT, struct.pack('<Q', 1342193664))
    emulator.mem_write(CONTEXT + 8, expected_wrapped.encode('utf-8') + b'\x00')
    emulator.reg_write(UC_ARM64_REG_X19, CONTEXT)
    emulator.reg_write(UC_ARM64_REG_X0, CONTEXT + 8)
    emulator.reg_write(UC_ARM64_REG_W1, 256)
    calls = {'original_buffer_routine': 0, 'auto_wrap_wrapper': 0}
    captured = []

    def hook(emu, address, _size, _data):
        if address == BASE + 232464:
            calls['original_buffer_routine'] += 1
            emu.reg_write(UC_ARM64_REG_W0, 0)
            emu.reg_write(UC_ARM64_REG_PC, emu.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 2640208:
            calls['auto_wrap_wrapper'] += 1
            emu.emu_stop()
        elif address == BASE + 1155920:
            captured.append(c_string(emu, emu.reg_read(UC_ARM64_REG_X1)))
            emu.emu_stop()
    emulator.hook_add(UC_HOOK_CODE, hook)
    emulator.emu_start(BASE + 229024, RETURN + 4, count=10000)
    expected_bytes = expected_wrapped.encode('utf-8')
    if calls != {'original_buffer_routine': 1, 'auto_wrap_wrapper': 0}:
        raise AssertionError(('dialogue path still enters custom wrapper', calls))
    if captured != [expected_bytes]:
        raise AssertionError(('active dialogue text changed before native parser', captured))
    renderer_text = expected_wrapped.replace('#W25[]', '').replace('#WEnd[]', '')
    rendered = probe_globals['run_native_renderer'](main_image, renderer_text.encode('utf-8'))
    if rendered['native_lf_events'] != 2:
        raise AssertionError(('native parser did not consume both #n markers', rendered))
    visible_tokens = [token for token in rendered['glyph_events'] if token != b'#']
    actual_visible = b''.join(visible_tokens).decode('utf-8')
    expected_visible = renderer_text.replace('#n', '')
    if actual_visible != expected_visible:
        raise AssertionError(('native parser changed visible text', actual_visible, expected_visible))
    return {'execution': 'AArch64 dialogue-entry call and native text parser executed with isolated allocator/decoder stubs.', 'buffer_routine_calls': calls['original_buffer_routine'], 'custom_auto_wrap_wrapper_calls': calls['auto_wrap_wrapper'], 'submitted_soft_marker_count': expected_wrapped.count('#n'), 'native_renderer_line_break_events': rendered['native_lf_events'], 'flattened_visible_text_unchanged': True, 'rendered_pixel_layout': 'not simulated'}

def update_readme(data: bytes) -> bytes:
    text = data.decode('utf-8')
    text = text.replace(_ptp_config.value('original_text_52faa54e2b'), _ptp_config.value('replacement_text_c780316d01'))
    start = text.index('版本说明\n')
    end = text.index('\n字体来源及授权', start)
    text = text[:start] + _ptp_config.value('text_data_b85c18b092') + text[end:]
    return text.encode('utf-8')

def update_font_audit(data: bytes) -> bytes:
    audit = json.loads(data.decode('utf-8'))
    audit['revision'] = 'v1.0.6'
    for row in audit['fonts'].values():
        row.pop('v1_0_5_preserved_from_v1_0_1', None)
        row['v1_0_6_preserved_from_v1_0_1'] = True
    audit['font_restoration'] = {'source_release_sha256': FONT_RELEASE_SHA256, 'system_cpk_sha256': '87d0670aa7bb0fa9f2a601f5deb8d4f2712129466c118c961a91a430df6bf7ec', 'byte_identical_to_v1_0_1': True, 'glyph_metrics_modified': False}
    return (json.dumps(audit, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def build_audit(source_hash: str, system_hash: str, story_hash: str, patch_report: dict, record_report: dict, native_report: dict) -> dict:
    v105 = json.loads(V105_LAYOUT_AUDIT.read_text(encoding='utf-8'))
    previous_fonts = v105['dialogue_glyph_metrics']['font_files']
    return {'title': '[NS-JP] Sullyland Nursery Rhyme', 'revision': 'v1.0.6', 'baseline': 'v1.0.5', 'scope': '修复对白入口仍调用补丁自动折行包装器的问题；保留 v1.0.1 字库和剧情 #n 软换行正文。', 'root_cause': {'finding': 'v1.0.5 只关闭了 0x284980 文本路径中的折行分支；六处对白入口仍调用 0x284950，继续进入 0x284BCC 自动宽度包装器。', 'screenshot_record': record_report, 'correction': '六处补丁调用恢复为游戏原生 0x38C10 文本缓冲例程；原生文本解析器直接消费 #n。'}, 'soft_wrap_verification': {'changed_memory_addresses': [row['memory_address'] for row in patch_report['restored_dialogue_buffer_calls']], 'secondary_0x284980_auto_wrap_branch_still_bypassed': True, 'v1_0_5_native_lf_preprocessor_retained': True, 'native_probe': native_report, 'all_other_executable_bytes_identical_to_v1_0_5': patch_report['only_executable_changes_from_v1_0_5']}, 'font_verification': {'requested_baseline_release': str(FONT_RELEASE), 'requested_baseline_release_sha256': FONT_RELEASE_SHA256, 'system_cpk_sha256': system_hash, 'system_cpk_byte_identical_to_v1_0_1': True, 'dialogue_font_hashes': {name: row['output_sha256'] for name, row in previous_fonts.items()}, 'system_ui_font_sha256': FONT_HASHES['sysfont.ffu'], 'runtime_font_selection_verified': False}, 'story': {'sha256': story_hash, 'byte_identical_to_v1_0_3': True, 'screenshot_sentence_active_reference_verified': True, 'visible_text_changed': False}, 'executable_patch': patch_report, 'source_release_sha256': source_hash, 'runtime_tested': False, 'known_limitations': ['A full in-game visual run was not performed in this turn; the currently open emulator is running a different title.', 'The CPU probe verifies the native #n parser and line-break events but does not simulate rendered pixels.']}

def make_manifest(payloads: dict[str, bytes], directories: set[str]) -> bytes:
    lines = []
    for name, data in sorted(payloads.items()):
        if name.startswith('atmosphere/') and name not in directories:
            lines.append(f'{sha256(data)}  {name}\n')
    return ''.join(lines).encode('utf-8')

def main() -> None:
    if OUTPUT_RELEASE.exists():
        raise FileExistsError(OUTPUT_RELEASE)
    if sha256(SOURCE_RELEASE.read_bytes()) != SOURCE_SHA256:
        raise AssertionError('v1.0.5 source release hash mismatch')
    if sha256(FONT_RELEASE.read_bytes()) != FONT_RELEASE_SHA256:
        raise AssertionError('v1.0.1 font baseline hash mismatch')
    plan = json.loads(PLAN_PATH.read_text(encoding='utf-8'))['plans']
    row = next((item for item in plan if item['file'] == '050.DAT' and item['offset'] == 1032784))
    expected_original, expected_wrapped = (row['original'], row['wrapped'])
    with zipfile.ZipFile(SOURCE_RELEASE) as source:
        if source.testzip() is not None:
            raise AssertionError('v1.0.5 ZIP CRC failure')
        infos = source.infolist()
        names = [item.filename for item in infos]
        if len(names) != len(set(names)):
            raise AssertionError('duplicate source ZIP members')
        directories = {item.filename for item in infos if item.is_dir()}
        payloads = {item.filename: source.read(item.filename) for item in infos if not item.is_dir()}
    with zipfile.ZipFile(FONT_RELEASE) as font_source:
        font_system = font_source.read(SYSTEM_MEMBER)
    if payloads[SYSTEM_MEMBER] != font_system:
        raise AssertionError('v1.0.5 SYSTEM.cpk does not match v1.0.1')
    system_hash = sha256(payloads[SYSTEM_MEMBER])
    story_hash = sha256(payloads[STORY_MEMBER])
    record_report = load_story_row(payloads[STORY_MEMBER], expected_original, expected_wrapped)
    source_patch = payloads[PATCH_MEMBER]
    updated_patch, patch_report = update_ips(source_patch)
    fixed_image = apply_ips(ORIGINAL_MAIN.read_bytes(), decode_ips(updated_patch))
    native_report = native_active_path_probe(fixed_image, expected_wrapped)
    payloads[PATCH_MEMBER] = updated_patch
    payloads[README_MEMBER] = update_readme(payloads[README_MEMBER])
    payloads[FONT_AUDIT_MEMBER] = update_font_audit(payloads[FONT_AUDIT_MEMBER])
    audit = build_audit(SOURCE_SHA256, system_hash, story_hash, patch_report, record_report, native_report)
    audit_bytes = (json.dumps(audit, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    payloads[AUDIT_MEMBER] = audit_bytes
    payloads[CHECKSUM_MEMBER] = make_manifest(payloads, directories)
    candidate = LAYOUT / 'v1.0.6_candidate.zip'
    if candidate.exists():
        raise FileExistsError(candidate)
    with zipfile.ZipFile(candidate, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for info in infos:
            if info.is_dir():
                output.writestr(info, b'')
            else:
                output.writestr(info, payloads[info.filename])
    with zipfile.ZipFile(candidate) as archive:
        if archive.testzip() is not None:
            raise AssertionError('candidate ZIP CRC failure')
        final_names = archive.namelist()
        if len(final_names) != len(set(final_names)) or set(final_names) != set(payloads) | directories:
            raise AssertionError('candidate ZIP members differ')
        manifest = {}
        for line in archive.read(CHECKSUM_MEMBER).decode('utf-8').splitlines():
            digest, member = (line[:64], line[66:])
            manifest[member] = digest
        runtime_members = {name for name in final_names if name.startswith('atmosphere/') and name not in directories}
        if set(manifest) != runtime_members:
            raise AssertionError('SHA256SUMS does not cover the runtime payload exactly')
        for member, digest in manifest.items():
            if sha256(archive.read(member)) != digest:
                raise AssertionError(('manifest mismatch', member))
        if sha256(archive.read(SYSTEM_MEMBER)) != system_hash:
            raise AssertionError('packaged SYSTEM.cpk hash mismatch')
        if sha256(archive.read(STORY_MEMBER)) != story_hash:
            raise AssertionError('packaged STORY.cpk hash mismatch')
        final_ips = decode_ips(archive.read(PATCH_MEMBER))
        final_main = apply_ips(ORIGINAL_MAIN.read_bytes(), final_ips)
        if final_main != fixed_image:
            raise AssertionError('packaged IPS readback differs from tested image')
    candidate_sha = sha256(candidate.read_bytes())
    candidate_size = candidate.stat().st_size
    candidate.replace(OUTPUT_RELEASE)
    if sha256(OUTPUT_RELEASE.read_bytes()) != candidate_sha:
        raise AssertionError('release hash changed during rename')
    package_audit = {'title': '[NS-JP] Sullyland Nursery Rhyme', 'revision': 'v1.0.6', 'release': str(OUTPUT_RELEASE), 'release_bytes': candidate_size, 'release_sha256': candidate_sha, 'zip_members': len(final_names), 'zip_crc': 'PASS', 'duplicate_members': 0, 'runtime_payload_count': len(runtime_members), 'manifest_hashes': 'PASS', 'system_cpk_sha256': system_hash, 'story_cpk_sha256': story_hash, 'ips_sha256': sha256(updated_patch), 'active_dialogue_record': record_report, 'native_path_probe': native_report, 'runtime_tested': False}
    OUTPUT_AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    FINAL_AUDIT.write_text(json.dumps(package_audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(package_audit, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
