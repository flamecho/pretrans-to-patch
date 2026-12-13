"""Independent Water native/ISO readback; no game launch or builder imports."""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter
from datetime import datetime
from pathlib import Path
import argparse
import hashlib
import io
import json
import re
import struct
WORK = Path(_ptp_config.value('input_7bd49f845c'))
REPORT = Path(_ptp_config.value('input_555ea169a9'))
FROZEN_SHA = 'b445e36a5e1b569d520197600bdf94caf1d6bf032a235637671ccbc63d77ad7c'
SOURCE_DATA_SHA = '7b7fc4e3c181ce00bb793355c2f97ecefd81ad403699013f022598f9301b442f'
EARTH_HALF_SHA = 'e792a569d3fd9fee238949f1e24e99b29efd0e23b524b3969e84f9a6ef01fe06'

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def file_sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def check(condition, message):
    if not condition:
        raise AssertionError(message)

def texture(blob):
    check(blob[:8] == b'xt.\x0000.1', 'Not native TX')
    check(struct.unpack_from('<H', blob, 8)[0] == 4, 'Not native TX4')
    width, height = struct.unpack_from('<HH', blob, 22)
    check(width % 32 == 0 and height % 8 == 0, 'Unsupported swizzle geometry')
    end = 48 + width * height // 2
    check(end + 64 <= len(blob), 'Short TX pixels/palette')
    tail = blob[end:]
    palettes = []
    for offset in range(len(tail) - 63):
        colors = [tuple(tail[offset + i * 4:offset + i * 4 + 4]) for i in range(16)]
        if all((c[:3] == (255, 255, 255) for c in colors)) and colors[0][3] == 0 and (colors[-1][3] == 255) and all((colors[i][3] < colors[i + 1][3] for i in range(15))):
            palettes.append((end + offset, colors))
    check(len(palettes) == 1, 'Ambiguous/missing native alpha palette')
    return (width, height, palettes[0])

def scalar_mask(blob, texture_width, x, y, width, height=18):
    result = bytearray()
    row_bytes = texture_width // 2
    for py in range(y, y + height):
        for px in range(x, x + width):
            byte_x = px // 2
            address = 48 + py // 8 * (row_bytes * 8) + byte_x // 16 * 128 + py % 8 * 16 + byte_x % 16
            value = blob[address]
            result.append(value >> 4 if px & 1 else value & 15)
    return bytes(result)

def signed_key(code):
    a, b = code
    return ((a - 256 if a >= 128 else a) << 8) + (b - 256 if b >= 128 else b)

def jis_index(code):
    a, b = code
    row = (a - (129 if a < 160 else 193)) * 2 + 33
    if b >= 159:
        row += 1
        cell = b - 126
    else:
        cell = b - (32 if b > 127 else 31)
    return row << 8 | cell

class HashSink:

    def __init__(self):
        self.digest = hashlib.sha256()
        self.size = 0

    def write(self, data):
        self.digest.update(data)
        self.size += len(data)
        return len(data)

    def flush(self):
        return None

def iso_inventory(iso):
    result = {}
    for root, dirs, files in iso.walk(iso_path='/'):
        for name in files:
            full = root.rstrip('/') + '/' + name
            key = full.split(';')[0].upper()
            check(key not in result, 'Duplicate case/version-normalized ISO path')
            record = iso.get_record(iso_path=full)
            result[key] = {'path': full, 'first_extent_bytes': record.data_length, 'lba': record.extent_location(), 'multi_extent': bool(record.file_flags & 128)}
    return result

def iso_bytes(iso, path):
    stream = io.BytesIO()
    iso.get_file_from_iso_fp(stream, iso_path=path)
    return stream.getvalue()

def iso_digest(iso, path):
    stream = HashSink()
    iso.get_file_from_iso_fp(stream, iso_path=path)
    return (stream.size, stream.digest.hexdigest())

def archive(blob):
    check(len(blob) >= 116736, 'Short Water DATA')
    first = struct.unpack_from('<I', blob)[0]
    check(first == 116736, 'Water archive table length changed')
    rows = []
    for i in range(14592):
        offset, size = struct.unpack_from('<II', blob, i * 8)
        check(offset == size == 0 or (offset >= first and offset % 2048 == 0), f'Unsafe native offset at {i}')
        check(offset + size <= len(blob), f'Out-of-bounds member {i}')
        rows.append({'index': i, 'offset': offset, 'size': size})
    check(all((row['offset'] == row['size'] == 0 for row in rows[14438:])), '154 original empty terminal slots changed')
    spans = sorted(((row['offset'], row['offset'] + row['size'], row['index']) for row in rows if row['size']))
    aliases = []
    for previous, current in zip(spans, spans[1:]):
        if current[0] >= previous[1]:
            continue
        check(previous[:2] == current[:2] and {previous[2], current[2]} == {9548, 10792}, f'Unsafe DATA overlap {previous}/{current}')
        aliases.append({'members': [previous[2], current[2]], 'offset': current[0], 'bytes': current[1] - current[0]})
    return (rows, aliases)

def common_pak(blob):
    count = struct.unpack_from('<I', blob)[0]
    check(count == 25 and len(blob) >= 224, 'Unexpected common PAK header')
    rows = []
    for i in range(count):
        word = 4 + i * 4
        offset = word + struct.unpack_from('<I', blob, word)[0]
        size = struct.unpack_from('<I', blob, 4 + count * 4 + i * 4)[0]
        check(offset >= 224 and offset % 32 == 0 and (offset + size <= len(blob)), f'Invalid PAK part {i}')
        rows.append({'index': i, 'offset': offset, 'size': size, 'data': blob[offset:offset + size]})
    spans = sorted(((r['offset'], r['offset'] + r['size']) for r in rows if r['size']))
    check(all((a[1] <= b[0] for a, b in zip(spans, spans[1:]))), 'PAK parts overlap')
    return rows

def typed_shared(blob):
    n, cols = struct.unpack_from('<II', blob)
    check((n, cols) == (209, 2), 'Shared message table shape changed')
    check(struct.unpack_from('<II', blob, 8) == (0, 2), 'Shared table field types changed')
    rows = []
    for i in range(n):
        word = 16 + 4 * i
        row = word + struct.unpack_from('<I', blob, word)[0]
        check(16 + 4 * n <= row and row + 8 <= len(blob), f'Shared row {i} out of bounds')
        text_at = row + struct.unpack_from('<I', blob, row)[0]
        attr_at = row + 4 + struct.unpack_from('<I', blob, row + 4)[0]
        check(row + 8 <= text_at < len(blob) and attr_at + 4 <= len(blob), f'Shared row {i} field out of bounds')
        text_end = blob.index(0, text_at)
        check(text_end < attr_at, f'Shared row {i} text reaches attribute')
        rows.append((blob[text_at:text_end], struct.unpack_from('<I', blob, attr_at)[0]))
    return rows

def verify(args):
    pinned = {}

    def document(name):
        path = REPORT / name
        data = path.read_bytes()
        pinned[path] = sha(data)
        return json.loads(data)
    build = document('resource-build.json')
    font = document('font-build.json')
    mapping = document('glyph-map.json')
    frozen = document('translation-frozen.json')
    layouts = document('translation-layout.json')
    native_config = document('agent_native/native-config.json')
    text_audit = document('agent_text/layout-build-audit.json')
    check(pinned[REPORT / 'translation-frozen.json'] == FROZEN_SHA, 'Water wording baseline changed')
    check(pinned[REPORT / 'glyph-map.json'] == text_audit['glyph_map_sha256'], 'Layout/font mapping binding changed')
    source = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    check(sha(source) == SOURCE_DATA_SHA, 'Original DATA changed')
    original_elf = (WORK / 'original/EBOOT.elf').read_bytes()
    check(sha(original_elf) == native_config['original_elf_sha256'], 'Original ELF changed')
    cpu_report = document('agent_native/final-native-verification.json')
    check(cpu_report['status'] == 'PASS_STATIC_NATIVE_AND_ISOLATED_CPU' and cpu_report['runtime_tested'] is False, 'Native CPU report is incomplete')
    cpu_hashes = cpu_report['input_hashes']
    ui_layout = document('agent_native/translation-ui-layout.json')
    check(cpu_hashes['resource_build'] == pinned[REPORT / 'resource-build.json'], 'Native CPU resource-build binding differs')
    check(cpu_hashes['font_map'] == pinned[REPORT / 'glyph-map.json'], 'Native CPU font-map binding differs')
    check(cpu_hashes['messages'] == text_audit['message_sha256'], 'Native CPU message binding differs')
    check(cpu_hashes['ui_layout'] == pinned[REPORT / 'agent_native/translation-ui-layout.json'], 'Native CPU UI-layout binding differs')
    if args.native:
        data = (WORK / 'build/native/DATA.DAT').read_bytes()
        eboot = (WORK / 'build/native/EBOOT.BIN').read_bytes()
        input_identity = {'mode': 'native_readback', 'path': str(WORK / 'build/native')}
    else:
        import pycdlib
        intake = document('source-intake.json')
        source_iso = Path(intake['iso']['path'])
        check(file_sha(source_iso) == intake['iso']['sha256'], 'Reference original ISO changed')
        current_iso = pycdlib.PyCdlib()
        reference_iso = pycdlib.PyCdlib()
        current_iso.open(str(args.iso))
        reference_iso.open(str(source_iso))
        disc_checks = []
        try:
            current = iso_inventory(current_iso)
            reference = iso_inventory(reference_iso)
            check(set(current) == set(reference), 'ISO normalized internal path set changed')
            data_key = '/PSP_GAME/USRDIR/DATA.DAT'
            eboot_key = '/PSP_GAME/SYSDIR/EBOOT.BIN'
            data = iso_bytes(current_iso, current[data_key]['path'])
            eboot = iso_bytes(current_iso, current[eboot_key]['path'])
            for key in sorted(set(current) - {data_key, eboot_key}):
                now = iso_digest(current_iso, current[key]['path'])
                before = iso_digest(reference_iso, reference[key]['path'])
                check(now == before, f'Unintended ISO file change: {key}')
                disc_checks.append({'path': key, 'bytes': now[0], 'sha256': now[1], 'unchanged': True})
            check(len(data) == len(source), 'DATA length changed')
            check(len(eboot) == reference[eboot_key]['first_extent_bytes'], 'EBOOT length changed')
            input_identity = {'mode': 'final_iso_readback', 'path': str(args.iso.resolve()), 'bytes': args.iso.stat().st_size, 'sha256': file_sha(args.iso), 'files': len(current), 'unchanged_files': disc_checks, 'changed_file_paths': [data_key, eboot_key], 'reader': 'Independent pycdlib logical extraction; final raw range comparison is separately performed by packaging checker.'}
        finally:
            current_iso.close()
            reference_iso.close()
    check(sha(data) == build['data_sha256'], 'DATA differs from declared final native hash')
    check(sha(eboot) == build['eboot_sha256'] and eboot[:4] == b'~PSP', 'EBOOT differs from final PSP wrapper')
    edited_elf = (WORK / 'build/native/EBOOT.edited.elf').read_bytes()
    check(sha(edited_elf) == build['eboot_elf_sha256'], 'Native ELF report binding changed')
    check((cpu_hashes['data'], cpu_hashes['eboot'], cpu_hashes['elf']) == (sha(data), sha(eboot), sha(edited_elf)), 'Native CPU is bound to different final resource bytes')
    check(cpu_report['elf']['elf_sha256'] == sha(edited_elf) and cpu_report['elf']['encrypted_sha256'] == sha(eboot), 'Native CPU encrypted/decrypted ELF identity differs')
    check(len(data) == len(source) == 250888192, 'DATA size changed')
    source_rows, source_aliases = archive(source)
    result_rows, result_aliases = archive(data)
    check(not source_aliases and len(result_aliases) == 1, 'Expected exactly one proved final full-file alias')
    old_view = memoryview(source)
    new_view = memoryview(data)
    members = []
    changes = []
    media = Counter()
    for old, new in zip(source_rows, result_rows):
        a = old_view[old['offset']:old['offset'] + old['size']]
        b = new_view[new['offset']:new['offset'] + new['size']]
        old_sha, new_sha = (sha(a), sha(b))
        changed = old_sha != new_sha
        if changed:
            changes.append(old['index'])
        else:
            check(old['size'] == new['size'], f"Unchanged member size drift {old['index']}")
            signature = bytes(a[:4])
            if signature == b'RIFF':
                media['RIFF_audio'] += 1
            elif signature.startswith(b'PSMF'):
                media['PSMF_video'] += 1
            elif signature.startswith(b'xt.'):
                media['TX_image'] += 1
        if old['index'] not in (18, 19, 9548):
            check(old['offset'] == new['offset'], f"Unintended archive relocation {old['index']}")
        members.append({'index': old['index'], 'original_offset': old['offset'], 'offset': new['offset'], 'original_size': old['size'], 'size': new['size'], 'original_sha256': old_sha, 'sha256': new_sha, 'content_changed': changed})
    check(changes == [2, 17, 506], f'Unexpected changed logical members: {changes}')
    check(members[9548]['original_sha256'] == members[10792]['original_sha256'] == members[9548]['sha256'], 'Shared voice alias did not originate as identical complete files')
    check(members[9548]['offset'] == members[10792]['offset'] and members[9548]['size'] == members[10792]['size'] == 519800, 'Shared voice alias has wrong span')
    for index in (18, 19):
        row = members[index]
        check(not row['content_changed'], f'Relocated part {index} changed')
        check(source_rows[9548]['offset'] <= row['offset'] and row['offset'] + row['size'] <= source_rows[9549]['offset'], 'Relocated resource escaped proved duplicate voice allocation')

    def member(rows, blob, index):
        row = rows[index]
        return blob[row['offset']:row['offset'] + row['size']]
    old_parts = common_pak(member(source_rows, source, 17))
    parts = common_pak(member(result_rows, data, 17))
    part_changes = [i for i, (old, new) in enumerate(zip(old_parts, parts)) if old['data'] != new['data']]
    check(part_changes == [0, 1, 2, 3], f'Unintended common PAK changes {part_changes}')
    jis_table, listing, main, half = [parts[i]['data'] for i in range(4)]
    check(len(jis_table) == 131072 and sha(jis_table) == font['jis_unicode_sha256'], 'Final JIS table differs')
    check(sha(listing) == font['glyph_list_sha256'] and listing[-1:] == b'\x00' and (listing.count(b'\x00') == 1), 'Final native glyph list differs')
    check(sha(main) == font['main_tx_sha256'] and len(main) == font['main_tx_bytes'], 'Final main TX differs')
    check(sha(half) == font['half_tx_sha256'] == EARTH_HALF_SHA, 'Half TX differs from accepted series font')
    full = sorted(((char, r) for char, r in mapping.items() if ord(char) > 127), key=lambda pair: pair[1]['slot'])
    check(len(full) == 2359 == font['main_glyphs'], 'Main glyph count differs')
    check([r['slot'] for char, r in full] == list(range(len(full))), 'Font slots are not bijective')
    lines = listing[:-1].split(b'\n')
    check(len(lines) == (len(full) + 27) // 28 and all((len(line) == 56 for line in lines[:-1])), 'Native glyph list LF positions invalid')
    check(len(lines[-1]) == ((len(full) - 1) % 28 + 1) * 2, 'Last glyph-list row length invalid')
    contiguous = b''.join(lines)
    check(len(contiguous) == len(full) * 2, 'Glyph list logical count differs')
    width, height, (palette_offset, colors) = texture(main)
    check([width, height] == [512, 2024], 'Main font geometry differs')
    check([c[3] for c in colors] == list(range(0, 256, 17)), 'Main alpha palette differs')
    old_w, old_h, _ = texture(old_parts[2]['data'])
    check(main[48 + width * height // 2:] == old_parts[2]['data'][48 + old_w * old_h // 2:], 'Original full font palette/footer changed')
    glyph_ledger = []
    keys = []
    reverse = {}
    patched_jis = set()
    for char, r in full:
        slot = r['slot']
        code = bytes.fromhex(r['bytes'])
        check(len(code) == 2 and code not in reverse, 'Duplicate or invalid alias')
        reverse[code] = char
        check(contiguous[slot * 2:slot * 2 + 2] == code, f'Alias listing slot differs: {char}')
        key = signed_key(code)
        keys.append(key)
        check(key == r['native_key'], f'Signed native key differs: {char}')
        at = jis_index(code) * 2
        check(0 <= at < 131071 and struct.unpack_from('<H', jis_table, at)[0] == ord(char), f'JIS Unicode alias mismatch: {char}')
        patched_jis.update((at, at + 1))
        x, y = (slot % 28 * 18, slot // 28 * 18)
        check(x + 18 <= width and y + 18 <= height, 'Glyph lies outside texture')
        mask = scalar_mask(main, width, x, y, 18)
        check(sha(mask) == r['mask_sha256'], f'Native swizzle glyph differs: {char}')
        alpha = bytes((colors[index][3] for index in mask))
        check(char.isspace() or any(alpha), f'Blank required glyph: {char}')
        glyph_ledger.append({'char': char, 'slot': slot, 'bytes': code.hex(), 'mask_sha256': sha(mask), 'native_alpha_sha256': sha(alpha)})
    check(keys == sorted(set(keys)), 'Signed alias binary-search order invalid')
    check(all((a == b or i in patched_jis for i, (a, b) in enumerate(zip(old_parts[0]['data'], jis_table)))), 'Unrelated JIS entries changed')
    half_width, half_height, (half_palette_offset, half_colors) = texture(half)
    for char, r in font['halfwidth_records'].items():
        check(r['x'] + r['width'] <= half_width and r['y'] + 18 <= half_height, 'Half glyph outside TX')
        mask = scalar_mask(half, half_width, r['x'], r['y'], r['width'])
        check(sha(mask) == r['mask_sha256'], f'Accepted half glyph changed: {char}')
        check(char.isspace() or any((half_colors[i][3] for i in mask)), f'Blank half glyph: {char}')
    keyboard = []
    for address, length in native_config['keyboard_ranges']:
        raw = original_elf[192 + address:192 + address + length]
        check(edited_elf[192 + address:192 + address + length] == raw, 'Original keyboard bytes changed')
        text = raw.decode('cp932')
        for char in text:
            if ord(char) > 127:
                check(bytes.fromhex(mapping[char]['bytes']) == char.encode('cp932'), f'Keyboard alias changed for {char}')
        keyboard.append({'address': address, 'bytes': length, 'sha256': sha(raw), 'characters': len(text)})

    def decode(raw_text):
        out = []
        cursor = 0
        while cursor < len(raw_text):
            if raw_text[cursor] < 128:
                check(raw_text[cursor] != 0, 'NUL inside message segment')
                out.append(chr(raw_text[cursor]))
                cursor += 1
            else:
                code = raw_text[cursor:cursor + 2]
                check(code in reverse, f'Unknown text alias {code.hex()}')
                out.append(reverse[code])
                cursor += 2
        return ''.join(out)
    pool_file = member(result_rows, data, 506)
    check(sha(pool_file) == text_audit['message_sha256'], 'Final message file differs from independently checked layout')
    n, pad = struct.unpack_from('<II', pool_file)
    check((n, pad) == (10238, 0), 'Message pool shape changed')
    base = 8 + n * 4
    ends = [0] + list(struct.unpack_from(f'<{n}I', pool_file, 8))
    check(ends == sorted(ends) and ends[-1] <= len(pool_file) - base, 'Invalid message end offsets')
    frozen_messages = [r for r in frozen if r['kind'] == 'message']
    layout_messages = [r for r in layouts if r['kind'] == 'message']
    check([r['index'] for r in frozen_messages] == [r['index'] for r in layout_messages] == list(range(n + 1)), 'Message identity changed')
    names = 0
    row_counts = Counter()
    for i in range(n):
        text = decode(pool_file[base + ends[i]:base + ends[i + 1]])
        check(text == layout_messages[i]['target_layout'], f'Final message differs at {i}')
        check(text.replace('\n', '') == frozen_messages[i]['target_frozen'].replace('\n', ''), f'Layout changed wording at {i}')
        count = text.count('『莉莉』')
        check(count == frozen_messages[i]['source'].count('『リリー』'), f'Dynamic-name count changed at {i}')
        check(not re.search('[@%]', text), f'Unexpected source-absent control at {i}')
        names += count
        row_counts[text.count('\n') + 1] += 1
    check(names == 631, 'Global dynamic-name count changed')
    padding = pool_file[base + ends[-1]:]
    check(padding == bytes(-ends[-1] % 4) and len(pool_file) % 4 == 0, 'Invalid message pool tail')
    check(layout_messages[-1]['target_layout'] == frozen_messages[-1]['target_frozen'] == '', 'Empty tail slot changed')
    shared = typed_shared(member(result_rows, data, 2))
    old_shared = typed_shared(member(source_rows, source, 2))
    ui_frozen = [r for r in frozen if r['kind'] == 'shared_visible_candidate']
    ui_layout = [r for r in layouts if r['kind'] == 'shared_visible_candidate']
    check([r['index'] for r in ui_frozen] == [r['index'] for r in ui_layout] == list(range(209)), 'Shared UI identity changed')
    ui_controls = re.compile('@(?:#[0-9a-fA-F]{6}|\\d{2}|[A-Z]{2})|%[sd]')
    for i, ((raw, attribute), frozen_row, layout_row) in enumerate(zip(shared, ui_frozen, ui_layout)):
        text = decode(raw)
        check(text == layout_row['target_layout'], f'Shared UI mismatch at {i}')
        check(text.replace('\n', '') == frozen_row['target_frozen'].replace('\n', ''), f'Shared UI frozen words changed at {i}')
        check(attribute == frozen_row['attribute'] == old_shared[i][1], f'Shared UI attribute changed at {i}')
        check(ui_controls.findall(text) == ui_controls.findall(frozen_row['source']), f'Shared UI controls changed at {i}')
    check(decode(shared[0][0]) == '『莉莉』' and decode(shared[28][0]) == '莉莉', 'Dynamic/default name library entries changed')
    for path, digest in pinned.items():
        check(file_sha(path) == digest, f'Audit input drifted during verification: {path}')
    members_path = args.report.with_name(args.report.stem + '-members.json')
    glyphs_path = args.report.with_name(args.report.stem + '-glyphs.json')
    members_path.write_text(json.dumps(members, ensure_ascii=False, indent=2), encoding='utf-8')
    glyphs_path.write_text(json.dumps(glyph_ledger, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'success': True, 'verified_at': datetime.now().astimezone().isoformat(timespec='seconds'), 'input': input_identity, 'data_sha256': sha(data), 'eboot_sha256': sha(eboot), 'elf_sha256': sha(edited_elf), 'archive_entries': len(result_rows), 'changed_members': changes, 'unchanged_logical_members': len(result_rows) - len(changes), 'unchanged_media': dict(media), 'exact_storage_aliases': result_aliases, 'unchanged_resources_relocated': [18, 19], 'all_other_nonzero_spans_disjoint': True, 'all_offsets_sector_aligned': True, 'common_parts': len(parts), 'changed_common_parts': part_changes, 'main_glyphs_scalar_verified': len(full), 'halfwidth_cells_scalar_verified': len(font['halfwidth_records']), 'main_texture': [width, height], 'main_palette_offset': palette_offset, 'half_palette_offset': half_palette_offset, 'half_tx_identical_to_accepted_series': True, 'all_aliases_sorted_bijective_and_jis_verified': True, 'keyboard_records': keyboard, 'message_slots': n + 1, 'nonempty_messages_decoded': n, 'dynamic_name_occurrences': names, 'row_count_distribution': dict(row_counts), 'layout_flat_text_identical': True, 'terminal_padding_hex': padding.hex(), 'shared_ui_rows_decoded': len(shared), 'shared_ui_attributes_controls_and_flat_text_preserved': True, 'default_and_dynamic_name_source_proved': True, 'native_cpu_report_present': True, 'native_cpu_same_resource_hashes_bound': True, 'native_cpu_report_sha256': pinned[REPORT / 'agent_native/final-native-verification.json'], 'cpu_report_note': 'Completed same-resource-hash native CPU report bound to current DATA, encrypted EBOOT, edited ELF, message file, UI layout and glyph map; no repeated CPU execution here.', 'members_evidence': {'path': str(members_path), 'sha256': file_sha(members_path)}, 'glyphs_evidence': {'path': str(glyphs_path), 'sha256': file_sha(glyphs_path)}, 'pinned_audit_input_sha256': {str(k): v for k, v in pinned.items()}, 'runtime_tested': False, 'scope': 'Independent static ISO/archive/PAK/text/native-TX scalar readback. No game, emulator, GPU or audio run.'}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--iso', type=Path)
    mode.add_argument('--native', action='store_true')
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    args.report = args.report.resolve()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = verify(args)
    except Exception as error:
        result = {'success': False, 'error_type': type(error).__name__, 'error': str(error), 'runtime_tested': False}
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        raise
    args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k not in ('pinned_audit_input_sha256', 'input')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
