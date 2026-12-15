"""Extend the verified story patch with names, system text and correct installation metadata."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import zipfile
from PIL import Image, ImageFont
from fontTools.ttLib import TTFont
from prepare_shini import archive
from audit_shini_translation import shini
from prepare_bws_translation import translation_table, norm
from shini_font import Map, atlas, box, glyph, scan_unicode_table, glyph_sets, PIXELS
from shini_script_candidate import read_operands, pack_archive
from build_shini_patch import read_text
from shini_dictionary import BUILD_ID, TABLE, END, apply_ips, ips
from shini_display_translations import nameplate, ui
from shini_native_references import references
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_c91c39272d')
OUT = WORK / 'repair_v0.2.0'
TITLE = '0100AFA01750C000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
IPS_NAME = f'atmosphere/exefs_patches/Shini_zh_102/{BUILD_ID}.ips'
FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
FORMAT = re.compile('%[-+ #0]*\\d*(?:\\.\\d+)?[dsf]|_GameFirst')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def padded_name(source):
    leading = source[:len(source) - len(source.lstrip(' \u3000'))]
    trailing = source[len(source.rstrip(' \u3000')):]
    core = source.strip(' \u3000')
    target = nameplate(core)
    if not leading and (not trailing):
        return target
    byte_width = lambda text: sum((1 if ord(c) < 128 else 2 for c in text))
    delta = byte_width(target) - byte_width(core)
    left = max(0, byte_width(leading) - delta // 2)
    total = byte_width(source) - byte_width(target)
    assert total >= 0, (source, target)
    left = min(left, total)
    right = total - left
    blanks = lambda n: '\u3000' * (n // 2) + ' ' * (n % 2)
    result = blanks(left) + target + blanks(right)
    assert byte_width(source) == byte_width(result)
    return result

def display_tables():
    database, = Path(_ptp_config.value('input_b510fd35a6')).glob('*死神と少女*.zip')
    exact, canonical = translation_table(database)
    provenance = []

    def translated(source, kind):
        key = source.replace('%s', '紗夜').replace('_GameFirst', '紗夜')
        candidates = exact.get(key) or canonical.get(norm(key))
        value = next(iter(candidates)) if candidates and len(candidates) == 1 else None
        if value is not None and source.count('%s'):
            value = value.replace('纱夜', '%s').replace('紗夜', '%s')
        if value is not None and '_GameFirst' in source:
            value = value.replace('纱夜', '_GameFirst').replace('紗夜', '_GameFirst')
        if value is None or FORMAT.findall(value) != FORMAT.findall(source):
            value = ui(source)
            origin = 'reviewed display supplement'
        else:
            origin = 'SQLite artificialtrans.machineTrans.rengong'
        assert FORMAT.findall(value) == FORMAT.findall(source), (source, value)
        provenance.append({'kind': kind, 'source': source, 'translation': value, 'origin': origin})
        return value
    return (translated, provenance)

def native_display(translated):
    native = (WORK / 'main.flat').read_bytes()
    refs = references(native)
    targets = {r['source'] for r in refs if 419236 <= r['source'] < 527960}
    protected = {row['term_offset'] for row in json.loads((WORK / 'translation_audit.json').read_text('utf-8'))['glossary']}
    old_patch = (WORK / 'dictionary_candidate' / (BUILD_ID + '.ips')).read_bytes()
    current = apply_ips(native, old_patch)
    candidates = {}
    short = {'紗夜', '戻る', '決定', '削除', '漢字', '記号', 'カタ', '英数', 'ひら', '黒の章', '蒼の章'}
    for position in sorted(targets):
        if position in protected:
            continue
        try:
            source = native[position:native.index(0, position)].decode('utf-8')
        except (UnicodeError, ValueError):
            continue
        if not source or any((ord(c) < 32 and c not in '\n\t' for c in source)):
            continue
        if not re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', source):
            continue
        include = source in short or 'ことができます' in source or source.endswith('の音声です') or ('しますか' in source) or ('よろしい' in source) or ('に失敗' in source) or ('見つかり' in source) or ('ページを開き' in source) or source.startswith('深層') or ('%02d' in source and any((c in source for c in '年月日時分秒'))) or (494848 <= position < 499200)
        if not include:
            continue
        result = translated(source, 'native system/menu')
        if result == source:
            continue
        assert '\x00' not in result
        candidates[position] = (source, result)
    occupied = []
    edits = {}
    info = []
    free = [list(pair) for pair in json.loads((WORK / 'ui_free_storage.json').read_text('utf-8'))]
    for position, (source, result) in candidates.items():
        old = source.encode('utf-8') + b'\x00'
        new = result.encode('utf-8') + b'\x00'
        end = position + len(old)
        children = [p for p in targets if position < p < end]
        shared_safe = not children or all(((new + b'\x00' * max(0, len(old) - len(new)))[p - position:] == old[p - position:] for p in children))
        assert current[position:end] == old, ('Dictionary storage overlaps system display', hex(position))
        target = position
        consumers = [r for r in refs if r['source'] == position]
        if len(new) <= len(old) and shared_safe:
            value = new + b'\x00' * (len(old) - len(new))
            edits[position] = value
            current[position:end] = value
            occupied.append((position, end))
        else:
            choices = [(b - a, index) for index, (a, b) in enumerate(free) if b - a >= len(new)]
            assert choices, ('No safe display storage', source, len(new))
            _, index = min(choices)
            target = free[index][0]
            free[index][0] += len(new)
            edits[target] = new
            current[target:target + len(new)] = new
            for record in consumers:
                field = record['field']
                assert all((r['source'] == position for r in refs if r['field'] == field)), field
                value = target if record['kind'] == 'reloc' else target - record['reader'] - 8 & 4294967295
                replacement = struct.pack('<I', value)
                assert field not in edits or edits[field] == replacement
                edits[field] = replacement
                current[field:field + 4] = replacement
        info.append({'offset': position, 'source': source, 'translation': result, 'original_bytes': len(old), 'new_bytes': len(new), 'delivered_offset': target, 'consumer_references': consumers})
    for record in refs:
        position = record['source']
        if not 419236 <= position < 527960 or position in candidates:
            continue
        end = native.find(0, position)
        if end >= position and (not any((a <= position < b for a, b in occupied))):
            baseline = apply_ips(native, old_patch)[position:end + 1]
            assert current[position:end + 1] == baseline
    assert current[END:534384] == native[END:534384]
    return (edits, info)

def extend_font(required):
    old = json.loads((WORK / 'font_candidate/font_summary.json').read_text('utf-8'))
    mapping = {c: bytes.fromhex(v) for c, v in old['text_encoding'].items()}
    extension = list(old['extension'])
    reader = Map((WORK / 'main.flat').read_bytes())
    base = (WORK / 'font_candidate/FONTMARU').read_bytes()
    image = atlas(base)
    native_table = (WORK / 'font_candidate/UNICODE_SJIS').read_bytes()
    records = native_table.split(b'\x00')
    assert records[-1] == b''
    pairs = list(zip(records[:-1:2], records[1:-1:2]))
    _, retained = glyph_sets(WORK)
    reserved = {reader.index(int.from_bytes(code, 'big')) for code in mapping.values()}
    for char in retained:
        try:
            reserved.add(reader.index(int.from_bytes(char.encode('cp932'), 'big')))
        except UnicodeError:
            pass
    reserved.discard(None)
    choices = {}
    for lead in range(129, 240):
        for trail in range(64, 253):
            code = bytes((lead, trail))
            index = reader.index(lead << 8 | trail)
            if index is None or index in reserved:
                continue
            try:
                previous = code.decode('cp932')
            except UnicodeError:
                continue
            if len(previous) == 1:
                choices.setdefault(index, (code, previous))
    available = iter(sorted(choices.items(), reverse=True))
    by_cell = {reader.index(int.from_bytes(code, 'big')): char for char, code in mapping.items()}
    face = ImageFont.truetype(str(FONT), 55)
    with TTFont(FONT) as ft:
        cmap = ft.getBestCmap()
    additions = []
    for char in sorted(required):
        assert ord(char) in cmap or char.isspace(), char
        if char in mapping:
            continue
        try:
            code = char.encode('cp932')
            index = reader.index(int.from_bytes(code, 'big'))
        except UnicodeError:
            code, index = (None, None)
        if index is None or (index in by_cell and by_cell[index] != char):
            index, (code, previous) = next(available)
            assert char not in retained
            entry = {'char': char, 'code': code.hex(), 'glyph': index, 'previous_character': previous}
            additions.append(entry)
            extension.append(entry)
        mapping[char] = code
        by_cell[index] = char
        image.paste(glyph(face, char), box(index))
        pairs = [(word, code if word.decode('utf-8') == char else value) for word, value in pairs]
        if not any((word.decode('utf-8') == char for word, value in pairs)):
            pairs.append((char.encode('utf-8'), code))
    font_bytes = base[:PIXELS] + image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    table = b''.join((word + b'\x00' + code + b'\x00' for word, code in pairs))
    assert set(required) <= mapping.keys()
    unicode_map = scan_unicode_table(table)
    for char, code in mapping.items():
        assert code in unicode_map[char] or ord(char) < 128
    summary = {'counts': {**old['counts'], 'display_required': len(required), 'new_display_aliases': len(additions)}, 'extension': extension, 'text_encoding': {c: code.hex() for c, code in mapping.items()}, 'font_sha256': sha(font_bytes), 'unicode_sha256': sha(table)}
    return (font_bytes, table, mapping, summary)

def build():
    OUT.mkdir(exist_ok=True)
    translated, provenance = display_tables()
    inventory = json.loads((WORK / 'display_inventory.json').read_text('utf-8'))
    edits = defaultdict(dict)
    statistics = Counter()
    for row in inventory['non_story_rows']:
        source = row['text']
        if row['op'] == 253:
            result = padded_name(source)
            provenance.append({'kind': 'nameplate', 'source': source, 'translation': result, 'origin': 'names follow the supplied human dialogue/dictionary'})
            statistics['nameplates_checked'] += 1
        elif row['op'] == 264:
            result = '纱夜'
            statistics['default_name_fields'] += 1
        elif row['op'] == 268:
            result = source.replace('遠野', '远野')
            statistics['name_display_templates'] += 1
        elif row['op'] == 240:
            result = source.replace('はじまり', '开端')
        else:
            continue
        if result != source:
            edits[row['script']][row['offset'], row['operand']] = (source, result)
            statistics['changed_display_operands'] += 1
    entries, data = archive.load(WORK / 'resources/SCRDATA.BIN', WORK / 'resources/SCRDATA.ARC')
    source_scripts = {e['name']: archive.unpack_entry(data, e) for e in entries}
    for name in ('PRG_NAME', 'PRG_BG', 'PRG_THREAD'):
        ops, error = shini.D.disasm(source_scripts[name])
        for offset, op, size, ident, args in ops:
            if op not in shini.MSG_OPS | {shini.OPT_OP}:
                continue
            for index, (kind, raw) in enumerate(args):
                if kind != 3 or not re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', raw):
                    continue
                source, comma, target = raw.rpartition(',') if op == shini.OPT_OP else (raw, '', '')
                result = translated(source, 'name entry/system script')
                edits[name][offset, index] = (raw, result + comma + target)
                statistics['system_script_strings'] += 1
    native_edits, native_info = native_display(translated)
    required = {char for values in edits.values() for old, new in values.values() for char in new if ord(char) >= 32}
    required.update((char for row in native_info for char in row['translation'] if ord(char) >= 32))
    font_bytes, table, mapping, font_info = extend_font(required)
    encode = lambda text: b''.join((mapping[c] if c in mapping else c.encode('cp932') for c in text))
    old_summary = json.loads((WORK / 'font_candidate/font_summary.json').read_text('utf-8'))
    reverse = {bytes.fromhex(e['code']): e['char'] for e in old_summary['extension']}
    old_entries, old_data = archive.load(WORK / 'script_candidate/SCRDATA.BIN', WORK / 'script_candidate/SCRDATA.ARC')
    previous = {e['name']: archive.unpack_entry(old_data, e) for e in old_entries}
    result_scripts = {}
    changed_fields = []
    for name, source in source_scripts.items():
        before, error = shini.D.disasm(source)
        old_ops, error = shini.D.disasm(previous[name])
        assert len(before) == len(old_ops)
        output = bytearray(source[:16])
        for original, prior in zip(before, old_ops):
            offset, op, size, ident, args = original
            old_offset, old_op, old_size, old_id, old_args = prior
            operands = read_operands(previous[name], old_offset, old_size)
            payload = bytearray()
            for index, (kind, value) in enumerate(operands):
                replacement = edits[name].get((offset, index))
                if replacement:
                    expected, result = replacement
                    assert read_operands(source, offset, size)[index][1].decode('cp932') == expected
                    assert FORMAT.findall(expected) == FORMAT.findall(result)
                    value = encode(result)
                    changed_fields.append({'script': name, 'id': ident, 'operand': index, 'op': op, 'source_offset': offset, 'source': expected, 'translation': result})
                payload.append(kind)
                payload.extend(value)
                if kind == 3:
                    payload.append(0)
            output.extend(struct.pack('<HHH', op, len(payload) + 6, ident))
            output.extend(payload)
        end = before[-1][0] + before[-1][2] if before else 16
        output.extend(source[end:])
        result_scripts[name] = bytes(output)
    script_index, script_arc = pack_archive(entries, result_scripts)
    font_entries, font_data = archive.load(WORK / 'resources/FONTDATA.BIN', WORK / 'resources/FONTDATA.ARC')
    fonts = {e['name']: archive.unpack_entry(font_data, e) for e in font_entries}
    fonts.update(FONTMARU=font_bytes, UNICODE_SJIS=table)
    font_index, font_arc = pack_archive(font_entries, fonts)
    old_patch = (WORK / 'dictionary_candidate' / (BUILD_ID + '.ips')).read_bytes()
    records = {}
    position = 5
    while position < len(old_patch) - 3:
        address = int.from_bytes(old_patch[position:position + 3], 'big') - 256
        size = int.from_bytes(old_patch[position + 3:position + 5], 'big')
        position += 5
        records[address] = old_patch[position:position + size]
        position += size
    assert not set(records) & set(native_edits)
    records.update(native_edits)
    patch = ips(records)
    payload = {PREFIX + 'SCRDATA.BIN': script_index, PREFIX + 'SCRDATA.ARC': script_arc, PREFIX + 'FONTDATA.BIN': font_index, PREFIX + 'FONTDATA.ARC': font_arc, IPS_NAME: patch}
    for name, value in (('FONTMARU', font_bytes), ('UNICODE_SJIS', table)):
        (OUT / name).write_bytes(value)
    (OUT / (BUILD_ID + '.ips')).write_bytes(patch)
    (OUT / 'font_summary.json').write_text(json.dumps(font_info, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'display_edits.json').write_text(json.dumps(changed_fields, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'native_display_edits.json').write_text(json.dumps(native_info, ensure_ascii=False, indent=2), encoding='utf-8')
    report = {'title_id': TITLE, 'patch_version': '0.2.0', 'application_version': '1.0.2', 'update_version': 131072, 'runtime_tested': False, 'bug_evidence': json.loads((WORK / 'eden_repair_before.json').read_text('utf-8')), 'display_counts': dict(statistics), 'native_system_strings': len(native_info), 'font': font_info['counts'], 'story_operands': 44373, 'dictionary_display_fields': 205, 'original_story_markup_preserved': True, 'puzzle_lookup_keys_preserved': True, 'source_main_sha256': sha((WORK / 'main').read_bytes()), 'build_id': BUILD_ID}
    package = WORK / '死神と少女_简体中文修复候选_v0.2.0_适用1.0.2.zip'
    with zipfile.ZipFile(package, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, value in payload.items():
            z.writestr(name, value)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2))
        z.writestr('显示补译来源.json', json.dumps(provenance, ensure_ascii=False, indent=2))
        z.writestr('SHA256SUMS.txt', ''.join((sha(value) + '  ' + name + '\n' for name, value in payload.items())))
        z.write(FONT.with_name('OFL.txt'), '霞鹜文楷_OFL.txt')
        z.writestr('安装说明.txt', _ptp_config.value('text_data_81d2ac4eaa'))
    (OUT / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'package': str(package), 'sha256': sha(package.read_bytes()), 'bytes': package.stat().st_size, 'display': dict(statistics), 'native_system_strings': len(native_info), 'new_font_aliases': font_info['counts']['new_display_aliases']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    build()
