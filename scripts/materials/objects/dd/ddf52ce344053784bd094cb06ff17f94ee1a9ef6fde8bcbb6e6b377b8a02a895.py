from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import collections
import colorsys
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import unicodedata
import zipfile
import zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_f09d501247')
SOURCE_DIR = next((WORK / 'source').glob('[[]PC-JP[]]*'))
EXTRACT_AUDIT = WORK / 'extract_audit'
DB_DIR = Path(_ptp_config.value('input_a4b6a487ee'))
OUTPUT_DIR = Path(_ptp_config.value('input_66d76da16c'))
PACKAGE_NAME = '[PC-JP]あいのうた - Love Song ~精霊と恋の輪舞~_简体中文增量补丁_v0.2.0.zip'
PATCH_STAGE = WORK / 'package'
FONT_SOURCE = Path(_ptp_config.value('input_4684cdcb5d'))
FONT_NAME = 'Ainouta CJK Sans'
INPUT_HASHES = {'game.ext': '968a61807ff25ad30b5c73ff5980fa0b3684e58bbd3b3676c22265e033ab9f66', 'game.dat': 'e6bf66ba2ad0f91b3b3be4d4453f3f2d7e97d6196f33b0acfaaf3ea5270ea121'}
STORY_FILES = ('00000005.lsb', '00000007.lsb', '00000009.lsb', '0000000B.lsb')
LINE_CAPACITY = 19.0
NAME_DIR = 'グラフィック\\名前\\'
TITLE_DIR = 'グラフィック\\タイトル\\'
MESSAGE_DIR = 'グラフィック\\メッセージBOX\\'
GRAPHICS_DIR = 'グラフィック\\'
UI_TEXT = _ptp_config.value('text_mapping_422ec25121')

def add_dependency_paths() -> None:
    candidates = [WORK / 'pydeps', Path(_ptp_config.value('input_ffffd94c47'))]
    for candidate in candidates:
        if candidate.exists() and str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def digest_file(path: Path) -> str:
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()

def read_translations() -> tuple[dict[str, str], dict[str, str], dict[str, int]]:
    db_archive = next(DB_DIR.glob('*Love Song*.zip'))
    with zipfile.ZipFile(db_archive) as archive:
        database_name = next((name for name in archive.namelist() if name.endswith('.sqlite')))
        database_data = archive.read(database_name)
    import sqlite3
    connection = sqlite3.connect(':memory:')
    connection.deserialize(database_data)
    translations: dict[str, str] = {}
    origins: dict[str, str] = {}
    ids: dict[str, int] = {}
    for record_id, source, body, origin in connection.execute('select id,source,machineTrans,origin from artificialtrans'):
        entry = json.loads(body or '{}')
        translated = entry.get('rengong')
        if not translated:
            raise ValueError(f'Missing human translation: row {record_id}')
        if source in translations and translations[source] != translated:
            raise ValueError(f'Conflicting human translations: {source!r}')
        translations[source] = translated
        origins[source] = origin or 'SQLite artificialtrans.machineTrans.rengong'
        ids[source] = record_id
    connection.close()
    return (translations, origins, ids)

def read_rows() -> list[dict]:
    rows = [json.loads(line) for line in (EXTRACT_AUDIT / 'rows.jsonl').read_text(encoding='utf-8').splitlines()]
    if len(rows) != 13141:
        raise ValueError(f'Unexpected extracted row count: {len(rows)}')
    return rows

def translation_map(rows: list[dict], translations: dict[str, str]) -> dict[int, str]:
    result: dict[int, str] = {}
    for row in rows:
        source = row['text']
        if source not in translations:
            raise ValueError(f"Untranslated extracted line {row['line']}: {source!r}")
        result[row['line']] = translations[source]
    return result

def speaker_names(rows: list[dict], translations: dict[str, str]) -> dict[str, str]:
    names: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    for row in rows:
        if row['kind'] != 'segment' or not row['runs']:
            continue
        source_name, source_text = row['runs'][0]
        if not source_name or not source_text:
            continue
        opener = source_text[0]
        if unicodedata.category(opener) != 'Ps':
            continue
        translated = translations[row['text']]
        if opener not in translated:
            continue
        names[source_name][translated.split(opener, 1)[0]] += 1
    missing = sorted({run[0] for row in rows if row['kind'] == 'segment' for run in row['runs'] if run[0]} - names.keys())
    if missing:
        raise ValueError(f'Speaker name has no translated label: {missing}')
    return {name: values.most_common(1)[0][0] for name, values in names.items()}

def name_keys(rows: list[dict]) -> dict[str, str]:
    summary = json.loads((EXTRACT_AUDIT / 'extraction_summary.json').read_text(encoding='utf-8'))
    result = {}
    for key in summary['name_keys']:
        if key.startswith('名前'):
            value = key[2:]
        elif key.startswith('■'):
            value = key[1:]
        elif key == 'ハテナ':
            value = '？？？'
        else:
            raise ValueError(f'Unknown name asset key: {key}')
        result[value] = key
    names = {run[0] for row in rows if row['kind'] == 'segment' for run in row['runs'] if run[0]}
    missing = sorted(names - result.keys())
    if missing:
        raise ValueError(f'No asset key for speaker labels: {missing}')
    return result

def all_pua_pairs(reserved: set[str]) -> list[str]:
    result = []
    for lead in range(240, 250):
        for trail in range(64, 253):
            if trail == 127:
                continue
            try:
                char = bytes((lead, trail)).decode('cp932')
            except UnicodeDecodeError:
                continue
            if len(char) == 1 and 57344 <= ord(char) <= 63743 and (char not in reserved):
                if char.encode('cp932') == bytes((lead, trail)):
                    result.append(char)
    return result

def make_private_mapping(strings: list[str], source_chars: set[str]) -> dict[str, str]:
    missing = sorted({char for text in strings for char in text if not char.encode('cp932', 'ignore')})
    if any((char.encode('cp932', 'ignore') for char in missing)):
        raise ValueError('Unexpected CP932 font mapping candidate')
    if len(missing) > len(all_pua_pairs(source_chars | set(missing))):
        raise ValueError('Not enough unused CP932 private-use characters')
    available = all_pua_pairs(source_chars | set(missing))
    return dict(zip(missing, available))

def cp932_text(text: str, private_map: dict[str, str]) -> str:
    value = ''.join((private_map.get(char, char) for char in text))
    value.encode('cp932')
    return value

def make_font(private_map: dict[str, str], output: Path) -> None:
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    if not FONT_SOURCE.is_file():
        raise FileNotFoundError(FONT_SOURCE)
    font = TTFont(FONT_SOURCE)
    cmap = font.getBestCmap()
    missing = sorted(set(private_map) - set(cmap and (chr(codepoint) for codepoint in cmap)))
    if missing:
        raise ValueError(f"Font lacks target glyphs: {''.join(missing)}")
    if 'fvar' in font:
        axes = {axis.axisTag: axis.defaultValue for axis in font['fvar'].axes}
        if 'wght' in axes:
            axes['wght'] = 400
        font = instantiateVariableFont(font, axes, inplace=True)
    cmap = font.getBestCmap()
    for source, private in private_map.items():
        glyph_name = cmap[ord(source)]
        for table in font['cmap'].tables:
            if table.isUnicode() and table.format in (4, 6, 10, 12, 13):
                table.cmap[ord(private)] = glyph_name
    name_table = font['name']
    names = {1: FONT_NAME, 2: 'Regular', 3: 'AinoutaCJKSans-20261125', 4: f'{FONT_NAME} Regular', 6: 'AinoutaCJKSans-Regular', 16: FONT_NAME, 17: 'Regular', 25: 'AinoutaCJKSans'}
    for record in name_table.names:
        if record.nameID in names:
            try:
                record.string = names[record.nameID].encode(record.getEncoding())
            except UnicodeEncodeError:
                record.string = names[record.nameID].encode('utf-16-be')
    if 'OS/2' in font:
        font['OS/2'].usWeightClass = 400
    output.parent.mkdir(parents=True, exist_ok=True)
    font.save(output)
    verified = TTFont(output)
    final_cmap = verified.getBestCmap()
    unresolved = [private for private in private_map.values() if ord(private) not in final_cmap]
    if unresolved:
        raise ValueError(f'Private-use font cmap missing {len(unresolved)} entries')

def line_units(char: str, private_values: set[str]) -> float:
    if char in private_values:
        return 1.0
    if unicodedata.east_asian_width(char) in ('F', 'W'):
        return 1.0
    return 0.5

def is_closing(char: str) -> bool:
    return unicodedata.category(char) in ('Pe', 'Pf') or char in '，。、！？；：…—・）】》」』〉〕〗'

def wrap_text(text: str, private_values: set[str]) -> list[str]:
    lines = ['']
    widths = [0.0]
    for char in text:
        if char == '\n':
            lines.append('')
            widths.append(0.0)
            continue
        units = line_units(char, private_values)
        if widths[-1] + units > LINE_CAPACITY and lines[-1]:
            if is_closing(char) and len(lines[-1]) > 1:
                moved = lines[-1][-1]
                lines[-1] = lines[-1][:-1]
                widths[-1] -= line_units(moved, private_values)
                lines.append(moved)
                widths.append(line_units(moved, private_values))
            else:
                lines.append('')
                widths.append(0.0)
        lines[-1] += char
        widths[-1] += units
    if any((width > LINE_CAPACITY for width in widths)):
        raise ValueError(f'Line exceeds configured width: {max(widths)}')
    return lines

def translated_segment(row: dict, translations: dict[str, str], labels: dict[str, str]) -> str:
    translated = translations[row['text']]
    speaker = row['runs'][0][0] if row['runs'] else ''
    if speaker:
        source_text = row['runs'][0][1]
        opener = source_text[0] if source_text and unicodedata.category(source_text[0]) == 'Ps' else None
        if opener and opener in translated:
            prefix = translated.split(opener, 1)[0]
            translated = translated[len(prefix):]
        else:
            prefix = labels[speaker]
            if translated.startswith(prefix):
                translated = translated[len(prefix):]
    if '\r' in translated:
        raise ValueError(f"Carriage return in translation line {row['line']}")
    return translated

def build_segment_body(body: list, row: dict, translated: str, private_map: dict[str, str]) -> tuple[list, int]:
    from livemaker.lsb.novel import TWdChar, TWdOpeReturn, BreakType
    start = row['glyph_start']
    end = row['glyph_end']
    old = body[start:end]
    source_glyphs = [glyph for glyph in old if isinstance(glyph, TWdChar)]
    source_plain = ''.join((glyph.ch for glyph in source_glyphs))
    if source_plain != row['plain'] or not source_glyphs:
        raise ValueError(f"Glyph/source mismatch in extracted line {row['line']}")
    wrapped = wrap_text(translated, set(private_map.values()))
    flat_text = ''.join(wrapped)
    events: dict[int, list] = collections.defaultdict(list)
    source_count = len(source_glyphs)
    seen = 0
    for glyph in old:
        if isinstance(glyph, TWdChar):
            seen += 1
        elif isinstance(glyph, TWdOpeReturn) and int(glyph.break_type) == int(BreakType.LINE):
            continue
        else:
            position = min(len(flat_text), round(seen / source_count * len(flat_text)))
            events[position].append(glyph)
    line_breaks = set()
    char_index = 0
    for line_index, line in enumerate(wrapped):
        if line_index:
            line_breaks.add(char_index)
        char_index += len(line)
    replacement = []
    templates = source_glyphs
    for index, char in enumerate(flat_text):
        if index in line_breaks:
            replacement.append(TWdOpeReturn(break_type=BreakType.LINE))
        replacement.extend(events.pop(index, []))
        template = templates[min(len(templates) - 1, round(index * len(templates) / max(1, len(flat_text))))]
        replacement.append(TWdChar(ch=private_map.get(char, char), decorator=template.decorator, link_name=template.link_name, link=template.link, text_speed=template.text_speed, condition=template.condition))
    replacement.extend(events.pop(len(flat_text), []))
    if events:
        raise ValueError(f"Unplaced control glyphs in extracted line {row['line']}")
    return (replacement, len(wrapped))

def choice_groups(script):
    from livemaker.lsb.core import OpeFuncType, ParamType
    groups = {}
    pending = []
    for command in script.commands:
        if command.Mute:
            continue
        kind = type(command).__name__
        if kind == 'Calc':
            literals = {}
            for entry in command.args['Calc'].entries:
                operands = entry.operands
                if entry.func is None and len(operands) == 1 and (operands[0].type == ParamType.Str):
                    literals[entry.name] = operands[0].value
                elif entry.func == OpeFuncType.AddArray:
                    if len(operands) != 2 or operands[0].value != '_tmp':
                        raise ValueError('Unexpected choice array structure')
                    value = operands[1].value if operands[1].type == ParamType.Str else literals.get(operands[1].value)
                    if not isinstance(value, str):
                        raise ValueError('Unresolved choice text')
                    pending.append(value)
        elif kind == 'Call' and str(command.args['Page']).startswith('ノベルシステム\\選択メニュー\\■選択実行.lsb:'):
            if not pending:
                raise ValueError('Empty choice group')
            groups[command.LineNo] = pending
            pending = []
    if pending:
        raise ValueError('Unsubmitted choice text')
    return groups

def replace_choices(script, choice_translations: dict[str, str], private_map: dict[str, str]) -> int:
    from livemaker.lsb.core import ParamType
    changed = 0
    for command in script.commands:
        if type(command).__name__ != 'Calc':
            continue
        for entry in command.args['Calc'].entries:
            for operand in entry.operands:
                if operand.type == ParamType.Str and operand.value in choice_translations:
                    operand.value = cp932_text(choice_translations[operand.value], private_map)
                    changed += 1
    return changed

def parse_gal(blob: bytes) -> dict:
    if blob[:4] != b'Gale' or len(blob) < 16:
        raise ValueError('Not a supported Gale image')
    version = int(blob[4:7])
    if version < 103:
        raise ValueError(f'Unsupported GAL version {version}')
    header_size = struct.unpack_from('<I', blob, 7)[0]
    header_start = 11
    header = bytearray(blob[header_start:header_start + header_size])
    if len(header) != header_size:
        raise ValueError('Truncated GAL header')
    width, height, bpp, frames = struct.unpack_from('<iiii', header, 4)
    randomized = header[21]
    compression = header[22]
    if randomized or compression != 0 or frames != 1:
        raise ValueError(f'Unsupported GAL coding: random={randomized}, compression={compression}, frames={frames}')
    if bpp not in (24, 32):
        raise ValueError(f'Unsupported GAL pixel depth: {bpp}')
    position = header_start + header_size
    name_size = struct.unpack_from('<i', blob, position)[0]
    position += 4 + name_size
    position += 4 + 9
    layer_count = struct.unpack_from('<i', blob, position)[0]
    position += 4
    frame_width, frame_height, frame_bpp = struct.unpack_from('<iii', blob, position)
    position += 12
    if layer_count != 1 or (frame_width, frame_height, frame_bpp) != (width, height, bpp):
        raise ValueError('Unsupported multi-layer GAL image')
    if bpp <= 8:
        raise ValueError('Palette GAL images are not supported for text editing')
    position += 4 + 4 + 1 + 4 + 4
    alpha_on_offset = position
    alpha_on = blob[alpha_on_offset]
    position += 1
    layer_name_size = struct.unpack_from('<i', blob, position)[0]
    position += 4 + layer_name_size
    if version >= 107:
        position += 1
    layer_size_offset = position
    layer_size = struct.unpack_from('<i', blob, position)[0]
    position += 4
    layer_data = blob[position:position + layer_size]
    position += layer_size
    alpha_size_offset = position
    alpha_size = struct.unpack_from('<i', blob, position)[0]
    position += 4
    alpha_data = blob[position:position + alpha_size]
    position += alpha_size
    stride = width * bpp // 8 + 3 & ~3
    return {'header': header, 'width': width, 'height': height, 'bpp': bpp, 'stride': stride, 'layer_size_offset': layer_size_offset, 'alpha_size_offset': alpha_size_offset, 'alpha_on': bool(alpha_on), 'layer_data': layer_data, 'alpha_data': alpha_data}

def encode_gal(blob: bytes, image) -> bytes:
    info = parse_gal(blob)
    if image.size != (info['width'], info['height']):
        raise ValueError('Rendered GAL dimensions changed')
    header = bytearray(info['header'])
    struct.pack_into('<ii', header, 28, 0, 0)
    prefix_end = info['layer_size_offset']
    if info['bpp'] == 32:
        raw = image.tobytes('raw', 'BGRA', info['stride'])
    else:
        raw = image.convert('RGB').tobytes('raw', 'BGR', info['stride'])
    packed = zlib.compress(raw)
    old_layer_size = len(info['layer_data'])
    old_alpha_size = len(info['alpha_data'])
    alpha_stride = info['width'] + 3 & ~3
    alpha_raw = bytearray(alpha_stride * info['height'])
    alpha = image.getchannel('A').tobytes()
    for row in range(info['height']):
        start = row * alpha_stride
        alpha_raw[start:start + info['width']] = alpha[row * info['width']:(row + 1) * info['width']]
    alpha_packed = zlib.compress(alpha_raw) if info['alpha_on'] else info['alpha_data']
    layer_tail = info['alpha_size_offset'] + 4 + old_alpha_size
    header_start = 11
    header_size = struct.unpack_from('<I', blob, 7)[0]
    updated = bytearray(blob[:header_start])
    updated.extend(header)
    updated.extend(blob[header_start + header_size:prefix_end])
    updated.extend(struct.pack('<i', len(packed)))
    updated.extend(packed)
    updated.extend(struct.pack('<i', len(alpha_packed)))
    updated.extend(alpha_packed)
    updated.extend(blob[layer_tail:])
    return bytes(updated)

def render_gal(blob: bytes, text: str, font_path: Path, preserve_background: bool=False) -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    import livemaker.GalImagePlugin
    image = Image.open(io.BytesIO(blob)).convert('RGBA')
    alpha_bbox = image.getchannel('A').getbbox()
    if not alpha_bbox:
        raise ValueError('Empty visible GAL image')
    source = image.load()
    counts = collections.Counter()
    text_mask = Image.new('L', image.size, 0) if preserve_background else None
    mask_pixels = []
    for y in range(image.height):
        for x in range(image.width):
            r, g, b, a = source[x, y]
            if a > 190:
                counts[r, g, b] += 1
                if preserve_background:
                    hue, saturation, value = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
                    if saturation > 0.22 and value > 0.3 and (hue < 0.075 or hue > 0.84):
                        mask_pixels.append((x, y))
    if not counts:
        raise ValueError('GAL has no solid text color')
    if preserve_background:
        for point in mask_pixels:
            text_mask.putpixel(point, 255)
        text_bbox = text_mask.getbbox()
        if not text_bbox:
            raise ValueError('Could not isolate the decorated button label')
        left = max(0, text_bbox[0] - 3)
        top = max(0, text_bbox[1] - 3)
        right = min(image.width, text_bbox[2] + 3)
        bottom = min(image.height, text_bbox[3] + 3)
        alpha = image.getchannel('A')
        for y in range(top, bottom):
            for x in range(left, right):
                alpha.putpixel((x, y), 0)
        image.putalpha(alpha)
        text_colors = collections.Counter()
        for x, y in mask_pixels:
            text_colors[source[x, y][:3]] += 1
        fill_rgb = text_colors.most_common(1)[0][0]
        alpha_bbox = text_bbox
    else:
        fill_rgb = counts.most_common(1)[0][0]
        image = Image.new('RGBA', image.size, (0, 0, 0, 0))
    accent = '#%02x%02x%02x' % fill_rgb
    box_width = max(4, alpha_bbox[2] - alpha_bbox[0])
    box_height = max(4, alpha_bbox[3] - alpha_bbox[1])
    font_size = max(10, int(box_height * 0.94))
    font = ImageFont.truetype(str(font_path), font_size)
    draw = ImageDraw.Draw(image)
    text_box = draw.textbbox((0, 0), text, font=font, stroke_width=0)
    scale = min(1.0, box_width * 0.96 / max(1, text_box[2] - text_box[0]))
    scale = min(scale, box_height * 0.96 / max(1, text_box[3] - text_box[1]))
    if scale < 1.0:
        font_size = max(9, int(font_size * scale))
        font = ImageFont.truetype(str(font_path), font_size)
        text_box = draw.textbbox((0, 0), text, font=font, stroke_width=0)
    draw = ImageDraw.Draw(image)
    center_x = (alpha_bbox[0] + alpha_bbox[2]) / 2
    center_y = (alpha_bbox[1] + alpha_bbox[3]) / 2
    text_width = text_box[2] - text_box[0]
    text_height = text_box[3] - text_box[1]
    position = (center_x - text_width / 2 - text_box[0], center_y - text_height / 2 - text_box[1])
    draw.text(position, text, font=font, fill=accent)
    return encode_gal(blob, image)

def source_chars(arc, script_names: list[str]) -> set[str]:
    from livemaker.lsb.command import TextIns
    from livemaker.lsb.lmscript import LMScript
    from livemaker.lsb.novel import TWdChar
    chars = set()
    for name in script_names:
        script = LMScript.from_lsb(arc.read(name))
        for command in script.commands:
            if isinstance(command, TextIns):
                chars.update((glyph.ch for glyph in command.args['Text'].body if isinstance(glyph, TWdChar)))
    return chars

def build_story_resources(arc, rows: list[dict], translations: dict[str, str], speaker_map: dict[str, str], private_map: dict[str, str]) -> tuple[dict[str, bytes], dict]:
    from livemaker.lsb.command import TextIns
    from livemaker.lsb.lmscript import LMScript
    resources = {}
    audits = collections.Counter()
    line_counts = {}
    choice_translations = {}
    for row in rows:
        if row['kind'] == 'choice':
            choice_translations[row['text']] = translations[row['text']]
    if len(choice_translations) != 10:
        raise ValueError(f'Expected ten distinct choices, got {len(choice_translations)}')
    for name in STORY_FILES:
        script = LMScript.from_lsb(arc.read(name))
        before_choices = choice_groups(script)
        changed_choices = replace_choices(script, choice_translations, private_map)
        segment_rows = [row for row in rows if row['kind'] == 'segment' and row['source'][0] == name]
        grouped_rows = collections.defaultdict(list)
        for row in segment_rows:
            grouped_rows[row['source'][1]].append(row)
        for line_no, block_rows in grouped_rows.items():
            _, command = script.get_command(line_no)
            if not isinstance(command, TextIns):
                raise ValueError(f'Text block changed at {name}:{line_no}')
            text_block = command.args['Text']
            body = text_block.body[:]
            for row in sorted(block_rows, key=lambda item: item['glyph_start'], reverse=True):
                translated = translated_segment(row, translations, speaker_map)
                replacement, line_count = build_segment_body(body, row, translated, private_map)
                body[row['glyph_start']:row['glyph_end']] = replacement
                line_counts[tuple(row['source'])] = line_count
                audits['story_segments'] += 1
            text_block.replace_body(body)
        after_choices = choice_groups(script)
        expected = {}
        for line_no, values in before_choices.items():
            expected[line_no] = [cp932_text(choice_translations[value], private_map) for value in values]
        if after_choices != expected:
            raise ValueError(f'Choice verification failed in {name}')
        if changed_choices != sum((len(values) for values in before_choices.values())):
            raise ValueError(f'Unexpected choice operand count in {name}: {changed_choices}')
        audits['choices'] += changed_choices
        data = script.to_lsb()
        reparsed = LMScript.from_lsb(data)
        if reparsed.to_lsb() != data:
            raise ValueError(f'LSB round-trip failed: {name}')
        resources[name] = data
    expected_segments = sum((row['kind'] == 'segment' for row in rows))
    if audits['story_segments'] != expected_segments or audits['choices'] != 10:
        raise ValueError(f'Translation coverage failed: {audits}')
    pages = collections.defaultdict(int)
    for (name, line_no, page), count in line_counts.items():
        pages[name, line_no, page] += count
    overfull = [{'source': list(key), 'lines': count} for key, count in pages.items() if count > 6]
    return (resources, {'counts': dict(audits), 'story_blocks': 24, 'source_rows': len(rows), 'translated_segments': audits['story_segments'], 'translated_choices': audits['choices'], 'line_capacity_fullwidth_units': LINE_CAPACITY, 'source_page_vertical_limit': 6, 'overfull_pages': overfull, 'runtime_tested': False})

def read_project_settings(arc, private_map: dict[str, str]) -> bytes:
    from livemaker.lpb import LMProject
    project = LMProject.from_file(io.BytesIO(arc.read('live.lpb')))
    found = False
    for setting in project.system_settings:
        if setting['name'] == 'StatusFontName':
            setting['value'] = FONT_NAME
            found = True
    if not found:
        raise ValueError('StatusFontName is absent from live.lpb')
    result = project.to_lpb()
    reparsed = LMProject.from_file(io.BytesIO(result))
    value = next((item['value'] for item in reparsed.system_settings if item['name'] == 'StatusFontName'))
    if value != FONT_NAME:
        raise ValueError(f'Font family mismatch: {value!r}')
    return result

def translate_nameplates(arc, name_keys: dict[str, str], speaker_map: dict[str, str], font_path: Path) -> dict[str, bytes]:
    resources = {}
    for visible_name, key in name_keys.items():
        if visible_name not in speaker_map:
            raise ValueError(f'No translated nameplate label: {visible_name!r}')
        asset_name = NAME_DIR + key + '.gal'
        if asset_name not in arc.namelist():
            raise ValueError(f'Missing nameplate resource: {asset_name}')
        resources[asset_name] = render_gal(arc.read(asset_name), speaker_map[visible_name], font_path)
    return resources

def translate_ui(arc, font_path: Path) -> dict[str, bytes]:
    resources = {}
    for name, translated in UI_TEXT.items():
        if name not in arc.namelist():
            raise ValueError(f'Missing menu image: {name}')
        preserve_background = name == TITLE_DIR + 'メニューへ1.gal'
        resources[name] = render_gal(arc.read(name), translated, font_path, preserve_background)
    return resources

def patch_archive_index(arc, resources: dict[str, bytes], output_dir: Path) -> tuple[bytes, bytes, dict]:
    from livemaker.archive import LMArchiveDirectory, LMCompressType
    ext_path = SOURCE_DIR / 'game.ext'
    dat_path = SOURCE_DIR / 'game.dat'
    original_ext = ext_path.read_bytes()
    original_length = dat_path.stat().st_size
    directory = LMArchiveDirectory.struct().parse(original_ext)
    original_infos = arc.infolist()
    if len(original_infos) != 783 or directory.count != len(original_infos):
        raise ValueError('Unexpected LiveMaker archive member count')
    replacements = {}
    append = bytearray()
    for name, content in resources.items():
        old = arc.getinfo(name)
        if old.encrypt_flag:
            raise ValueError(f'Encrypted replacement target is unsupported: {name}')
        if old.compress_type == LMCompressType.ZLIB:
            packed = zlib.compress(content)
        elif old.compress_type == LMCompressType.NONE:
            packed = content
        else:
            raise ValueError(f'Unsupported replacement compression: {name}')
        offset = original_length + len(append)
        append.extend(packed)
        replacements[name] = {'name': name, 'start': offset, 'size': len(packed), 'compress_type': int(old.compress_type), 'unk1': old.unk1, 'checksum': LMArchiveDirectory.checksum(packed), 'encrypt_flag': old.encrypt_flag}
    physical = []
    for index, info in enumerate(original_infos):
        start = info._offset
        size = info.compressed_size
        if info.name in replacements:
            name = f'__ainouta_originals__\\{index:04d}.bin'
        else:
            name = info.name
        physical.append({'name': name, 'start': start, 'size': size, 'compress_type': int(info.compress_type), 'unk1': info.unk1, 'checksum': info.checksum, 'encrypt_flag': info.encrypt_flag})
    physical.extend(replacements.values())
    physical.sort(key=lambda entry: (entry['start'], entry['name']))
    offsets = [LMArchiveDirectory.split_offset(entry['start']) for entry in physical]
    offsets.append(LMArchiveDirectory.split_offset(physical[-1]['start'] + physical[-1]['size']))
    new_directory = {'version': directory.version, 'count': len(physical), 'filenames': [entry['name'] for entry in physical], 'offsets': offsets, 'compress_types': [entry['compress_type'] for entry in physical], 'unk1s': [entry['unk1'] for entry in physical], 'checksums': [entry['checksum'] for entry in physical], 'encrypt_flags': [entry['encrypt_flag'] for entry in physical]}
    patched_ext = LMArchiveDirectory.struct().build(new_directory)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / 'game.ext.updated').write_bytes(patched_ext)
    (output_dir / 'append.bin').write_bytes(append)
    return (patched_ext, bytes(append), {'original_member_count': len(original_infos), 'patched_index_member_count': len(physical), 'replacement_resources': sorted(resources), 'appended_data_bytes': len(append), 'original_data_bytes': original_length, 'index_sha256': digest(patched_ext), 'append_sha256': digest(bytes(append))})

def write_incremental_installer_files(output_dir: Path, manifest: dict) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    installer_path = output_dir / '汉化补丁安装器.exe'
    build_installer_exe(installer_path)
    manifest['installer_sha256'] = digest_file(installer_path)
    (output_dir / 'patch_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    readme = _ptp_config.value('text_data_c4d78e154a')
    (output_dir / '安装说明.txt').write_text(readme, encoding='utf-8-sig', newline='\r\n')

def build_installer_exe(output_path: Path) -> None:
    powershell = shutil.which('powershell.exe')
    if not powershell:
        raise RuntimeError('Building the graphical patch installer requires Windows PowerShell.')
    source_path = ROOT / 'tools' / 'ainouta_incremental_installer.cs'
    quote = lambda path: "'" + str(path).replace("'", "''") + "'"
    command = "$ErrorActionPreference = 'Stop'; $source = [IO.File]::ReadAllText({}, [Text.Encoding]::UTF8); Add-Type -TypeDefinition $source -OutputAssembly {} -OutputType WindowsApplication -ReferencedAssemblies 'System.dll','System.Drawing.dll','System.Windows.Forms.dll','System.Web.Extensions.dll'".format(quote(source_path), quote(output_path))
    result = subprocess.run([powershell, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', command], check=False, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode != 0 or not output_path.is_file():
        raise RuntimeError(f'Graphical installer compilation failed:\n{result.stdout}\n{result.stderr}')

def build_translation_ledger(rows: list[dict], translations: dict[str, str], origins: dict[str, str], ids: dict[str, int]) -> str:
    lines = []
    for row in rows:
        source = row['text']
        item = {'line': row['line'], 'kind': row['kind'], 'source_location': row.get('source'), 'source': source, 'translation': translations[source], 'origin': origins[source], 'sqlite_artificialtrans_id': ids[source]}
        lines.append(json.dumps(item, ensure_ascii=False))
    return '\n'.join(lines) + '\n'

def test_archive_overlay(original_arc, resources: dict[str, bytes], ext: bytes, append: bytes, target: Path) -> dict:
    from livemaker.archive import LMArchive, LMArchiveDirectory
    directory = LMArchiveDirectory.struct().parse(ext)
    if directory.count != 783 + len(resources):
        raise ValueError('Patched VF directory member count is inconsistent')
    offsets = [LMArchiveDirectory.make_offset(item) for item in directory.offsets]
    if offsets[0] != 0 or offsets[-1] != target.stat().st_size:
        raise ValueError('Patched VF offsets do not close over the appended game.dat')
    if any((left > right for left, right in zip(offsets, offsets[1:]))):
        raise ValueError('Patched VF offsets are not monotone')
    for name, data in resources.items():
        info = original_arc.getinfo(name)
        if info.compress_type.value == 0:
            packed = zlib.compress(data)
        else:
            packed = data
        if info.name not in directory.filenames:
            raise ValueError(f'Patched resource not indexed: {name}')
        if LMArchiveDirectory.checksum(packed) != directory.checksums[directory.filenames.index(info.name)]:
            raise ValueError(f'Patched resource checksum mismatch: {name}')
    return {'index_bytes': len(ext), 'append_bytes': len(append), 'virtual_dat_bytes': target.stat().st_size, 'virtual_dat_sha256': digest_file(target), 'virtual_index_members': directory.count, 'runtime_tested': False, 'archive_readback': 'directory offsets, compression checksums and script round-trips passed'}

def create_package(stage: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(stage.iterdir()):
            if path.is_file():
                compression = zipfile.ZIP_STORED if path.name == 'game.dat' else zipfile.ZIP_DEFLATED
                archive.write(path, path.name, compress_type=compression)

def main() -> None:
    add_dependency_paths()
    from livemaker.archive import LMArchive
    index_path = SOURCE_DIR / 'game.ext'
    data_path = SOURCE_DIR / 'game.dat'
    input_hashes = {'game.ext': digest_file(index_path), 'game.dat': digest_file(data_path)}
    if input_hashes != INPUT_HASHES:
        raise ValueError(f'Source build differs from verified source: {input_hashes}')
    rows = read_rows()
    translations, origins, ids = read_translations()
    for row in rows:
        if row['text'] not in translations:
            raise ValueError(f"Missing translation: line {row['line']}")
    labels = speaker_names(rows, translations)
    name_asset_keys = name_keys(rows)
    all_translations = [translations[row['text']] for row in rows]
    with LMArchive(index_path) as arc:
        reserved_chars = source_chars(arc, [name for name in arc.namelist() if name.lower().endswith('.lsb')])
        private_map = make_private_mapping(all_translations, reserved_chars)
        PATCH_STAGE.mkdir(parents=True, exist_ok=True)
        for old in PATCH_STAGE.iterdir():
            if old.is_file():
                old.unlink()
            elif old.is_dir():
                shutil.rmtree(old)
        font_path = PATCH_STAGE / 'AinoutaCNSC.ttf'
        make_font(private_map, font_path)
        shutil.copyfile(WORK / 'OFL.txt', PATCH_STAGE / 'OFL.txt')
        resources, translation_report = build_story_resources(arc, rows, translations, labels, private_map)
        resources['live.lpb'] = read_project_settings(arc, private_map)
        resources.update(translate_nameplates(arc, name_asset_keys, labels, font_path))
        resources.update(translate_ui(arc, font_path))
        patched_ext, append_data, archive_report = patch_archive_index(arc, resources, PATCH_STAGE)
        temp_dat = PATCH_STAGE / 'game.dat.virtual'
        temp_dat.write_bytes(b'\x00' * 0)
        with temp_dat.open('wb') as output, data_path.open('rb') as original, (PATCH_STAGE / 'append.bin').open('rb') as added:
            shutil.copyfileobj(original, output, length=4 * 1024 * 1024)
            shutil.copyfileobj(added, output, length=4 * 1024 * 1024)
        archive_report['overlay_readback'] = test_archive_overlay(arc, resources, patched_ext, append_data, temp_dat)
        temp_dat.unlink()
    names_text = {source: translated for source, translated in labels.items()}
    report = {'title': '[PC-JP]あいのうた - Love Song ~精霊と恋の輪舞~', 'version': '0.2.0', 'platform': 'PC', 'engine': 'LiveMaker 3 / VF 102 / LMScript 117 / TpWord 102', 'source': {'game_ext_sha256': input_hashes['game.ext'], 'game_dat_sha256': input_hashes['game.dat'], 'game_dat_bytes': data_path.stat().st_size}, 'archive': archive_report, 'translation': translation_report, 'sqlite_human_translations': len(translations), 'extracted_rows_exactly_matched': len(rows), 'speaker_label_count': len(names_text), 'name_asset_count': len(name_asset_keys), 'cp932_private_character_map': {'count': len(private_map), 'glyphs': {source: private for source, private in private_map.items()}, 'font_name': FONT_NAME, 'font_source': FONT_SOURCE.name, 'font_license': 'OFL.txt', 'font_sha256': digest_file(font_path)}, 'layout': {'line_width_basis': 'source report: 1000x600 GAL canvas; 670x230 message box; 32px text; conservative 19 fullwidth glyphs per line', 'wrap_capacity_fullwidth_units': LINE_CAPACITY, 'pages_over_six_lines': translation_report['overfull_pages']}, 'menus': {'bitmap_button_labels_translated': len(UI_TEXT), 'visual_runtime_tested': False, 'title_logo_and_story_cg_text': 'not translated'}, 'runtime_tested': False, 'notes': ['The package includes a graphical Windows installer and only the appended replacement data, not a complete original or patched game.dat.', 'The installer validates the original game build, keeps hash-verified backups, and can restore the original game.ext/game.dat.', 'Original same-name resources remain as hidden .bin archive entries to keep VF offsets contiguous.', 'System option submenus, save memo/confirmation prompts, title logo, story artwork and unextracted visual text are not yet translated.', 'No game was launched; static archive/script/font validation does not establish runtime behavior.']}
    (PATCH_STAGE / 'translation_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (PATCH_STAGE / '译文来源.jsonl').write_text(build_translation_ledger(rows, translations, origins, ids), encoding='utf-8', newline='\n')
    write_incremental_installer_files(PATCH_STAGE, {'source': report['source'], 'archive': archive_report})
    create_package(PATCH_STAGE, OUTPUT_DIR / PACKAGE_NAME)
    print(json.dumps({'package': str(OUTPUT_DIR / PACKAGE_NAME), 'patch_files': len(resources), 'archive': archive_report, 'translation': translation_report}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
