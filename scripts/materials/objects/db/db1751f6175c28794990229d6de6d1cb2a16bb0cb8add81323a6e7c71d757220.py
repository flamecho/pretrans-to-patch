"""Independent, title/version-locked readback of the final Sorayume ZIP.

Does not import the script/archive/font/IPS writers. Source containers for this
revision are uncompressed, so no writer codec is needed for reconstruction.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter, defaultdict
import hashlib
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import struct
import zipfile
from PIL import Image
WORK = Path(__file__).resolve().parent
TITLE = '0100E6A027760000'
BUILD = 'CE44BA2153B9F59F48BB1FBDB41B353A1E6EDA9F000000000000000000000000'
ROM = f'atmosphere/contents/{TITLE}/romfs/'
IPS = f'atmosphere/exefs_patches/Sorayume_ZH_v1.1.1/{BUILD}.ips'
ASSETS = [f'{s}.{e}' for s in ('SCRDATA', 'FONTDATA') for e in ('BIN', 'ARC')]
ASSETS += [f'omake/{n:02d}st.dat' for n in range(1, 9)]
CONTROL = re.compile('@GameFirst|@u[0-9A-Fa-f]{6}|@[r0y]|\\\\c|%s')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_json(name):
    return json.loads((WORK / name).read_text('utf-8'))

def unpack(index, data, final=False):
    assert index[:12] == b'LSDARC V.100'
    count = int.from_bytes(index[12:16], 'little')
    cursor, previous, result = (16, 0, {})
    for _ in range(count):
        packed, start, length, storage = struct.unpack_from('<4I', index, cursor)
        cursor += 16
        end = index.index(0, cursor)
        name = index[cursor:end].decode('cp932')
        cursor = end + 1
        assert name not in result and packed == 0
        assert previous <= start and 0 < length <= storage and (start + storage <= len(data))
        if final:
            assert start == previous and start % 2048 == 0 and (storage % 2048 == 0)
            assert not any(data[start + length:start + storage])
        result[name] = data[start:start + length]
        previous = start + storage
    assert cursor == len(index) and previous == len(data)
    return result

def instructions(data):
    assert data[:8] == b'SCR 2.00'
    pos, out = (16, [])
    while pos < len(data) - 1:
        start = pos
        op = int.from_bytes(data[pos:pos + 2], 'little')
        size = data[pos + 2]
        ident = int.from_bytes(data[pos + 3:pos + 5], 'little')
        assert 5 <= size <= 255 and pos + size <= len(data) - 1
        stop, pos, values = (pos + size, pos + 5, [])
        while pos < stop:
            kind = data[pos]
            pos += 1
            if kind == 3:
                end = data.index(0, pos, stop)
                value, pos = (data[pos:end], end + 1)
            else:
                width = {1: 4, 2: 2, 4: 2, 5: 4, 6: 2}[kind]
                value = data[pos:pos + width]
                assert len(value) == width
                pos += width
            values.append((kind, value))
        assert pos == stop
        out.append((start, op, ident, values, size))
    assert data[pos:] == b'\x00'
    return out

def decoder(font_proof):
    extended = {bytes.fromhex(r['code']): r['char'] for r in font_proof['extension']}

    def decode(data):
        pos, result = (0, [])
        while pos < len(data):
            b = data[pos]
            width = 2 if 129 <= b <= 159 or 224 <= b <= 252 else 1
            atom = data[pos:pos + width]
            assert len(atom) == width
            result.append(extended[atom] if atom in extended else atom.decode('cp932'))
            pos += width
        return ''.join(result)
    return decode

def paragraph_groups(text):
    rows = text.split('\r\n')
    groups, blanks, current = ([], [], [])
    for row in rows + ['']:
        if row.strip():
            current.append(row)
        else:
            if current:
                groups.append(''.join(current))
                current = []
            blanks.append(row)
    return (groups, blanks)

def glyph_index(native, code):
    if code < 128:
        return max(0, code - 32)
    if code < 256:
        return code - 64 if code <= 223 else None
    if code >= 39028:
        position = 851852
        n = 0
        while True:
            value = int.from_bytes(native[position:position + 2], 'little')
            if not value:
                return None
            if value == code:
                return 3776 + n
            n += 1
            position += 2
    if code >= 35072:
        adjusted = code - int(code & 255 >= 128)
        base = int.from_bytes(native[851832:851834], 'little')
        return (adjusted - 35072 >> 8) * 188 + (adjusted & 255) + base - 64 & 65535
    for n in range(24):
        first, last, index = struct.unpack_from('<3H', native, 851708 + n * 6)
        if first <= code <= last:
            return index + code - first
    return None

def box(index, cell):
    column = index % 16 + index // 1024 * 16
    row = index // 16 % 64
    return (column * cell, row * cell, (column + 1) * cell, (row + 1) * cell)

def apply_ips(original, patch):
    assert patch[:5] == b'IPS32'
    pos, ranges, image = (5, [], bytearray(original))
    while patch[pos:pos + 4] != b'EEOF':
        address = int.from_bytes(patch[pos:pos + 4], 'big')
        length = int.from_bytes(patch[pos + 4:pos + 6], 'big')
        pos += 6
        if length:
            blob = patch[pos:pos + length]
            pos += length
        else:
            count = int.from_bytes(patch[pos:pos + 2], 'big')
            blob = patch[pos + 2:pos + 3] * count
            pos += 3
        target = address - 256
        assert target >= 0 and target + len(blob) <= len(image)
        assert not ranges or target >= ranges[-1][1]
        image[target:target + len(blob)] = blob
        ranges.append((target, target + len(blob)))
    assert pos + 4 == len(patch)
    return (bytes(image), ranges)

def verify(package):
    report = {'runtime_tested': False, 'package': str(package), 'package_sha256': sha(package.read_bytes())}
    source = read_json('source_verification.json')
    fonts = read_json('fonts_ready/proof.json')
    decode = decoder(fonts)
    frozen = [json.loads(s) for s in (WORK / 'text_plan/frozen_records.jsonl').open(encoding='utf-8')]
    records = [json.loads(s) for s in (WORK / 'layout_ready/records.jsonl').open(encoding='utf-8')]
    assert len(records) == len(frozen) == 59469
    for row, original in zip(records, frozen):
        assert row['template'] == original['template']
        assert row['frozen_translation'] == original['frozen_translation']
        assert sha(row['frozen_translation'].encode('utf-8')) == row['frozen_sha256']
        if row['op'] == -1:
            assert row['text'].replace('\r\n', '') == row['template']
        else:
            assert row['text'].replace('\\n', '') == row['template'].replace('\\n', '')
            if row['op'] in (90, 252, 240, 268):
                assert CONTROL.findall(row['original']) == CONTROL.findall(row['text'])
    with zipfile.ZipFile(package) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) and z.testzip() is None
        assert all(('\\' not in n and (not n.startswith('/')) and all((p not in ('.', '..', '') for p in n.split('/'))) for n in names))
        runtime = {n for n in names if n.startswith('atmosphere/')}
        expected_runtime = {ROM + n for n in ASSETS} | {IPS}
        assert runtime == expected_runtime and len(runtime) == 13
        docs = {'安装说明.txt', '补译与验证说明.txt', 'manifest.json', 'SHA256SUMS.txt', 'licenses/ChillRoundF-OFL.txt', 'licenses/SourceHanSerif-OFL.txt', 'licenses/FONT_PROVENANCE.json'}
        assert set(names) == runtime | docs
        manifest = json.loads(z.read('manifest.json'))
        assert manifest['title_id'] == TITLE and manifest['build_id'] == BUILD and (manifest['content_version'] == 0)
        assert manifest['patch_version'] == '1.1.1'
        assert manifest['runtime_tested'] is False and set(manifest['files']) == runtime
        assert set(manifest['documentation_files']) == docs - {'manifest.json'}
        for name, details in manifest['documentation_files'].items():
            assert sha(z.read(name)) == details['sha256'] and len(z.read(name)) == details['bytes']
        for name, digest in manifest['audit_input_sha256'].items():
            assert sha((WORK / name).read_bytes()) == digest
        sums = {}
        for line in z.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, name = line.split('  ', 1)
            assert name not in sums
            sums[name] = digest
        assert set(sums) == runtime
        payload = {n: z.read(n) for n in runtime}
        for name, blob in payload.items():
            assert sha(blob) == sums[name] == manifest['files'][name]['sha256']
            assert len(blob) == manifest['files'][name]['bytes']
        for name in ASSETS:
            assert payload[ROM + name] == (WORK / 'payload_ready' / name).read_bytes()
            baseline = (WORK / 'resources' / name).read_bytes()
            assert sha(baseline) == source['romfs'][name]['sha256']
        for name in ('安装说明.txt', '补译与验证说明.txt'):
            assert 'runtime_tested: false' in z.read(name).decode('utf-8-sig')
        font_origin = json.loads(z.read('licenses/FONT_PROVENANCE.json'))
        for license_row, member in zip(font_origin['licenses'], ['licenses/ChillRoundF-OFL.txt', 'licenses/SourceHanSerif-OFL.txt']):
            assert sha(z.read(member)) == license_row['sha256']
    report['zip'] = {'status': 'PASS', 'runtime_files': len(runtime), 'document_and_license_files': len(docs), 'crc_duplicates_paths_hashes': 'PASS'}
    original_scripts = unpack((WORK / 'resources/SCRDATA.BIN').read_bytes(), (WORK / 'resources/SCRDATA.ARC').read_bytes())
    scripts = unpack(payload[ROM + 'SCRDATA.BIN'], payload[ROM + 'SCRDATA.ARC'], final=True)
    assert list(scripts) == list(original_scripts) and len(scripts) == 407
    plan = defaultdict(dict)
    for row in records:
        if row['op'] != -1:
            key = (row['offset'], row['operand'])
            assert key not in plan[row['script']] or plan[row['script']][key]['text'] == row['text']
            plan[row['script']][key] = row
    counts, maximum = (Counter(), 0)
    for name, current in scripts.items():
        original = original_scripts[name]
        before, after = (instructions(original), instructions(current))
        assert len(before) == len(after) and original[:16] == current[:16]
        seen = set()
        for old, new in zip(before, after):
            off, op, ident, values, size = old
            _, new_op, new_id, new_values, new_size = new
            assert (op, ident, len(values)) == (new_op, new_id, len(new_values))
            maximum = max(maximum, new_size)
            for oi, ((kind, value), (other_kind, other_value)) in enumerate(zip(values, new_values)):
                assert kind == other_kind
                key = (off, oi)
                if key in plan[name]:
                    row = plan[name][key]
                    assert kind == 3 and value.decode('cp932') == row['original']
                    assert decode(other_value) == row['text']
                    seen.add(key)
                    counts['planned_fields'] += 1
                    counts['changed_fields'] += other_value != value
                    if row.get('option_suffix'):
                        assert decode(other_value).endswith(row['option_suffix'])
                else:
                    assert value == other_value, (name, off, oi, value, other_value)
                    counts['untouched_string_operands' if kind == 3 else 'untouched_nontext_operands'] += 1
            counts['instructions'] += 1
        assert seen == set(plan[name])
        counts['changed_scripts'] += current != original
    assert counts['instructions'] == 224374 and counts['planned_fields'] == 57701
    assert counts['changed_scripts'] == 399
    report['scripts'] = {'status': 'PASS', 'scripts': 407, **counts, 'max_instruction_bytes': maximum, 'voice_resource_keys_branch_operands_ids_headers_trailing_nul_preserved': True}
    layout_counts = Counter()
    for row in records:
        if row['op'] not in (-1, 90, 252, 240):
            continue
        extra = row['op'] == -1
        lines = row['text'].split('\r\n' if extra else '\\n')
        flat = ''.join(lines)
        cuts, cursor = (set(), 0)
        for line in lines[:-1]:
            cursor += len(line)
            cuts.add(cursor)
        for number in re.finditer('[0-9０-９]+(?:[：:/．.][0-9０-９]+)*(?:[%％]|公里|分钟|小时|岁|点|米|个|年|月|日|号|级)?', flat):
            assert not any((number.start() < cut < number.end() for cut in cuts)), (row['script'], row.get('id'), row.get('line'), number[0])
            layout_counts['protected_numeric_expressions_checked'] += 1
        for line in lines:
            if extra:
                if line == '#':
                    continue
                width = sum((7 * 60 if c in '*@+' else 60 for c in line))
            else:
                literal = CONTROL.sub('', line)
                macro_count = len(re.findall('%s|@GameFirst', line))
                width = sum((28 if ord(c) < 128 else 58 for c in literal)) + macro_count * 7 * 58
                width += 2 if width else 0
            assert width <= row['surface']['width'], (row['script'], row.get('id'), width, line)
            layout_counts['lines_checked'] += 1
        if not extra:
            assert len(lines) * 66 - 6 <= row['surface']['height']
    report['layout'] = {'status': 'PASS', **layout_counts, 'flattened_wording_and_controls': 'PASS', 'name_storage_guard_per_slot': 7, 'guard_is_not_a_claim_about_ui_input_limit': True, 'source_metrics_cpu_proof_sha256': sha((WORK / 'native_layout_cpu_proof.json').read_bytes())}
    extras_report = {}
    for n in range(1, 9):
        filename = f'omake/{n:02d}st.dat'
        data = payload[ROM + filename]
        actual = decode(data)
        original = (WORK / 'resources' / filename).read_bytes().decode('cp932')
        paragraphs, blanks = paragraph_groups(actual)
        old_paragraphs, old_blanks = paragraph_groups(original)
        extra_rows = sorted([r for r in records if r['script'] == filename], key=lambda r: r['line'])
        assert len(paragraphs) == len(old_paragraphs) == len(extra_rows) and blanks == old_blanks
        for text, old_text, row in zip(paragraphs, old_paragraphs, extra_rows):
            assert text == row['template']
            assert re.findall('[*@+#]', text) == re.findall('[*@+#]', old_text)
        cursor, ascii_aliases = (0, 0)
        while cursor < len(data):
            b = data[cursor]
            if b in b'\r\n#*@+':
                cursor += 1
            else:
                assert 129 <= b <= 159 or 224 <= b <= 252, (filename, cursor, data[cursor:cursor + 8])
                atom = data[cursor:cursor + 2]
                assert len(atom) == 2
                ascii_aliases += atom.hex() in set(fonts['extra_ascii_encoding'].values())
                cursor += 2
        extras_report[filename] = {'paragraphs': len(paragraphs), 'hash_markers': actual.count('#'), 'ascii_carriers': ascii_aliases}
    assert sum((r['paragraphs'] for r in extras_report.values())) == 1768
    assert sum((r['hash_markers'] for r in extras_report.values())) == 49
    correction = next((r for r in records if r['script'] == 'omake/05st.dat' and r['line'] == 3))
    assert '药铺少爷' in correction['text'] and '药铺大小姐' not in correction['text']
    report['extras'] = {'status': 'PASS', 'files': extras_report, 'blank_separators_macro_and_page_order': 'PASS'}
    native = (WORK / 'main.flat').read_bytes()
    original_fonts = unpack((WORK / 'resources/FONTDATA.BIN').read_bytes(), (WORK / 'resources/FONTDATA.ARC').read_bytes())
    final_fonts = unpack(payload[ROM + 'FONTDATA.BIN'], payload[ROM + 'FONTDATA.ARC'], final=True)
    assert list(original_fonts) == list(final_fonts) == ['FONTMARU', 'FONTMIN', 'UNICODE_SJIS']
    font_counts = {}
    approval = read_json('previews/v4/font_approval_plan.json')
    approved_count = 0
    for face in approval['faces']:
        name, cell = (face['native_face'], face['cell'])
        before = Image.open(BytesIO(original_fonts[name])).convert('RGBA')
        after = Image.open(BytesIO(final_fonts[name])).convert('RGBA')
        proof = fonts['font_assets'][name]
        assert before.size == after.size == (112 * cell, 64 * cell)
        assert sha(final_fonts[name]) == proof['sha256']
        inverse = after.copy()
        for glyph in proof['glyphs']:
            region = box(glyph['index'], cell)
            tile = after.crop(region)
            assert sha(tile.tobytes()) == glyph['rgba_sha256']
            assert list(tile.getchannel('A').getbbox()) == glyph['alpha_bbox']
            inverse.paste(before.crop(region), region)
        assert inverse.tobytes() == before.tobytes()
        for sample in face['native_records']:
            assert sha(after.crop(box(sample['index'], cell)).tobytes()) == sample['rgba_sha256']
            approved_count += 1
        font_counts[name] = len(proof['glyphs'])
    assert approved_count == 20
    required = {c for r in records for c in r['template'] if ord(c) >= 32}
    native_ledger = read_json('native_translation_ledger.json')
    required.update((c for r in native_ledger if r.get('wording_frozen') for c in r['translation'] if ord(c) >= 32))
    assert required <= fonts['character_encoding'].keys()
    for char in required:
        code = bytes.fromhex(fonts['character_encoding'][char])
        assert glyph_index(native, int.from_bytes(code, 'big')) is not None
    unicode_blob = final_fonts['UNICODE_SJIS']
    assert unicode_blob.startswith(original_fonts['UNICODE_SJIS'])
    assert sha(unicode_blob) == fonts['unicode_table']['sha256']
    pos, table = (0, {})
    while pos < len(unicode_blob):
        stop = unicode_blob.index(0, pos)
        char = unicode_blob[pos:stop].decode('utf-8')
        pos = stop + 1
        stop = unicode_blob.index(0, pos)
        code, pos = (unicode_blob[pos:stop], stop + 1)
        assert len(char) == 1 and len(code) == 2 and (char not in table)
        table[char] = code
    assert len(table) == 7836
    for char in required:
        code = bytes.fromhex(fonts['character_encoding'][char])
        if len(code) == 2:
            assert table[char] == code
    report['fonts'] = {'status': 'PASS', 'changed_cells_by_face': font_counts, 'approved_samples_equal': approved_count, 'required_characters_covered': len(required), 'unicode_entries': len(table), 'all_undeclared_pixels_original': True}
    patched, ranges = apply_ips(native, payload[IPS])
    native_proof = read_json('native_ready/proof.json')
    nso = (WORK / 'main').read_bytes()
    assert sha(nso) == source['main_sha256'] == native_proof['source_nso_sha256']
    assert nso[64:96].hex().upper() == BUILD
    assert sha(patched) == native_proof['patched_flat_sha256']
    text_size = int.from_bytes(nso[24:28], 'little')
    assert native[:text_size] == patched[:text_size]
    inverse = bytearray(patched)
    active = {r['offset']: r for r in native_ledger if r.get('wording_frozen')}
    assert len(active) == len(native_proof['translations']) == 576
    for row in native_proof['translations']:
        src, dst = (row['source_offset'], row['destination'])
        expected = active[src]
        assert row['translation'] == expected['translation'] and row['source'] == expected['source']
        formats = re.compile('%(?:%|(?:[-+ #0]*\\d*(?:\\.\\d+)?[hlLzjt]*)[diuoxXfFeEgGaAcspn])')
        assert formats.findall(row['source']) == formats.findall(row['translation'])
        assert row['source'].count('\n') == row['translation'].count('\n')
        assert native[src:src + row['source_bytes']] == row['source'].encode('utf-8') + b'\x00'
        assert patched[dst:patched.index(0, dst)].decode('utf-8') == row['translation']
        inverse[src:src + row['source_bytes']] = native[src:src + row['source_bytes']]
        for ref in row['references']:
            if ref['kind'] == 'relr_pointer':
                field = ref['field']
                assert int.from_bytes(native[field:field + 8], 'little') == src
                assert int.from_bytes(patched[field:field + 8], 'little') == dst
                inverse[field:field + 8] = native[field:field + 8]
            else:
                assert src == dst
    assert inverse == native
    for row in native_ledger:
        if not row.get('wording_frozen'):
            raw = row['source'].encode(row['encoding']) + b'\x00'
            assert native[row['offset']:row['offset'] + len(raw)] == raw
            assert patched[row['offset']:row['offset'] + len(raw)] == raw
    encoding_proof = read_json('native_encoding_cpu_proof.json')
    assert encoding_proof['status'] == 'PASS' and encoding_proof['native_flat_sha256'] == sha(patched)
    assert encoding_proof['unicode_table_sha256'] == sha(unicode_blob)
    assert encoding_proof['required_characters_checked'] == len(fonts['character_encoding'])
    from verify_native_loader import check
    loader_readback = check(patched, payload[ROM + 'FONTDATA.BIN'], payload[ROM + 'FONTDATA.ARC'], unicode_blob)
    report['native'] = {'status': 'PASS', 'visible_strings': 576, 'ips_records': len(ranges), 'all_code_bytes_original': True, 'declared_edit_inverse': 'PASS', 'packaged_native_loader_cpu': loader_readback, 'complete_charset_encoding_cpu_hash_link': 'PASS', 'format_arguments_and_fixed_line_counts_preserved': True}
    baseline = {ROM + name: (WORK / 'resources' / name).read_bytes() for name in ASSETS}
    overlay = dict(baseline)
    overlay.update(payload)
    assert all((overlay[name] == blob for name, blob in payload.items()))
    restored = dict(overlay)
    restored.update(baseline)
    restored.pop(IPS)
    assert restored == baseline
    report['deployment_simulation'] = {'status': 'PASS', 'scope': 'isolated in-memory filesystem; exact copy whitelist and restore/remove operations', 'source_files_restored': len(baseline), 'native_delta_removed': 1, 'live_game_modified': False}
    report['status'] = 'PASS'
    return report
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    args = parser.parse_args()
    result = verify(args.package)
    (WORK / 'final_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k not in ('extras', 'native')}, ensure_ascii=False))
