from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import hashlib
import json
import struct
import sys
import tempfile
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_4dbecc3be6'))
LAYOUT = WORK / 'layout_v105'
LAYOUT_V102 = WORK / 'layout_v102'
OUTPUT_DIR = Path(_ptp_config.value('input_b58a56d865'))
FONT_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.1_简体中文补丁_霞鹜文楷_20261204.zip'
SOURCE_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.3_简体中文软换行修订_霞鹜文楷_20261204.zip'
FINAL_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.5_简体中文手动换行与v1.0.1字库_霞鹜文楷_20261204.zip'
REPORT_PATH = LAYOUT / 'FINAL_READBACK_AUDIT.json'
CPK_LIBRARY = Path(_ptp_config.value('input_4963595a5b'))
BYTECODE_TOOLS = Path(_ptp_config.value('input_46ac965351'))
FONT_LIBRARY = Path(_ptp_config.value('input_1fb5a4f57c'))
PATCH_MEMBER = 'atmosphere/exefs_patches/Sullyland_zh_v110/6212E3C0B61DE1F13500FD87CC863F1907C814BB000000000000000000000000.ips'
STORY_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/STORY.cpk'
SYSTEM_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/SYSTEM.cpk'
for item in (str(CPK_LIBRARY), str(BYTECODE_TOOLS), str(FONT_LIBRARY), str(LAYOUT_V102)):
    if item not in sys.path:
        sys.path.insert(0, item)
import stcm2
import uf_font
import build_sullyland_v103 as wrap_builder
import verify_native_softbreak_v105 as native_test
from cpk import CPK

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def decode_ips(blob: bytes) -> list[tuple[int, bytes]]:
    if not blob.startswith(b'PATCH'):
        raise AssertionError('invalid IPS signature')
    position = 5
    records: list[tuple[int, bytes]] = []
    while blob[position:position + 3] != b'EOF':
        offset = int.from_bytes(blob[position:position + 3], 'big')
        length = int.from_bytes(blob[position + 3:position + 5], 'big')
        position += 5
        if length:
            data = blob[position:position + length]
            if len(data) != length:
                raise AssertionError('truncated IPS payload')
            position += length
        else:
            count = int.from_bytes(blob[position:position + 2], 'big')
            data = bytes([blob[position + 2]]) * count
            position += 3
        records.append((offset, data))
    if position + 3 != len(blob):
        raise AssertionError('unexpected IPS trailer')
    return records

def apply_ips(image: bytes, patch: bytes) -> bytes:
    output = bytearray(image)
    for offset, data in decode_ips(patch):
        address = offset - 256
        output[address:address + len(data)] = data
    return bytes(output)

def open_cpk(data: bytes, path: Path):
    path.write_bytes(data)
    archive = CPK(str(path))
    return (archive, {row['name']: row for row in archive.entries})

def main() -> None:
    with zipfile.ZipFile(FONT_RELEASE) as font_zip, zipfile.ZipFile(SOURCE_RELEASE) as source_zip, zipfile.ZipFile(FINAL_RELEASE) as final_zip:
        if font_zip.testzip() or source_zip.testzip() or final_zip.testzip():
            raise AssertionError('ZIP CRC check failed')
        final_names = final_zip.namelist()
        if len(final_names) != len(set(final_names)):
            raise AssertionError('duplicate ZIP members')
        font_payloads = {name: font_zip.read(name) for name in font_zip.namelist() if not name.endswith('/')}
        source_payloads = {name: source_zip.read(name) for name in source_zip.namelist() if not name.endswith('/')}
        payloads = {name: final_zip.read(name) for name in final_names if not name.endswith('/')}
        source_font_audit = json.loads(font_payloads['FONT_BUILD_AUDIT.json'].decode('utf-8'))
        expected_members = set(source_payloads) | {'TEXT_LAYOUT_FIX_AUDIT.json'}
        if set(payloads) != expected_members:
            raise AssertionError(('package member set mismatch', set(payloads) ^ expected_members))
        manifest_rows = payloads['SHA256SUMS.txt'].decode('utf-8').splitlines()
        manifest = {line[66:]: line[:64] for line in manifest_rows if line}
        runtime_names = {name for name in payloads if name.startswith('atmosphere/')}
        if set(manifest) != runtime_names:
            raise AssertionError('runtime hash manifest coverage mismatch')
        for name, digest in manifest.items():
            if sha256(payloads[name]) != digest:
                raise AssertionError(('runtime hash mismatch', name))
        final_system = payloads[SYSTEM_MEMBER]
        font_system = font_payloads[SYSTEM_MEMBER]
        source_system = source_payloads[SYSTEM_MEMBER]
        if final_system != font_system or final_system != source_system:
            raise AssertionError('SYSTEM.cpk is not byte-identical to v1.0.1 and v1.0.3')
        audit = json.loads(payloads['TEXT_LAYOUT_FIX_AUDIT.json'].decode('utf-8'))
        font_audit = json.loads(payloads['FONT_BUILD_AUDIT.json'].decode('utf-8'))
        source_wrap_audit = source_payloads['SOFT_WRAP_AUDIT.json']
        if payloads['SOFT_WRAP_AUDIT.json'] != source_wrap_audit:
            raise AssertionError('v1.0.3 detailed soft-wrap audit changed')
        if font_audit['revision'] != 'v1.0.5' or not font_audit['font_restoration']['byte_identical_to_v1_0_1']:
            raise AssertionError('font audit does not identify the restored font set')
        original_image = (WORK / 'layout_v104' / 'main_original.bin').read_bytes()
        baseline_patch = source_payloads[PATCH_MEMBER]
        final_patch = payloads[PATCH_MEMBER]
        baseline_image = apply_ips(original_image, baseline_patch)
        fixed_image = apply_ips(original_image, final_patch)
        if baseline_image != (WORK / 'layout_v104' / 'main_baseline_patched.bin').read_bytes():
            raise AssertionError('v1.0.3 IPS does not recreate its verified baseline image')
        if fixed_image != (LAYOUT / 'main_patched_v105.bin').read_bytes():
            raise AssertionError('packaged IPS output differs from build image')
        differences = [index for index, (old, new) in enumerate(zip(baseline_image, fixed_image)) if old != new]
        allowed = set(range(2640528, 2640534)) | {2640535} | set(range(2641456, 2641460))
        if set(differences) != allowed:
            raise AssertionError(('unexpected executable delta', [hex(i) for i in differences[:30]]))
        if fixed_image[2640528:2640536] != bytes.fromhex('48018052c0080011'):
            raise AssertionError('soft markers do not become native line feeds')
        if fixed_image[2641456:2641460] != bytes.fromhex('1f2003d5'):
            raise AssertionError('custom automatic wrapping remains enabled')
        with tempfile.TemporaryDirectory(prefix='sullyland_v105_readback_') as temp_name:
            temp = Path(temp_name)
            source_cpk, source_members = open_cpk(source_system, temp / 'source.cpk')
            final_cpk, final_members = open_cpk(final_system, temp / 'final.cpk')
            story_cpk, story_members = open_cpk(payloads[STORY_MEMBER], temp / 'story.cpk')
            try:
                if set(source_members) != set(final_members):
                    raise AssertionError('SYSTEM.cpk member list changed')
                system_member_hashes = {}
                for member_name in source_members:
                    old_data = source_cpk.raw(source_members[member_name])
                    new_data = final_cpk.raw(final_members[member_name])
                    if old_data != new_data:
                        raise AssertionError(('SYSTEM member changed', member_name))
                    system_member_hashes[member_name] = sha256(new_data)
                parsed_fonts = {}
                for filename in ('advfont.ffu', 'advfont2.ffu'):
                    member_name = 'WINDOW/FONT/' + filename
                    raw_font = final_cpk.raw(final_members[member_name])
                    parsed_font = uf_font.read_font(raw_font)
                    row = font_audit['fonts'][filename]
                    if sha256(raw_font) != row['output_sha256']:
                        raise AssertionError(('font SHA differs from audit', filename))
                    if len(parsed_font.glyphs) != row['output_glyphs'] or len(parsed_font.mapping) != row['output_codepoints']:
                        raise AssertionError(('font mapping count differs from audit', filename))
                    if row['han_glyphs_added'] != 1075:
                        raise AssertionError(('original added-glyph count not preserved', filename, row['han_glyphs_added']))
                    original_font_hash = source_font_audit['fonts'][filename]['output_sha256']
                    if sha256(raw_font) != original_font_hash:
                        raise AssertionError(('font bytes differ from v1.0.1', filename))
                    parsed_fonts[filename] = {'sha256': sha256(raw_font), 'glyphs': len(parsed_font.glyphs), 'mapped_codepoints': len(parsed_font.mapping), 'identical_to_v1_0_1': sha256(raw_font) == original_font_hash}
                story_bytes = story_cpk.raw(story_members['SCRIPT/050.DAT'])
                script_path = temp / '050.DAT'
                script_path.write_bytes(story_bytes)
                rows = stcm2.scan(str(script_path))
                plan = json.loads((LAYOUT_V102 / 'wrap_plan.json').read_text(encoding='utf-8'))
                selectors = [next((row for row in plan['plans'] if row['file'] == '050.DAT' and row['offset'] == offset)) for offset in (1033076, 1033380)]
                valid_pointers = {row[0] - 12 for row in rows}
                _count, args, extra = wrap_builder.parse_commands(story_bytes, '050.DAT', valid_pointers)
                refs = [*args, *extra]
                story_readbacks = []
                for selected in selectors:
                    active_text = [row for row in rows if row[2] == selected['wrapped']]
                    if len(active_text) != 1 or active_text[0][2].count('#n') != 1:
                        raise AssertionError(('active planned record missing', hex(selected['offset'])))
                    pointer = active_text[0][0] - 12
                    fields = [field for field in refs if struct.unpack_from('<I', story_bytes, field)[0] == pointer]
                    if not fields:
                        raise AssertionError(('active display reference missing', hex(selected['offset'])))
                    story_readbacks.append({'source_text_offset': hex(selected['offset']), 'wrapped_text_offset': hex(active_text[0][0]), 'active_command_reference_fields': [hex(field) for field in fields], 'planned_breaks': active_text[0][2].count('#n')})
            finally:
                source_cpk.f.close()
                final_cpk.f.close()
                story_cpk.f.close()
        selected = selectors[0]
        submitted, auto_wrap_entered = native_test.run_setter_hook(fixed_image, selected['wrapped'].encode('utf-8'))
        expected = selected['wrapped'].replace('#W25[]', '').replace('#WEnd[]', '').replace('#n', '\n').encode('utf-8')
        if submitted != expected or auto_wrap_entered:
            raise AssertionError(('packaged native setter readback mismatch', submitted, auto_wrap_entered))
        renderer = native_test.run_native_renderer(fixed_image, submitted)
        if renderer['native_lf_events'] != selected['wrapped'].count('#n'):
            raise AssertionError(('packaged native renderer line count mismatch', renderer))
    report = {'title': '[NS-JP] Sullyland Nursery Rhyme', 'revision': 'v1.0.5', 'release': str(FINAL_RELEASE), 'release_bytes': FINAL_RELEASE.stat().st_size, 'release_sha256': sha256(FINAL_RELEASE.read_bytes()), 'zip_members': len(final_names), 'zip_crc': 'PASS', 'duplicate_members': 0, 'runtime_manifest_payloads': len(manifest), 'manifest_hashes': 'PASS', 'system_cpk': {'sha256': sha256(final_system), 'byte_identical_to_v1_0_1': final_system == font_system, 'members': len(final_members), 'changed_members_from_v1_0_1': [], 'fonts': parsed_fonts}, 'story_cpk': {'sha256': sha256(payloads[STORY_MEMBER]), 'unchanged_from_v1_0_3': payloads[STORY_MEMBER] == source_payloads[STORY_MEMBER], 'active_soft_wrap_records': story_readbacks}, 'ips': {'sha256': sha256(final_patch), 'changed_instruction_ranges': [['0x284a90', '0x284a98'], ['0x284e30', '0x284e34']], 'all_other_executable_bytes_unchanged': True, 'automatic_width_wrap_disabled': True, 'native_lf_path_test': {'native_lf_events': renderer['native_lf_events'], 'visible_glyph_events': len(renderer['glyph_events'])}, 'setter_hook_entered_auto_wrap': auto_wrap_entered}, 'detailed_soft_wrap_audit': {'preserved_from_v1_0_3': payloads['SOFT_WRAP_AUDIT.json'] == source_wrap_audit, 'revision': 'v1.0.3'}, 'runtime_tested': False}
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
