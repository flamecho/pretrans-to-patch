"""Read exact staged or ZIP-extracted payloads independently of builders."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import argparse
import sys
import json
import struct
import hashlib
import re
from collections import Counter
from functools import lru_cache
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from audit_yamiiro import pak, instructions
from yamiiro_address_audit import fields
from coverage_preflight import script_fields, voice_fields
import yamiiro_cz_font as cz
from build_font_preview import FACES, SAMPLE
TITLE = '010024F024250000'
BUILD = json.loads((WORK / 'source_identity.json').read_text('utf-8'))['build_id']
BASE = WORK / f'baseline/atmosphere/contents/{TITLE}/romfs'
SIZES = [16, 24, 37, 38, 40, 42, 44, 46, 48, 49, 50, 52, 56]
CLOSE = set('，。！？；：、,.!?;:）)]｝}】〕〉》」』”’％%·')
OPEN = set('（([｛{【〔〈《「『“‘')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def member(blob, name):
    directory = pak(blob)
    start, amount = directory['entries'][directory['names'].index(name)]
    return blob[start:start + amount]

def flatten(text):
    return text.replace('\n', '')

def record_key(row):
    return (row['member'], row.get('instruction'), row['kind'], row.get('id'))

def apply_classic_ips(source, patch):
    assert patch[:5] == b'PATCH'
    output = bytearray(source)
    cursor = 5
    occupied = set()
    while patch[cursor:cursor + 3] != b'EOF':
        at = int.from_bytes(patch[cursor:cursor + 3], 'big') - 256
        amount = int.from_bytes(patch[cursor + 3:cursor + 5], 'big')
        cursor += 5
        if amount:
            payload = patch[cursor:cursor + amount]
            assert len(payload) == amount
            cursor += amount
        else:
            amount = int.from_bytes(patch[cursor:cursor + 2], 'big')
            payload = patch[cursor + 2:cursor + 3] * amount
            cursor += 3
        assert 0 <= at < at + amount <= len(source)
        assert not occupied.intersection(range(at, at + amount))
        occupied.update(range(at, at + amount))
        output[at:at + amount] = payload
    assert cursor + 3 == len(patch)
    return bytes(output)

def verify_scripts(root):
    source = (BASE / 'SCRIPT.PAK').read_bytes()
    output = (root / 'SCRIPT.PAK').read_bytes()
    frozen = json.loads((WORK / 'scripts_ready/frozen_wording.json').read_text('utf-8'))
    actual = script_fields(root / 'SCRIPT.PAK')
    targets = {record_key(r): r for r in actual}
    assert len(targets) == len(actual) == len(frozen)
    for row in frozen:
        other = targets[record_key(row)]
        assert flatten(other['text']) == flatten(row['text']), record_key(row)
        if row['kind'] != 'message':
            assert other['text'] == row['text']
        else:
            assert other['page_tail'] == row['page_tail']
    refs_a, counts_a, calls_a, _, labels_a = fields(source)
    refs_b, counts_b, calls_b, _, labels_b = fields(output)
    assert counts_a == counts_b and len(refs_a) == len(refs_b) == 602
    dirs = [pak(source), pak(output)]
    assert dirs[0]['names'] == dirs[1]['names']
    tables = []
    for blob, directory in zip((source, output), dirs):
        table = {}
        for name, (at, amount) in zip(directory['names'], directory['entries']):
            if not name.startswith('_') or name.startswith('_varset'):
                table[name] = list(instructions(blob[at:at + amount]))
        tables.append(table)
    ordinal_maps = []
    for directory, table in zip(dirs, tables):
        lengths = dict(zip(directory['names'], (n for _, n in directory['entries'])))
        ordinal_maps.append({n: {**{p: i for i, (p, _, _, _) in enumerate(cmds)}, lengths[n]: len(cmds)} for n, cmds in table.items()})
    for a, b in zip(refs_a, refs_b):
        assert (a[0], a[2], ordinal_maps[0][a[2]][a[3]]) == (b[0], b[2], ordinal_maps[1][b[2]][b[3]])
    assert [(m, ordinal_maps[0][m][p], t) for m, p, t in calls_a] == [(m, ordinal_maps[1][m][p], t) for m, p, t in calls_b]
    assert [(r['member'], r['label'], r['instruction_index'], r['source_line']) for r in labels_a] == [(r['member'], r['label'], r['instruction_index'], r['source_line']) for r in labels_b]
    normalized = []
    for blob, directory, references in zip((source, output), dirs, (refs_a, refs_b)):
        result = {}
        for name, (at, amount) in zip(directory['names'], directory['entries']):
            raw = bytearray(blob[at:at + amount])
            for m, field, _, _ in references:
                if m == name:
                    raw[field:field + 4] = bytes(4)
            if name not in tables[0]:
                if name != '_scr_label':
                    result[name] = bytes(raw)
                continue
            canonical = []
            for ordinal, (position, length, op, flag) in enumerate(instructions(raw)):
                command = bytes(raw[position:position + length + (length & 1)])
                if (op, flag) == (36, 3):
                    units = struct.unpack_from('<H', command, 10)[0]
                    command = b'\x00\x00' + command[2:10] + b'\x00\x00' + command[12 + units * 2:]
                elif name == 'main_sec1' and ordinal == 34:
                    marker = command.index(b'\x00@')
                    units = struct.unpack_from('<H', command, marker + 2)[0]
                    command = b'\x00\x00' + command[2:marker + 2] + b'\x00\x00' + command[marker + 4 + units * 2:]
                canonical.append(command)
            result[name] = canonical
        normalized.append(result)
    assert normalized[0].keys() == normalized[1].keys()
    for name in normalized[0]:
        assert normalized[0][name] == normalized[1][name], ('nontext drift', name)
    assert (root / 'PARAM.PAK').read_bytes() == (BASE / 'PARAM.PAK').read_bytes()
    rows = actual + voice_fields(root / 'PARAM.PAK')
    kana = [r for r in rows if re.search('[ぁ-ゖァ-ヺ]', r['text'])]
    assert not kana, kana[:5]
    assert not any(('�' in r['text'] for r in rows))
    return (rows, {'fields': dict(Counter((r['kind'] for r in rows))), 'jump_targets': len(refs_b), 'scene_calls': len(calls_b), 'labels': len(labels_b), 'nontext_and_controlflow_unchanged': True, 'frozen_wording_exact': True, 'param_identical_to_baseline': True, 'remaining_kana_fields': 0})

def verify_native(ips_path):
    original = (WORK / 'main.flat').read_bytes()
    patched = apply_classic_ips(original, ips_path.read_bytes())
    assert patched == (WORK / 'native_ready/main.patched.flat').read_bytes()
    proof = json.loads((WORK / 'native_ready/proof.json').read_text('utf-8'))
    from a64_refs import refs
    text_size = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
    decoded_refs = refs(patched, text_size)
    translations = []
    for row in proof['supplements']:
        encoding = row.get('encoding', 'utf-8').lower()
        payload = row['translation'].encode(encoding)
        at = row['offset']
        assert patched[at:at + len(payload)] == payload
        translations.append(row['translation'])
    assert patched[3318240:3318244].decode('utf-16le') == '莉卡'
    assert patched[3321978:3321986].decode('utf-16le') == '斯塔尼斯'
    assert struct.unpack_from('<I', patched, 2512840)[0] == 2432704776
    for row in proof['pointer_edits']:
        if row['kind'] == 'derived_end_pointer':
            word = struct.unpack_from('<I', patched, row['address'])[0]
            assert word >> 10 & 4095 == row['new_length']
        else:
            assert decoded_refs[row['address']] == row['new_end']
    inventory = json.loads((WORK / 'text_audit/native_strings.json').read_text('utf-8'))
    visible = []
    residual = []
    for row in inventory:
        at = row['offset']
        target = patched[at:patched.index(0, at)].decode('utf-8')
        if target != row['source']:
            visible.append(target)
        elif re.search('[ぁ-ゖァ-ヺ]', target):
            residual.append({'offset': at, 'text': target})
    (WORK / 'native_ready/residual_native_review.json').write_text(json.dumps(residual, ensure_ascii=False, indent=2), encoding='utf-8')
    sampler = json.loads((WORK / 'native_ready/sampler_proof.json').read_text('utf-8'))
    baseline = apply_classic_ips(original, next((WORK / 'baseline/atmosphere/exefs_patches').rglob('*.ips')).read_bytes())
    allowed = set()
    for row in proof['supplements']:
        length = len(row['source'].encode(row.get('encoding', 'utf-8')))
        allowed.update(range(row['offset'], row['offset'] + length))
    allowed.update(range(2512840, 2512844))
    for row in proof['pointer_edits']:
        allowed.update(range(row['address'], row['address'] + 4))
    for hook in sampler['hooks']:
        allowed.update(range(hook['site'], hook['site'] + 4))
        for start in hook['padding']:
            allowed.update(range(start, start + 12))
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(baseline, patched)))), 'unexpected native edit'
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_S7, UC_ARM64_REG_S3, UC_ARM64_REG_PC, UC_ARM64_REG_LR, UC_ARM64_REG_S0, UC_ARM64_REG_S1, UC_ARM64_REG_S2, UC_ARM64_REG_S6
    fbits = lambda value: struct.unpack('<I', struct.pack('<f', value))[0]
    checks = 0
    for hook in sampler['hooks']:
        for nominal in SIZES:
            cell = cz.read_info(cz.member(VERIFY_ROOT / 'font_switch_1920/FONT__INFO.PAK', f'info{nominal}'))[1]
            for scale in (0.65, 1.0, 1.25):
                machine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
                machine.mem_map(0, 4194304)
                machine.mem_write(0, patched)
                machine.mem_write(4128780, struct.pack('<I', cell))
                machine.reg_write(UC_ARM64_REG_X0, 4128768)
                machine.reg_write(UC_ARM64_REG_S7, fbits(float(nominal)))
                machine.reg_write(UC_ARM64_REG_S3, fbits(nominal * scale))
                preserved = {UC_ARM64_REG_S0: 13.25, UC_ARM64_REG_S1: 77.5, UC_ARM64_REG_S2: 45.0, UC_ARM64_REG_S6: 23.0}
                for reg, value in preserved.items():
                    machine.reg_write(reg, fbits(value))
                machine.emu_start(hook['site'], hook['callee'], count=24)
                read_float = lambda reg: struct.unpack('<f', struct.pack('<I', machine.reg_read(reg)))[0]
                assert machine.reg_read(UC_ARM64_REG_PC) == hook['callee']
                assert machine.reg_read(UC_ARM64_REG_LR) == hook['site'] + 4
                assert abs(read_float(UC_ARM64_REG_S7) - (cell - 1)) < 0.0001
                assert abs(read_float(UC_ARM64_REG_S3) - scale * (cell - 1)) < 0.0001
                assert all((read_float(reg) == value for reg, value in preserved.items()))
                checks += 1
    return (translations + visible + ['莉卡', '斯塔尼斯'], {'supplement_slots': len(proof['supplements']), 'end_pointer_fixes': len(proof['pointer_edits']), 'cpu_sampler_cases': checks, 'default_name': '莉卡', 'default_surname': '斯塔尼斯', 'residual_native_inventory': len(residual), 'runtime_tested': False})

def verify_fonts(root, required):
    font_root = root / 'font_switch_1920'
    info_pak = (font_root / 'FONT__INFO.PAK').read_bytes()
    approved = json.loads((WORK / 'font_preview_v2/font_preview_manifest.json').read_text('utf-8'))
    geometries = {}
    results = []
    sample_count = 0
    checked_glyphs = 0
    missing_selected = set()
    for size in SIZES:
        nominal, cell, count, shape, draw, lookup, metrics = cz.read_info(member(info_pak, f'info{size}'))
        assert nominal == size and shape == 8 and (count < 32768)
        missing = [c for c in required if not c.isspace() and (not lookup[ord(c)])]
        assert not missing, (size, missing)
        indexes = [lookup[ord(c)] for c in required if not c.isspace()]
        assert len(set(indexes)) == len(indexes), ('aliased required glyph', size)
        baked = json.loads((WORK / f'fonts_ready/size{size}/proof.json').read_text('utf-8'))
        missing_selected.update((c for c in required if not c.isspace() and c not in baked['geometry']))
        geometries[size] = {c: draw[lookup[ord(c)] * 3 + 1] or size for c in required}
        geometries[size][' '] = size * 3 // 7
        geometries[size]['\u3000'] = size
        face_hashes = []
        for face in FACES:
            filename = f'FONT_{face}.PAK'
            payload = member((font_root / filename).read_bytes(), baked['members'][face])
            prefix, atlas, chunks = cz.read_cz(payload)
            alpha = list(prefix[-1021::4])
            original_prefix, _, _ = cz.read_cz(cz.member(WORK / 'resources/font_switch_1920' / filename, baked['members'][face]))
            assert prefix[-1024:] == original_prefix[-1024:]
            assert alpha[0] == 0 and alpha[-1] == 255 and (alpha == sorted(alpha))
            assert atlas.width >= 100 * cell and atlas.height >= (count + 99) // 100 * cell
            header = struct.unpack_from('<I', payload, 4)[0] + 1024
            blocks = struct.unpack_from('<I', payload, header)[0]
            pos = header + 4 + blocks * 8
            sizes = list(struct.iter_unpack('<II', payload[header + 4:pos]))
            selected = max(range(blocks), key=lambda i: sizes[i][0])
            packed_offset = pos + sum((p for p, _ in sizes[:selected]))
            decoded_offset = sum((n for _, n in sizes[:selected]))
            packed_size, decoded_size = sizes[selected]
            independently_decoded = cz.read_lzw(payload[packed_offset:packed_offset + packed_size], decoded_size)
            assert independently_decoded == atlas.tobytes()[decoded_offset:decoded_offset + decoded_size]
            for char in required:
                if char.isspace():
                    continue
                index = lookup[ord(char)]
                x, y = (index % 100 * cell + 1, index // 100 * cell + 1)
                advance = draw[index * 3 + 1] or size
                assert 0 < advance < 128 and advance < cell
                full = atlas.crop((x, y, x + cell - 1, y + cell - 1)).point(alpha)
                bbox = full.getbbox()
                assert bbox, ('blank glyph', size, face, char)
                assert bbox[2] <= advance, ('horizontal clipping', size, face, char, bbox, advance)
                assert not atlas.crop((x - 1, y - 1, x + cell - 1, y)).point(alpha).getbbox()
                assert not atlas.crop((x - 1, y, x, y + cell - 1)).point(alpha).getbbox()
                checked_glyphs += 1
            if size in (24, 48):
                entry = next((e for e in approved['native_samples'] if e['size'] == size and e['face'] == face))
                hashes = []
                for record in entry['candidate_records']:
                    index = lookup[ord(record['char'])]
                    x, y = (index % 100 * cell + 1, index // 100 * cell + 1)
                    tile = atlas.crop((x, y, x + size, y + size)).point(alpha)
                    assert sha(tile.tobytes()) == record['alpha_sha256']
                    assert list(draw[index * 3:index * 3 + 3]) == record['draw']
                    extra = atlas.crop((x - 1, y - 1, x + cell - 1, y + cell - 1)).point(alpha)
                    extra.paste(0, (1, 1, size + 1, size + 1))
                    assert not extra.getbbox()
                    hashes.append(sha(tile.tobytes()))
                    sample_count += 1
                face_hashes.append(tuple(hashes))
        if face_hashes:
            assert len(set(face_hashes)) == 5
        results.append({'size': size, 'cell': cell, 'glyphs': count, 'required_covered': len(required)})
        print('FONT READBACK', size, flush=True)
    assert sample_count == 100
    return (geometries, {'required_characters': len(required), 'native_glyph_checks': checked_glyphs, 'approved_samples_exact': sample_count, 'sizes': results, 'selected_face_native_fallback_characters': ''.join(sorted(missing_selected)), 'independent_dense_blocks': 65, 'all_faces_distinct': True})

def atoms(text):
    pos = 0
    while pos < len(text):
        if pos == 0 and text[pos] == '@':
            end = text.index('@', pos + 1) + 1
            yield (text[pos:end], '', '')
        elif text.startswith('$[', pos):
            end = text.index('$]', pos) + 2
            base, _, reading = text[pos + 2:end - 2].partition('$/')
            yield (text[pos:end], base.replace('$b', ''), reading)
        elif text.startswith('$(3)', pos):
            end = pos + 4
            yield ('$(3)', '名' * 5, '')
        elif text.startswith('$K(', pos):
            end = text.index(')', pos) + 1
            yield (text[pos:end], '', '')
        else:
            assert text[pos] != '$', text[pos:]
            end = pos + 1
            yield (text[pos:end], text[pos:end], '')
        pos = end

def verify_layout(rows, geometries):
    proof = json.loads((WORK / 'scripts_ready/page_layout_audit.json').read_text('utf-8'))
    by_key = {(r['member'], r.get('instruction')): r for r in rows if r['kind'] == 'message'}
    name_width = 5 * max((v + 2 for c, v in geometries[52].items() if '㐀' <= c <= '鿿'))
    measured = 0
    short_rows = []
    for page in proof:
        text = ''.join((by_key[m, i]['text'] for m, i, _ in page['segments']))
        lines = [{'text': '', 'width': 0}]
        for raw, visible, reading in atoms(text):
            if visible == '\n':
                lines.append({'text': '', 'width': 0})
                continue
            if raw == '$(3)':
                width = name_width
            else:
                width = sum((geometries[52].get(c, 52 if ord(c) > 255 else 30) + 2 for c in visible))
                if reading:
                    width = max(width, sum((geometries[24].get(c, 18) + 1 for c in reading)) * 26 / 24)
            lines[-1]['text'] += visible
            lines[-1]['width'] += width
        assert lines == page['lines'], ('stale layout audit', page['key'], lines, page['lines'])
        assert len(lines) <= page['max_rows']
        assert all((line['width'] <= page['width'] for line in lines))
        for i, line in enumerate(lines):
            assert line['text'] and line['text'][0] not in CLOSE, (page['key'], line)
            assert line['text'][-1] not in OPEN, (page['key'], line)
            if len(lines) > 1 and len(line['text'].strip('「」『』（）【】“”‘’。！？，、：；!?.,;:…—―')) < 4:
                short_rows.append({'page': page['key'], 'row': i, 'text': line['text']})
        measured += len(lines)
    overrides = json.loads((WORK / 'layout_overrides.json').read_text('utf-8'))
    assert len(proof) == 23776
    return {'click_pages': len(proof), 'measured_rows': measured, 'overflow_pages': 0, 'forbidden_line_edges': 0, 'five_character_custom_names_reserved': True, 'ruby_bases_and_readings_measured': True, 'manually_reviewed_capacity_pages': len(overrides), 'short_rows_diagnostic': len(short_rows), 'balance_objective': False}
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path)
    parser.add_argument('--ips', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    VERIFY_ROOT = args.root
    cz.load_codec(WORK / 'cz2_codec.dll')
    rows, text_proof = verify_scripts(args.root)
    native_text, native_proof = verify_native(args.ips)
    required = {c for r in rows for c in r['text'] if 32 <= ord(c) < 65536 and c not in '\ufeff\u200b'}
    required.update((c for s in native_text for c in s if 32 <= ord(c) < 65536 and c not in '\ufeff\u200b'))
    required.update('名')
    geometries, fonts_proof = verify_fonts(args.root, required)
    layout_proof = verify_layout(rows, geometries)
    report = {'text': text_proof, 'fonts': fonts_proof, 'native': native_proof, 'layout': layout_proof, 'required_characters': ''.join(sorted(required)), 'runtime_tested': False}
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('READBACK PASSED', json.dumps({k: v for k, v in report.items() if k != 'required_characters'}, ensure_ascii=False), flush=True)
