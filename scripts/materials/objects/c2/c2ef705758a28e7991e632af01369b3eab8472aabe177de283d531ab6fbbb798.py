"""Bake approved Han faces and synchronized native Unicode/SJIS extensions."""
import _ptp_source_config_06afedc74d as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from PIL import Image
from fontTools.ttLib import TTFont
from inspect_original_fonts import NativeGlyphMap, glyph_box
from make_font_approval_preview_v4 import is_han, raster, ALIASES
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'adapters'), _ptp_config.value('input_42ce2d4648')]
from audit_sorayume import archive

def sha(data):
    return hashlib.sha256(data).hexdigest()

def parse_unicode(data):
    rows, pos = ([], 0)
    while pos < len(data):
        end = data.index(0, pos)
        text = data[pos:end].decode('utf-8')
        pos = end + 1
        end = data.index(0, pos)
        code = data[pos:end]
        pos = end + 1
        assert len(text) == 1 and len(code) == 2
        rows.append((text, code))
    assert pos == len(data)
    return rows

def main():
    approval = json.loads((WORK / 'previews/v4/font_approval_plan.json').read_text('utf-8'))
    acceptance = json.loads((WORK / 'FONT_APPROVAL_USER_RECORD.json').read_text('utf-8'))
    assert acceptance['approved_revision'] == 4
    source = (WORK / 'main.flat').read_bytes()
    mapping = NativeGlyphMap(source)
    records = [json.loads(line) for line in (WORK / 'text_plan/frozen_records.jsonl').open(encoding='utf-8')]
    native = json.loads((WORK / 'native_translation_ledger.json').read_text('utf-8'))
    needed = {c for row in records for c in row['template'] if ord(c) >= 32}
    needed.update((c for row in native if row.get('wording_frozen') for c in row['translation'] if ord(c) >= 32))
    needed.update(approval['sample'])
    required_han = {c for c in needed if is_han(c)}
    retained = {c for row in json.loads((WORK / 'all_script_string_operands.json').read_text('utf-8')) for c in row['source']}
    retained.update((c for row in json.loads((WORK / 'native_ui_candidate_strings.json').read_text('utf-8')) for c in row['source']))
    retained.update(''.join(ALIASES.values()))
    reserved = set()
    encoding = {}
    render = {}
    new = []
    for char in sorted(needed | retained):
        try:
            code = char.encode('cp932')
        except UnicodeError:
            code = b''
        index = mapping.glyph(int.from_bytes(code, 'big')) if code else None
        if index is not None:
            reserved.add(index)
            if char in needed:
                encoding[char] = code
                if is_han(char):
                    assert index not in render or render[index]['character'] == char
                    render[index] = {'kind': 'selected_han', 'character': char}
        elif char in needed:
            new.append(char)
    spare = {}
    for lead in list(range(129, 160)) + list(range(224, 235)):
        for trail in range(64, 253):
            code = bytes((lead, trail))
            try:
                old = code.decode('cp932')
            except UnicodeError:
                continue
            index = mapping.glyph(int.from_bytes(code, 'big'))
            if index is None or index in reserved or len(old) != 1:
                continue
            spare.setdefault(index, (code, old))
    extra_ascii = sorted({c for row in records if row['op'] == -1 for c in row['template'] if 33 <= ord(c) < 127 and c not in '#*@+'})
    assert len(new) + len(extra_ascii) <= len(spare), (len(new), len(extra_ascii), len(spare))
    free = iter(sorted(spare.items(), reverse=True))
    extension = []
    for char in new:
        index, (code, old) = next(free)
        encoding[char] = code
        kind = 'selected_han' if is_han(char) else 'native_visual_alias'
        assert kind == 'selected_han' or char in ALIASES, repr(char)
        render[index] = {'kind': kind, 'character': char, 'appearance': ALIASES.get(char)}
        extension.append({'char': char, 'code': code.hex(), 'index': index, 'previous': old, 'kind': kind})
    extra_codes = {}
    for char in extra_ascii:
        index, (code, old) = next(free)
        appearance = chr(ord(char) + 65248)
        original_code = appearance.encode('cp932')
        original_index = mapping.glyph(int.from_bytes(original_code, 'big'))
        assert original_index is not None
        render[index] = {'kind': 'omake_double_byte_ascii', 'character': char, 'appearance': appearance, 'source_index': original_index}
        extra_codes[char] = code.hex()
        extension.append({'char': char, 'code': code.hex(), 'index': index, 'previous': old, 'kind': 'omake_double_byte_ascii', 'native_appearance': appearance})
    assert needed <= encoding.keys()
    destination = WORK / 'fonts_ready'
    destination.mkdir(exist_ok=True)
    stats = {}
    sample_checks = []
    for face in approval['faces']:
        name, cell = (face['native_face'], face['cell'])
        font_path = Path(face['font_path'])
        assert sha(font_path.read_bytes()) == face['font_sha256']
        with TTFont(font_path) as tt:
            cmap = tt.getBestCmap()
            assert not [c for c in required_han if ord(c) not in cmap]
        from PIL import ImageFont
        font = ImageFont.truetype(str(font_path), face['raster_size'])
        original = Image.open(WORK / f'{name}.bin').convert('RGBA')
        atlas = original.copy()
        glyphs = []
        for index, record in sorted(render.items()):
            char = record['character']
            if record['kind'] == 'selected_han':
                mask = raster(font, char, cell, face['common_baseline_y'])
                tile = Image.new('RGBA', (cell, cell), (255, 255, 255, 0))
                tile.putalpha(mask)
            else:
                source_index = record.get('source_index')
                if source_index is None:
                    source_index = mapping.glyph(int.from_bytes(record['appearance'].encode('cp932'), 'big'))
                tile = original.crop(glyph_box(source_index, cell))
            assert tile.getchannel('A').getbbox() is not None, (name, char)
            atlas.paste(tile, glyph_box(index, cell))
            glyphs.append({'index': index, 'logical_character': char, 'kind': record['kind'], 'rgba_sha256': sha(tile.tobytes()), 'alpha_bbox': tile.getchannel('A').getbbox()})
        path = destination / name
        assert not path.exists(), 'Never overwrite an existing full bake.'
        atlas.save(path, format='PNG', compress_level=6)
        reopened = Image.open(path).convert('RGBA')
        assert reopened.size == original.size
        for glyph in glyphs:
            assert sha(reopened.crop(glyph_box(glyph['index'], cell)).tobytes()) == glyph['rgba_sha256']
        for record in face['native_records']:
            assert sha(reopened.crop(glyph_box(record['index'], cell)).tobytes()) == record['rgba_sha256']
            sample_checks.append({'native_face': name, 'character': record['character'], 'approved_pixels_equal': True})
        inverse = reopened.copy()
        for index in render:
            box = glyph_box(index, cell)
            inverse.paste(original.crop(box), box)
        assert inverse.tobytes() == original.tobytes()
        stats[name] = {'sha256': sha(path.read_bytes()), 'bytes': path.stat().st_size, 'size': list(reopened.size), 'raster_size': face['raster_size'], 'baseline': face['common_baseline_y'], 'glyphs': glyphs, 'original_non_han_retained': True, 'unspecified_pixels_unchanged': True}
        print(name, 'written and read back', len(glyphs), 'glyph cells', flush=True)
    original_unicode = (WORK / 'UNICODE_SJIS.bin').read_bytes()
    pairs = parse_unicode(original_unicode)
    existing = {char for char, code in pairs}
    additions = [(char, encoding[char]) for char in sorted(needed - existing) if len(encoding[char]) == 2]
    unicode_payload = original_unicode + b''.join((c.encode('utf-8') + b'\x00' + code + b'\x00' for c, code in additions))
    parsed = parse_unicode(unicode_payload)
    assert parsed[:len(pairs)] == pairs
    assert len({c for c, code in parsed}) == len(parsed)
    (destination / 'UNICODE_SJIS').write_bytes(unicode_payload)
    proof = {'status': 'PASS', 'required_characters': len(needed), 'required_han': len(required_han), 'reserved_source_indices': len(reserved), 'available_spare_indices': len(spare), 'character_encoding': {c: b.hex() for c, b in encoding.items()}, 'extension': extension, 'extra_ascii_encoding': extra_codes, 'extra_ascii_contract': 'Original omake reader consumes two bytes per ordinary character. Dedicated spare codes copy the original fullwidth ASCII glyphs while decoding back to the unchanged database ASCII characters; no body wording or native code is changed.', 'font_assets': stats, 'approved_sample_checks': sample_checks, 'unicode_table': {'original_entries': len(pairs), 'added_entries': len(additions), 'total_entries': len(parsed), 'sha256': sha(unicode_payload), 'original_prefix_preserved': True}, 'runtime_tested': False}
    (destination / 'proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'required': len(needed), 'han': len(required_han), 'extended': len(extension), 'extra_ascii': extra_ascii, 'unicode_entries': len(parsed), 'status': 'PASS'}, ensure_ascii=False))
if __name__ == '__main__':
    main()
