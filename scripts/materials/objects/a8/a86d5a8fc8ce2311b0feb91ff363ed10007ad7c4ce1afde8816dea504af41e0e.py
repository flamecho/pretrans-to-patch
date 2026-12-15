"""Correct the live-reported full-screen wrapping, IPS matching and remaining faces."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import zipfile
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from prepare_shini import archive
from audit_shini_translation import shini
from shini_font import Map, atlas, box, glyph, PIXELS
from shini_script_candidate import read_operands, pack_archive
from build_shini_patch import read_text
from shini_dictionary import BUILD_ID
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_c06af39486')
OUT = WORK / 'repair_v0.3.0'
PREFIX = 'atmosphere/contents/0100AFA01750C000/romfs/'
FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
OLD_SHA = '6f2c498d85bbbf5590414a4ce86d5afb808da81226f890d876162d5acb4e4ec3'
OLD_IPS = f'atmosphere/exefs_patches/Shini_zh_102/{BUILD_ID}.ips'
NEW_IPS = f'atmosphere/exefs_patches/Shini_zh_102/{BUILD_ID.upper()}.ips'
MARKERS = re.compile('#[^#]{0,80}#|@[zZ0w]|\\\\[ndu]|%s|\\$')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def unpack(index, data):
    entries, raw = archive.load(index, data)
    return (entries, {e['name']: archive.unpack_entry(raw, e) for e in entries})

def normalize_fullscreen(text):
    """Keep leading positioning rows and all semantic/draw/click markers."""
    parts = MARKERS.split(text)
    markers = MARKERS.findall(text)
    output = []
    visible = False
    removed = 0
    for index, part in enumerate(parts):
        if part.strip(' \u3000'):
            visible = True
        output.append(part)
        if index >= len(markers):
            continue
        marker = markers[index]
        if marker == '\\n' and visible:
            removed += 1
            parts[index + 1] = parts[index + 1].lstrip(' \u3000')
        else:
            output.append(marker)
    result = ''.join(output)
    semantic = lambda value: [m for m in MARKERS.findall(value) if m != '\\n']
    plain = lambda value: re.sub('\\s+', '', MARKERS.sub('', value))
    assert semantic(text) == semantic(result)
    assert plain(text) == plain(result)
    return (result, removed)

def redraw_ruby(source):
    width, height = struct.unpack_from('<HH', source, 12)
    assert (width, height) == (480, 480) and source[17] == 0
    alpha = [source[18 + 4 * i + 3] for i in range(256)]
    choices = [min(range(256), key=lambda i: (abs(alpha[i] - value), i)) for value in range(256)]
    pixels = bytearray(source[1042:])
    image = Image.frombytes('L', (width, height), bytes(pixels)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    face = ImageFont.truetype(str(FONT), 28)
    cells = []
    for lead, start, end in ((130, 159, 241), (131, 64, 150)):
        for trail in range(start, end + 1):
            try:
                char = bytes((lead, trail)).decode('cp932')
            except UnicodeError:
                continue
            index = trail - 159 if lead == 130 else trail + 19
            tile = Image.new('L', (30, 30))
            draw = ImageDraw.Draw(tile)
            bounds = draw.textbbox((0, 0), char, font=face)
            x = (30 - bounds[2] + bounds[0]) // 2 - bounds[0]
            y = (30 - bounds[3] + bounds[1]) // 2 - bounds[1]
            draw.text((x, y), char, font=face, fill=255)
            quantized = Image.frombytes('L', tile.size, bytes((choices[value] for value in tile.tobytes())))
            image.paste(quantized, (index % 16 * 30, index // 16 * 30))
            cells.append({'char': char, 'index': index})
    result = source[:1042] + image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    assert result[:1042] == source[:1042]
    return (result, {'glyphs': len(cells), 'cell_size': 30, 'face_size': 28, 'native_palette_preserved': True, 'mapping': cells})

def rebuild():
    OUT.mkdir(exist_ok=True)
    source = WORK / '死神と少女_简体中文修复候选_v0.2.0_适用1.0.2.zip'
    assert sha(source.read_bytes()) == OLD_SHA
    with zipfile.ZipFile(source) as package:
        payload = {n: package.read(n) for n in package.namelist() if n.startswith('atmosphere/')}
        extras = {n: package.read(n) for n in package.namelist() if not n.startswith('atmosphere/')}
    old_font = json.loads((WORK / 'repair_v0.2.0/font_summary.json').read_text('utf-8'))
    encoded = {c: bytes.fromhex(code) for c, code in old_font['text_encoding'].items()}
    reverse = {bytes.fromhex(row['code']): row['char'] for row in old_font['extension']}
    temporary = OUT / 'unpacked'
    temporary.mkdir(exist_ok=True)
    for name in ('SCRDATA.BIN', 'SCRDATA.ARC', 'FONTDATA.BIN', 'FONTDATA.ARC'):
        (temporary / name).write_bytes(payload[PREFIX + name])
    source_entries, raw_source = unpack(WORK / 'resources/SCRDATA.BIN', WORK / 'resources/SCRDATA.ARC')
    script_entries, scripts = unpack(temporary / 'SCRDATA.BIN', temporary / 'SCRDATA.ARC')
    full_keys = set((tuple(row) for row in json.loads((WORK / 'live_20261122/fullscreen_message_sources.json').read_text('utf-8'))))
    full = {(name, ident, op, offset) for name, ident, op, offset in full_keys}
    edit_rows = []
    scripts_output = {}
    count = Counter()
    for name, source_script in raw_source.items():
        original, error = shini.D.disasm(source_script)
        prior, error = shini.D.disasm(scripts[name])
        assert not error and len(original) == len(prior)
        output = bytearray(scripts[name][:16])
        for a, b in zip(original, prior):
            source_offset, op, size, ident, _ = a
            position, pop, psize, pid, _ = b
            assert (op, ident) == (pop, pid)
            operands = read_operands(scripts[name], position, psize)
            serialized = bytearray()
            for index, (kind, data) in enumerate(operands):
                key = (name, ident, op, source_offset)
                if key in full and kind == 3 and (op in (90, 252)):
                    text = read_text(data, reverse)
                    value, removed = normalize_fullscreen(text)
                    count['fullscreen_messages_checked'] += 1
                    count['internal_breaks_removed'] += removed
                    if value != text:
                        data = b''.join((encoded[c] if c in encoded else c.encode('cp932') for c in value))
                        count['fullscreen_fields_changed'] += 1
                        edit_rows.append({'script': name, 'id': ident, 'op': op, 'operand': index, 'source_offset': source_offset, 'source': text, 'translation': value, 'internal_breaks_removed': removed})
                serialized.append(kind)
                serialized.extend(data)
                if kind == 3:
                    serialized.append(0)
            output.extend(struct.pack('<HHH', op, len(serialized) + 6, ident))
            output.extend(serialized)
        end = prior[-1][0] + prior[-1][2] if prior else 16
        output.extend(scripts[name][end:])
        scripts_output[name] = bytes(output)
    index, raw = pack_archive(script_entries, scripts_output)
    payload[PREFIX + 'SCRDATA.BIN'] = index
    payload[PREFIX + 'SCRDATA.ARC'] = raw
    font_entries, fonts = unpack(temporary / 'FONTDATA.BIN', temporary / 'FONTDATA.ARC')
    reader = Map((WORK / 'main.flat').read_bytes())
    image = atlas(fonts['FONTMARU'])
    selected = {}
    missing = []
    with TTFont(FONT) as ft:
        cmap = ft.getBestCmap()
    codes = [bytes((value,)) for value in range(32, 256)]
    codes.extend((bytes((a, b)) for a in range(129, 240) for b in range(64, 253)))
    for code in codes:
        index = reader.index(int.from_bytes(code, 'big'))
        if index is None:
            continue
        try:
            char = code.decode('cp932')
        except UnicodeError:
            continue
        if len(char) != 1:
            continue
        if ord(char) in cmap:
            selected.setdefault(index, char)
        else:
            missing.append({'char': char, 'glyph': index})
    for char, code in encoded.items():
        index = reader.index(int.from_bytes(code, 'big'))
        if index is not None and ord(char) in cmap:
            selected[index] = char
    for row in old_font['extension']:
        selected[row['glyph']] = row['char']
    old_name_cell = reader.index(int.from_bytes('紗'.encode('cp932'), 'big'))
    selected[old_name_cell] = '纱'
    face = ImageFont.truetype(str(FONT), 55)
    for index, char in selected.items():
        image.paste(glyph(face, char), box(index))
    fonts['FONTMARU'] = fonts['FONTMARU'][:PIXELS] + image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    fonts['RUBYFILE'], ruby = redraw_ruby(fonts['RUBYFILE'])
    index, raw = pack_archive(font_entries, fonts)
    payload[PREFIX + 'FONTDATA.BIN'] = index
    payload[PREFIX + 'FONTDATA.ARC'] = raw
    queried = BUILD_ID.upper().rstrip('0')
    old_stem = Path(OLD_IPS).stem
    new_stem = Path(NEW_IPS).stem
    assert queried.ljust(64, '0') != old_stem.ljust(64, '0')
    assert queried.ljust(64, '0') == new_stem.ljust(64, '0')
    payload[NEW_IPS] = payload.pop(OLD_IPS)
    matching = {'old_ips_name': old_stem, 'new_ips_name': new_stem, 'queried_build_id': queried, 'old_name_matches': False, 'new_name_matches': True, 'rule': 'Eden CollectPatches uses case-sensitive equality after right-padding both names to 64 characters.', 'primary_source_file': 'live_20261122/eden_patch_manager.cpp', 'primary_source_sha256': sha((WORK / 'live_20261122/eden_patch_manager.cpp').read_bytes())}
    proof = {'fullscreen': dict(count), 'geometry': {'source': 'PRG_TEXT.SCR FULL_WINDOW_FRAME_ON/FULL_WINDOW_ON', 'set_rectangle_command': '0x50', 'x': 32, 'y': 32, 'width': 1856, 'height': 1024, 'formula': '8*2*2, 8*2*2, (480-16)*2*2, 256*2*2', 'native_width_consumer': '0x53cd8; automatic row boundary compares consumed X to supplied width'}, 'ips_matching': matching, 'main_wenkai_cells': len(selected), 'ruby_font': ruby, 'legacy_default_name': {'native_text': '紗', 'display_glyph': '纱', 'native_cell': old_name_cell, 'font': 'LXGWWenKai-Regular.ttf', 'custom_name_semantics_preserved': True}, 'unavailable_source_face_characters': missing, 'runtime_tested': False, 'previous_runtime_feedback': 'v0.2.0 invalidated: full-screen hard breaks, untranslated system prompts, legacy default-name glyph retained old font.', 'observed_screen': 'live_20261122/eden_printwindow.png'}
    report = json.loads(extras['校验报告.json'])
    report['patch_version'] = '0.3.0'
    report['live_feedback_repair'] = proof
    report['original_story_markup_preserved'] = 'Semantic markers preserved; proportional interior full-screen layout newlines removed.'
    extras['校验报告.json'] = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
    extras['全屏字体与加载修复.json'] = json.dumps(proof, ensure_ascii=False, indent=2).encode('utf-8')
    extras['SHA256SUMS.txt'] = ''.join((sha(value) + '  ' + name + '\n' for name, value in payload.items())).encode('ascii')
    extras['安装说明.txt'] = _ptp_config.value('text_data_8e8d4cfeb4').encode('utf-8')
    for name, data in fonts.items():
        (OUT / name).write_bytes(data)
    (OUT / 'font_summary.json').write_text(json.dumps({**old_font, 'font_sha256': sha(fonts['FONTMARU']), 'unicode_sha256': sha(fonts['UNICODE_SJIS']), 'all_wenkai_cells': {str(k): v for k, v in selected.items()}, 'ruby_font': ruby}, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'fullscreen_edits.json').write_text(json.dumps(edit_rows, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    target = WORK / '死神と少女_简体中文修复候选_v0.3.0_适用1.0.2.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as package:
        for name, data in {**payload, **extras}.items():
            package.writestr(name, data)
    with zipfile.ZipFile(target) as package:
        assert package.testzip() is None
        assert all((package.read(name) == data for name, data in payload.items()))
    print(json.dumps({'archive': str(target), 'archive_sha256': sha(target.read_bytes()), 'archive_bytes': target.stat().st_size, 'fullscreen': dict(count), 'wenkai_cells': len(selected), 'ruby_cells': ruby['glyphs'], 'ips_matching': matching, 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    rebuild()
