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
WORK = Path(_ptp_config.value('input_9f7a4011f9'))
LAYOUT = WORK / 'layout_v104'
OUTPUT_DIR = Path(_ptp_config.value('input_77399de6d1'))
SOURCE_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.3_简体中文软换行修订_霞鹜文楷_20261204.zip'
FINAL_RELEASE = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.4_简体中文字距与软换行修订_霞鹜文楷_20261204.zip'
REPORT_PATH = LAYOUT / 'FINAL_READBACK_AUDIT.json'
CPK_LIBRARY = Path(_ptp_config.value('input_6521633a8a'))
FONT_LIBRARY = Path(_ptp_config.value('input_89dfdb6676'))
BYTECODE_TOOLS = Path(_ptp_config.value('input_b9ebb2244a'))
LAYOUT_V102 = WORK / 'layout_v102'
PATCH_MEMBER = 'atmosphere/exefs_patches/Sullyland_zh_v110/6212E3C0B61DE1F13500FD87CC863F1907C814BB000000000000000000000000.ips'
STORY_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/STORY.cpk'
SYSTEM_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/SYSTEM.cpk'
FONT_NAMES = ('advfont.ffu', 'advfont2.ffu')
for path in (str(CPK_LIBRARY), str(FONT_LIBRARY), str(BYTECODE_TOOLS), str(LAYOUT_V102)):
    if path not in sys.path:
        sys.path.insert(0, path)
import stcm2
import uf_font
from cpk import CPK
import build_sullyland_v103 as wrap_builder

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def decode_ips(blob: bytes) -> list[tuple[int, bytes]]:
    if not blob.startswith(b'PATCH'):
        raise AssertionError('invalid IPS header')
    pos = 5
    records: list[tuple[int, bytes]] = []
    while blob[pos:pos + 3] != b'EOF':
        offset = int.from_bytes(blob[pos:pos + 3], 'big')
        length = int.from_bytes(blob[pos + 3:pos + 5], 'big')
        pos += 5
        if length:
            payload = blob[pos:pos + length]
            if len(payload) != length:
                raise AssertionError('truncated IPS payload')
            pos += length
        else:
            count = int.from_bytes(blob[pos:pos + 2], 'big')
            payload = bytes([blob[pos + 2]]) * count
            pos += 3
        records.append((offset, payload))
    if pos + 3 != len(blob):
        raise AssertionError('unexpected IPS trailer')
    return records

def apply_ips(image: bytes, blob: bytes) -> bytes:
    output = bytearray(image)
    for offset, payload in decode_ips(blob):
        memory_offset = offset - 256
        output[memory_offset:memory_offset + len(payload)] = payload
    return bytes(output)

def open_cpk(data: bytes, path: Path):
    path.write_bytes(data)
    archive = CPK(str(path))
    return (archive, {row['name']: row for row in archive.entries})

def font_pixels(glyph: tuple[int, int, bytes]) -> list[list[int]]:
    width, height, packed = glyph
    stride = (width + 7) // 8 * 8
    bytes_per_row = stride // 2
    rows: list[list[int]] = []
    for y in range(height):
        chunk = packed[y * bytes_per_row:(y + 1) * bytes_per_row]
        nibbles = [value for byte in chunk for value in (byte >> 4, byte & 15)]
        rows.append(nibbles[:stride])
    return rows

def verify_font_pair(source: bytes, output: bytes, mask: list[dict]) -> dict:
    before = uf_font.read_font(source)
    after = uf_font.read_font(output)
    if before.mapping != after.mapping:
        raise AssertionError('font map changed')
    if (before.header, before.prefix, before.footer) != (after.header, after.prefix, after.footer):
        raise AssertionError('font metadata or palette changed')
    selected = {record['codepoint'] for record in mask}
    if len(selected) != len(mask):
        raise AssertionError('duplicate glyph masks')
    selected_indices = {before.mapping[uf_font.utf8key(chr(codepoint))] for codepoint in selected}
    transparent = {index for index in range(16) if before.prefix[8 + index * 4 + 3] == 0}
    if not transparent:
        raise AssertionError('font has no transparent palette entry')
    pad = min(transparent)
    clipped = 0
    for index, (old_glyph, new_glyph) in enumerate(zip(before.glyphs, after.glyphs)):
        if index not in selected_indices:
            if old_glyph != new_glyph:
                raise AssertionError(('unselected glyph changed', index))
            continue
        old_width, old_height, _ = old_glyph
        new_width, new_height, _ = new_glyph
        if (old_width, old_height, new_width, new_height) != (48, 48, 42, 48):
            raise AssertionError(('unexpected selected glyph dimensions', index, old_glyph[:2], new_glyph[:2]))
        old_rows = font_pixels(old_glyph)
        new_rows = font_pixels(new_glyph)
        for old_row, new_row in zip(old_rows, new_rows):
            active = [x for x, value in enumerate(old_row[:48]) if value not in transparent]
            if active and (min(active) < 3 or max(active) >= 45):
                clipped += 1
                raise AssertionError(('visible pixels fall outside crop', index, min(active), max(active)))
            if new_row[:42] != old_row[3:45] or new_row[42:48] != [pad] * 6:
                raise AssertionError(('glyph pixel crop differs', index))
    return {'source_sha256': sha256(source), 'output_sha256': sha256(output), 'glyphs': len(after.glyphs), 'mapped_codepoints': len(after.mapping), 'han_glyphs_width_adjusted': len(selected), 'cell_before_px': [48, 48], 'cell_after_px': [42, 48], 'visible_ink_clipped_pixels': clipped, 'palette_mapping_font_metadata_unchanged': True}

def main() -> None:
    if not SOURCE_RELEASE.is_file() or not FINAL_RELEASE.is_file():
        raise FileNotFoundError('source or final release ZIP missing')
    with zipfile.ZipFile(SOURCE_RELEASE) as source_zip, zipfile.ZipFile(FINAL_RELEASE) as final_zip:
        if source_zip.testzip() is not None or final_zip.testzip() is not None:
            raise AssertionError('ZIP CRC failure')
        final_names = final_zip.namelist()
        if len(final_names) != len(set(final_names)):
            raise AssertionError('duplicate ZIP member')
        final_payloads = {name: final_zip.read(name) for name in final_names if not name.endswith('/')}
        sums = final_payloads['SHA256SUMS.txt'].decode('utf-8').splitlines()
        manifest = {line[66:]: line[:64] for line in sums if line}
        runtime_names = {name for name in final_payloads if name.startswith('atmosphere/')}
        if set(manifest) != runtime_names:
            raise AssertionError('runtime manifest coverage mismatch')
        for name, digest in manifest.items():
            if sha256(final_payloads[name]) != digest:
                raise AssertionError(('runtime hash mismatch', name))
        story_bytes = final_payloads[STORY_MEMBER]
        system_bytes = final_payloads[SYSTEM_MEMBER]
        source_story_bytes = source_zip.read(STORY_MEMBER)
        source_system_bytes = source_zip.read(SYSTEM_MEMBER)
        source_ips = source_zip.read(PATCH_MEMBER)
        final_ips = final_payloads[PATCH_MEMBER]
        text_audit = json.loads(final_payloads['TEXT_LAYOUT_FIX_AUDIT.json'].decode('utf-8'))
        source_wrap_audit = json.loads(source_zip.read('SOFT_WRAP_AUDIT.json').decode('utf-8'))
        final_wrap_audit = json.loads(final_payloads['SOFT_WRAP_AUDIT.json'].decode('utf-8'))
        font_audit = json.loads(final_payloads['FONT_BUILD_AUDIT.json'].decode('utf-8'))
        masks_data = json.loads((WORK / 'font_build_masks.json').read_text(encoding='utf-8-sig'))
        if story_bytes != source_story_bytes:
            raise AssertionError('story CPK changed from v1.0.3')
        if final_payloads['SOFT_WRAP_AUDIT.json'] != source_zip.read('SOFT_WRAP_AUDIT.json'):
            raise AssertionError('detailed v1.0.3 soft-wrap audit was not preserved')
        if final_wrap_audit != source_wrap_audit or final_wrap_audit.get('revision') != 'v1.0.3':
            raise AssertionError('detailed soft-wrap audit content changed')
        if text_audit['story']['source_sha256'] != sha256(story_bytes):
            raise AssertionError('story hash differs from layout audit')
        if text_audit['story']['output_sha256'] != sha256(story_bytes):
            raise AssertionError('story output hash differs from layout audit')
        with tempfile.TemporaryDirectory(prefix='sullyland_v104_readback_') as temp_name:
            temp = Path(temp_name)
            old_system, old_members = open_cpk(source_system_bytes, temp / 'source_SYSTEM.cpk')
            new_system, new_members = open_cpk(system_bytes, temp / 'final_SYSTEM.cpk')
            old_story, old_story_members = open_cpk(story_bytes, temp / 'final_STORY.cpk')
            try:
                if set(old_members) != set(new_members):
                    raise AssertionError('SYSTEM.cpk member set changed')
                changed_members = []
                for name in old_members:
                    old_raw = old_system.raw(old_members[name])
                    new_raw = new_system.raw(new_members[name])
                    if sha256(old_raw) != sha256(new_raw):
                        changed_members.append(name)
                if set(changed_members) != {'WINDOW/FONT/advfont.ffu', 'WINDOW/FONT/advfont2.ffu'}:
                    raise AssertionError(('unexpected SYSTEM.cpk member delta', changed_members))
                font_results = {}
                for filename in FONT_NAMES:
                    cpk_name = 'WINDOW/FONT/' + filename
                    old_raw = old_system.raw(old_members[cpk_name])
                    new_raw = new_system.raw(new_members[cpk_name])
                    mask_record = next((row for row in masks_data['records'] if row['font'] == filename))
                    result = verify_font_pair(old_raw, new_raw, mask_record['masks'])
                    report_row = font_audit['fonts'][filename]
                    if report_row['output_sha256'] != result['output_sha256']:
                        raise AssertionError(('FONT_BUILD_AUDIT output hash mismatch', filename))
                    if report_row['han_glyphs_added'] != 1075:
                        raise AssertionError(('original added-glyph count was overwritten', filename))
                    if report_row['han_glyphs_with_reduced_advance'] != result['han_glyphs_width_adjusted']:
                        raise AssertionError(('advance adjustment count mismatch', filename))
                    font_results[filename] = result
                story_dat = old_story.raw(old_story_members['SCRIPT/050.DAT'])
                dat_path = temp / '050.DAT'
                dat_path.write_bytes(story_dat)
                rows = stcm2.scan(str(dat_path))
                wrap_plan = json.loads((LAYOUT_V102 / 'wrap_plan.json').read_text(encoding='utf-8'))
                selected = next((row for row in wrap_plan['plans'] if row['file'] == '050.DAT' and row['offset'] == 1033380))
                original_rows = [row for row in rows if row[0] == selected['offset']]
                active_rows = [row for row in rows if row[2] == selected['wrapped']]
                if len(original_rows) != 1 or original_rows[0][2] != selected['original']:
                    raise AssertionError('source string record identity changed')
                if len(active_rows) != 1 or active_rows[0][2].count('#n') != 1:
                    raise AssertionError('wrapped text record missing or duplicated')
                valid_pointers = {row[0] - 12 for row in rows}
                _count, args, extra = wrap_builder.parse_commands(story_dat, '050.DAT', valid_pointers)
                reference_fields = [*args, *extra]
                wrapped_pointer = active_rows[0][0] - 12
                source_pointer = selected['offset'] - 12
                active_refs = [field for field in reference_fields if struct.unpack_from('<I', story_dat, field)[0] == wrapped_pointer]
                stale_refs = [field for field in reference_fields if struct.unpack_from('<I', story_dat, field)[0] == source_pointer]
                if not active_refs or stale_refs:
                    raise AssertionError(('active pointer verification failed', active_refs, stale_refs))
            finally:
                old_system.f.close()
                new_system.f.close()
                old_story.f.close()
        original_image = (LAYOUT / 'main_original.bin').read_bytes()
        baseline_image = apply_ips(original_image, source_ips)
        final_image = apply_ips(original_image, final_ips)
        if baseline_image != (LAYOUT / 'main_baseline_patched.bin').read_bytes():
            raise AssertionError('v1.0.3 IPS image does not match its NSO baseline')
        differences = [index for index, (old, new) in enumerate(zip(baseline_image, final_image)) if old != new]
        if differences != [2640529, 2640532, 2640533, 2640534, 2640535]:
            raise AssertionError(('unexpected executable byte delta', differences[:20]))
        if final_image[2640528:2640536] != bytes.fromhex('c00400111f2003d5'):
            raise AssertionError('final executable parser bytes differ')
    report = {'title': '[NS-JP] Sullyland Nursery Rhyme', 'revision': 'v1.0.4', 'release': str(FINAL_RELEASE), 'release_bytes': FINAL_RELEASE.stat().st_size, 'release_sha256': sha256(FINAL_RELEASE.read_bytes()), 'zip_members': len(final_names), 'zip_crc': 'PASS', 'duplicate_members': 0, 'runtime_manifest_payloads': len(manifest), 'manifest_hashes': 'PASS', 'story_cpk': {'sha256': sha256(story_bytes), 'unchanged_from_v1_0_3': True, 'active_soft_wrap': '#n retained and referenced by the display command', 'active_text_pointer': hex(wrapped_pointer), 'active_command_reference_fields': [hex(field) for field in active_refs], 'inactive_source_pointer_references': stale_refs}, 'system_cpk': {'sha256': sha256(system_bytes), 'members': len(old_members), 'changed_members': changed_members, 'all_other_members_unchanged': True, 'fonts': font_results}, 'ips': {'sha256': sha256(final_ips), 'changed_executable_bytes': len(differences), 'changed_byte_offsets': [hex(offset) for offset in differences], 'instruction_patch_range': ['0x284a90', '0x284a98'], 'replacement_bytes': final_image[2640528:2640536].hex(), 'all_other_executable_bytes_unchanged': True, 'cpu_marker_test': text_audit['soft_wrap_parser']['marker_test']}, 'runtime_tested': False, 'detailed_soft_wrap_audit': {'preserved_from_v1_0_3': True, 'revision': final_wrap_audit['revision'], 'statistics': final_wrap_audit['planner'], 'unresolved_layout_exceptions': len(final_wrap_audit['unresolved_layout_exceptions'])}}
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
