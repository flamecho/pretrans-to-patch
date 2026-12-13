"""Independent Fire final-ISO/native-resource readback (no game launch).

No build modules are imported. This verifies bytes/indices/bitmaps, not boot/GPU.
"""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter
from datetime import datetime
from pathlib import Path
import argparse
import hashlib
import io
import json
import struct
import sys
WORK = Path(_ptp_config.value('input_f33417a70b'))
REPORT = Path(_ptp_config.value('input_c220df2759'))
SOURCE_DATA_SHA = '4c5bc93ca835610d740a86801c903947b90c42fac292eef2077b01ab270bd3bd'
EARTH_HALF_SHA = 'e792a569d3fd9fee238949f1e24e99b29efd0e23b524b3969e84f9a6ef01fe06'
FROZEN_SHA = '07e5e16f981665f7971a3daba90863f68750b9e80284f47a4d4b3331e72c6ec5'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def check(condition, message):
    if not condition:
        raise AssertionError(message)

def archive(blob):
    check(len(blob) >= 8, 'Short DATA')
    directory_size = struct.unpack_from('<I', blob)[0]
    check(directory_size == 86016 and directory_size <= len(blob), 'Unexpected Fire archive directory')
    rows = []
    for p in range(0, directory_size, 8):
        offset, size = struct.unpack_from('<II', blob, p)
        if offset == 3452816845 and size == 3452816845:
            check(bytes(blob[p:directory_size]) == b'\xcd' * (directory_size - p), 'Non-CD unused directory tail')
            break
        check(offset >= directory_size or offset == size == 0, f'Member {p // 8} points into directory')
        check(offset + size <= len(blob), f'Member {p // 8} out of bounds')
        check(offset % 2048 == 0, f'Member {p // 8} violates native offset>>11 contract')
        rows.append({'index': p // 8, 'offset': offset, 'size': size})
    check(len(rows) == 10723, 'Fire directory entry count changed')
    return (rows, directory_size)

def validate_spans(rows, allow_alias):
    spans = sorted(((r['offset'], r['offset'] + r['size'], r['index']) for r in rows if r['size']))
    aliases = []
    for previous, current in zip(spans, spans[1:]):
        if current[0] >= previous[1]:
            continue
        allowed = allow_alias and {previous[2], current[2]} == {127, 131} and (previous[:2] == current[:2])
        check(allowed, f'Unexpected overlap {previous} / {current}')
        aliases.append({'members': [previous[2], current[2]], 'offset': current[0], 'size': current[1] - current[0]})
    check(not allow_alias and (not aliases) or (allow_alias and len(aliases) == 1), 'Expected unique full-span127/131 alias')
    return aliases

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
            check(not record.file_flags & 128, f'Unsupported multi-extent ISO file {key}')
            result[key] = {'path': full, 'bytes': record.data_length, 'lba': record.extent_location()}
    return result

def iso_bytes(iso, path):
    stream = io.BytesIO()
    iso.get_file_from_iso_fp(stream, iso_path=path)
    return stream.getvalue()

def iso_digest(iso, path):
    stream = HashSink()
    iso.get_file_from_iso_fp(stream, iso_path=path)
    return (stream.size, stream.digest.hexdigest())

def verify(args):
    pinned = {}

    def document(name):
        p = REPORT / name
        data = p.read_bytes()
        pinned[p] = sha(data)
        return json.loads(data)
    build = document('resource-build.json')
    font = document('font-build.json')
    mapping = document('glyph-map.json')
    frozen = document('translation-frozen.json')
    layouts = document('translation-layout.json')
    check(pinned[REPORT / 'translation-frozen.json'] == FROZEN_SHA, 'Frozen wording changed')
    disc_checks = []
    if args.native:
        data = (WORK / 'build/native/DATA.DAT').read_bytes()
        eboot = (WORK / 'build/native/EBOOT.BIN').read_bytes()
        input_identity = {'mode': 'native_precheck', 'path': str(WORK / 'build/native')}
    else:
        import pycdlib
        intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
        source_iso = Path(intake['iso']['path'])
        check(file_sha(source_iso) == intake['iso']['sha256'], 'Reference original ISO hash changed')
        result_iso = pycdlib.PyCdlib()
        reference_iso = pycdlib.PyCdlib()
        result_iso.open(str(args.iso))
        reference_iso.open(str(source_iso))
        try:
            current = iso_inventory(result_iso)
            reference = iso_inventory(reference_iso)
            check(set(current) == set(reference), 'ISO file path set changed')
            data_key = '/PSP_GAME/USRDIR/DATA.DAT'
            eboot_key = '/PSP_GAME/SYSDIR/EBOOT.BIN'
            data = iso_bytes(result_iso, current[data_key]['path'])
            eboot = iso_bytes(result_iso, current[eboot_key]['path'])
            for key in sorted(set(current) - {data_key, eboot_key}):
                current_size, current_sha = iso_digest(result_iso, current[key]['path'])
                source_size, source_sha = iso_digest(reference_iso, reference[key]['path'])
                check((current_size, current_sha) == (source_size, source_sha), f'Unintended ISO-file change: {key}')
                disc_checks.append({'path': key, 'size': current_size, 'sha256': current_sha, 'unchanged': True})
            input_identity = {'mode': 'final_iso_readback', 'path': str(args.iso.resolve()), 'bytes': args.iso.stat().st_size, 'sha256': file_sha(args.iso), 'files': len(current), 'changed_file_paths': [data_key, eboot_key], 'unchanged_files': disc_checks, 'compatibility_policy': 'Internal content verified, no fixed whole-ISO size or hash requirement on the result.'}
        finally:
            result_iso.close()
            reference_iso.close()
    check(sha(data) == build['data_sha256'], 'Final DATA hash differs from frozen native build')
    check(sha(eboot) == build['eboot_sha256'], 'Final encrypted EBOOT hash differs from signed native build')
    check(eboot[:4] == b'~PSP', 'Final EBOOT is not a PSP executable container')
    source = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    check(sha(source) == SOURCE_DATA_SHA, 'Original extracted DATA hash changed')
    source_rows, source_directory = archive(source)
    result_rows, result_directory = archive(data)
    validate_spans(source_rows, False)
    aliases = validate_spans(result_rows, True)
    check(source_directory == result_directory, 'Directory size changed')
    changes = []
    members = []
    media = Counter()
    original_view = memoryview(source)
    current_view = memoryview(data)
    for old, new in zip(source_rows, result_rows):
        a = original_view[old['offset']:old['offset'] + old['size']]
        b = current_view[new['offset']:new['offset'] + new['size']]
        old_sha, new_sha = (sha(a), sha(b))
        changed = old_sha != new_sha
        if changed:
            changes.append(old['index'])
        else:
            check(old['size'] == new['size'], f"Unchanged member-size mismatch {old['index']}")
            signature = bytes(a[:4])
            if signature == b'RIFF':
                media['RIFF_audio'] += 1
            elif signature.startswith(b'PSMF'):
                media['PSMF_video'] += 1
            elif signature.startswith(b'xt.'):
                media['TX_image'] += 1
        members.append({'index': old['index'], 'original_offset': old['offset'], 'offset': new['offset'], 'original_size': old['size'], 'size': new['size'], 'original_sha256': old_sha, 'sha256': new_sha, 'content_changed': changed})
    check(changes == [1, 332], f'Unexpected changed members: {changes}')
    alias_record = members[131]
    check(alias_record['offset'] == members[127]['offset'] and alias_record['size'] == members[127]['size'], 'Missing127/131 alias')
    check(alias_record['sha256'] == members[127]['sha256'] == alias_record['original_sha256'], 'Alias content mismatch')
    check(alias_record['size'] == 131776, 'Unexpected alias size')
    check(bytes(original_view[source_rows[127]['offset']:source_rows[127]['offset'] + 8]) == b'xt.\x0000.1', 'Alias was not source TX image')
    member1 = result_rows[1]
    raw = data[member1['offset']:member1['offset'] + member1['size']]
    check(len(raw) <= 1728512, 'raw1 native partition overflow')
    check(sha(raw) == build['raw1_sha256'], 'raw1 build identity mismatch')
    main_offset = build['raw1_main_offset']
    main = raw[main_offset:main_offset + build['raw1_new_main_bytes']]
    check(main == (WORK / 'build/font/main.tx').read_bytes(), 'Final main font differs from baked payload')
    check(sha(main) == font['main_tx_sha256'], 'Main font manifest mismatch')
    relocated = build['raw1_relocated_parts']
    half_record = next((r for r in relocated if r['label'] == 'half_font'))
    half = raw[half_record['new_offset']:half_record['new_offset'] + half_record['size']]
    check(half == (WORK / 'build/font/ascii.tx').read_bytes(), 'Final half font differs from baked payload')
    check(sha(half) == font['half_tx_sha256'] == EARTH_HALF_SHA, 'Half TX differs from accepted Earth font')
    original_raw = bytes(original_view[source_rows[1]['offset']:source_rows[1]['offset'] + source_rows[1]['size']])
    for r in relocated:
        part = raw[r['new_offset']:r['new_offset'] + r['size']]
        check(len(part) == r['size'] and sha(part) == r['sha256'], f"Relocated raw1 payload failed: {r['label']}")
        if r['label'] != 'half_font':
            check(part == original_raw[r['old_offset']:r['old_offset'] + r['size']], f"Relocated non-font image changed: {r['label']}")
    check(raw[:131072] == (WORK / 'build/font/jis-unicode.bin').read_bytes(), 'JIS table differs from baked payload')
    check(sha(raw[:131072]) == font['jis_unicode_sha256'], 'JIS table manifest mismatch')
    map_offset = build['raw1_map_offset']
    listing = raw[map_offset:map_offset + build['raw1_map_bytes']]
    check(listing == (WORK / 'build/font/glyph-list.bin').read_bytes(), 'Final alias listing differs from baked payload')
    check(sha(listing) == font['glyph_list_sha256'] and listing[-1:] == b'\x00' and (b'\n' not in listing), 'Invalid contiguous alias listing')
    full = sorted(((char, record) for char, record in mapping.items() if ord(char) > 127), key=lambda pair: pair[1]['slot'])
    check(len(full) == 2427 == font['main_glyphs'], 'Main glyph count mismatch')
    check([record['slot'] for char, record in full] == list(range(2427)), 'Glyph slots not bijective')
    width, height, (palette_offset, colors) = texture(main)
    check([width, height] == [512, 2024], 'Main texture geometry mismatch')
    check([c[3] for c in colors] == list(range(0, 256, 17)), 'Main alpha palette changed')
    check(len(listing) == 2427 * 2 + 1, 'Alias listing length/count mismatch')
    glyph_ledger = []
    keys = []
    reverse = {}
    for char, record in full:
        slot = record['slot']
        code = bytes.fromhex(record['bytes'])
        check(len(code) == 2 and code not in reverse, 'Invalid/duplicate fullwidth alias')
        reverse[code] = char
        check(listing[slot * 2:slot * 2 + 2] == code, f'Alias listing slot differs: {char}')
        key = signed_key(code)
        keys.append(key)
        check(key == record['native_key'], f'Signed native alias key mismatch: {char}')
        check(struct.unpack_from('<H', raw, jis_index(code) * 2)[0] == ord(char), f'JIS Unicode alias mismatch: {char}')
        x, y = (slot % 28 * 18, slot // 28 * 18)
        check(x + 18 <= width and y + 18 <= height, 'Glyph outside texture')
        mask = scalar_mask(main, width, x, y, 18)
        check(sha(mask) == record['mask_sha256'], f'Native swizzle glyph differs: {char}')
        alpha = bytes((colors[index][3] for index in mask))
        check(char.isspace() or any(alpha), f'Blank required glyph: {char}')
        glyph_ledger.append({'char': char, 'slot': slot, 'bytes': code.hex(), 'mask_sha256': sha(mask), 'native_alpha_sha256': sha(alpha)})
    check(keys == sorted(set(keys)), 'Signed alias binary-search order invalid')
    half_width, half_height, (half_palette_offset, half_colors) = texture(half)
    half_glyphs = 0
    for char, record in font['halfwidth_records'].items():
        check(record['x'] + record['width'] <= half_width and record['y'] + 18 <= half_height, 'Half glyph outside TX')
        mask = scalar_mask(half, half_width, record['x'], record['y'], record['width'])
        check(sha(mask) == record['mask_sha256'], f'Accepted half glyph changed: {char}')
        check(char.isspace() or any((half_colors[i][3] for i in mask)), f'Blank half glyph: {char}')
        half_glyphs += 1

    def decode(raw_text):
        out = []
        cursor = 0
        while cursor < len(raw_text):
            byte = raw_text[cursor]
            if byte < 128:
                check(byte != 0, 'NUL inside message segment')
                out.append(chr(byte))
                cursor += 1
            else:
                code = raw_text[cursor:cursor + 2]
                check(code in reverse, f'Unknown message alias {code.hex()}')
                out.append(reverse[code])
                cursor += 2
        return ''.join(out)
    message = result_rows[332]
    pool_file = data[message['offset']:message['offset'] + message['size']]
    check(pool_file == (WORK / 'build/text/pct_mess.dat').read_bytes(), 'Final message member differs from constructed message pool')
    n, pad = struct.unpack_from('<II', pool_file)
    check((n, pad) == (11749, 0), 'Message pool header/count changed')
    base = 8 + n * 4
    ends = [0] + list(struct.unpack_from(f'<{n}I', pool_file, 8))
    check(ends == sorted(ends) and ends[-1] <= len(pool_file) - base, 'Invalid message end-offset table')
    frozen_messages = [r for r in frozen if r['kind'] == 'message']
    layout_messages = [r for r in layouts if r['kind'] == 'message']
    check([r['index'] for r in frozen_messages] == list(range(n + 1)), 'Frozen message identity mismatch')
    check([r['index'] for r in layout_messages] == list(range(n + 1)), 'Layout message identity mismatch')
    name_occurrences = 0
    for i in range(n):
        text = decode(pool_file[base + ends[i]:base + ends[i + 1]])
        check(text == layout_messages[i]['target_layout'], f'Message readback differs at {i}')
        check(text.replace('\n', '') == frozen_messages[i]['target_frozen'].replace('\n', ''), f'Layout changed frozen wording at {i}')
        check(text.count('『莉莉』') == frozen_messages[i]['target_frozen'].count('『莉莉』'), f'Name macro changed at {i}')
        name_occurrences += text.count('『莉莉』')
    padding = pool_file[base + ends[-1]:]
    check(padding == bytes(-ends[-1] % 4) and len(pool_file) % 4 == 0, 'Message terminal padding invalid')
    check(layout_messages[-1]['target_layout'] == frozen_messages[-1]['target_frozen'] == '', 'Terminal empty message changed')
    for before, after in zip(frozen, layouts):
        check(before['kind'] == after['kind'] and before['index'] == after['index'], 'Record identity changed')
        if before['kind'] == 'compiled_ui':
            check(before['target_frozen'] == after['target_layout'], 'Compiled UI frozen LF changed')
    for path, digest in pinned.items():
        check(file_sha(path) == digest, f'Audit input changed during verification: {path}')
    members_path = args.report.with_name(args.report.stem + '-members.json')
    members_path.write_text(json.dumps(members, ensure_ascii=False, indent=2), encoding='utf-8')
    glyphs_path = args.report.with_name(args.report.stem + '-glyphs.json')
    glyphs_path.write_text(json.dumps(glyph_ledger, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'success': True, 'verified_at': datetime.now().astimezone().isoformat(timespec='seconds'), 'input': input_identity, 'data_sha256': sha(data), 'eboot_sha256': sha(eboot), 'archive_entries': len(result_rows), 'changed_members': changes, 'unchanged_logical_members': len(result_rows) - len(changes), 'all_unchanged_media_identical': dict(media), 'allowed_exact_storage_aliases': aliases, 'all_other_nonzero_spans_disjoint': True, 'all_offsets_sector_aligned': True, 'script_members333_through370_identical': all((not members[i]['content_changed'] for i in range(333, 371))), 'raw1_bytes': len(raw), 'raw1_capacity': 1728512, 'raw1_relocated_parts_verified': len(relocated), 'main_glyphs_scalar_verified': len(full), 'halfwidth_cells_scalar_verified': half_glyphs, 'main_texture': [width, height], 'main_palette_offset': palette_offset, 'half_palette_offset': half_palette_offset, 'half_tx_identical_to_accepted_earth': True, 'all_aliases_sorted_bijective_and_jis_verified': True, 'message_slots': n + 1, 'nonempty_messages_decoded': n, 'dynamic_name_occurrences': name_occurrences, 'layout_flat_text_identical': True, 'terminal_padding_hex': padding.hex(), 'compiled_ui_frozen_lf_retained': True, 'members_evidence': {'path': str(members_path), 'sha256': file_sha(members_path)}, 'glyphs_evidence': {'path': str(glyphs_path), 'sha256': file_sha(glyphs_path)}, 'pinned_audit_input_sha256': {str(k): v for k, v in pinned.items()}, 'runtime_tested': False, 'scope': 'Independent static archive/text/native-TX-scalar readback only. Encrypted EBOOT identity checked; PSP decode/relocation/scalar execution has a separate verifier. This does not establish startup or GPU rendering.'}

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
