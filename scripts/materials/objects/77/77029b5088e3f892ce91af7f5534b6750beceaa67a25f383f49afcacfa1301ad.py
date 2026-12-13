import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import io
import json
import re
import sqlite3
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(_ptp_config.value('input_779035e9ed'))
TOOL_DIR = Path(__file__).parent / 'hunex'
FONT_PATH = Path(_ptp_config.value('input_21ce72baaa'))
TABLE_START = 2187208
TABLE_END = 2193742
SECTOR_SIZE = 2048
DATA_START = 8
NULL_ENTRY = (65535, 65535, 65535, 65535)
NAME_LABELS = _ptp_config.value('name_labels_433760152a')
UI_OVERRIDES = _ptp_config.value('ui_overrides_5ee6366d7e')
sys.path.insert(0, str(TOOL_DIR))
from pshx_tools_mzx_comp_mzx0 import mzx0_compress
from pshx_tools_mzx_decomp_mzx0 import mzx0_decompress

def parse_mrg(data):
    if data[:6] != b'mrgd00':
        return None
    count = struct.unpack_from('<H', data, 6)[0]
    data_start = DATA_START + count * 8
    entries = []
    descriptors = []
    for index in range(count):
        descriptor = struct.unpack_from('<HHHH', data, DATA_START + index * 8)
        descriptors.append(descriptor)
        sector, offset, size_sectors, size_low = descriptor
        if descriptor == NULL_ENTRY:
            entries.append(None)
            continue
        start = data_start + sector * SECTOR_SIZE + offset
        size = (size_sectors - 1) // 32 * 65536 + size_low
        if size == 0:
            entries.append(b'')
            continue
        if start + size > len(data):
            raise ValueError(f'Invalid MRG entry {index}: start={start:#x}, size={size:#x}')
        entries.append(data[start:start + size])
    return (entries, descriptors)

def build_mrg(entries):
    data_area = bytearray()
    descriptors = []
    sections = []
    for entry in entries:
        if entry is None:
            descriptors.append(NULL_ENTRY)
            sections.append(None)
            continue
        if not entry:
            descriptors.append((0, 0, 0, 0))
            sections.append(b'')
            continue
        section = entry
        if len(section) % 65536 == 0:
            section += b'\x00' * 16
        while len(data_area) % SECTOR_SIZE:
            data_area.append(0)
        offset = len(data_area)
        sectors = (len(section) + SECTOR_SIZE - 1) // SECTOR_SIZE
        if sectors > 65535 or offset // SECTOR_SIZE > 65535:
            raise ValueError('MRG descriptor exceeds 16-bit range')
        descriptors.append((offset // SECTOR_SIZE, 0, sectors, len(section) & 65535))
        sections.append(section)
        data_area.extend(section)
    out = bytearray(b'mrgd00' + struct.pack('<H', len(entries)))
    for descriptor in descriptors:
        out.extend(struct.pack('<HHHH', *descriptor))
    out.extend(data_area)
    parsed, _ = parse_mrg(bytes(out))
    if parsed != sections:
        raise ValueError('MRG rebuild verification failed')
    return bytes(out)

def decode_mzx(data):
    if data[:4] != b'MZX0':
        return None
    expected = struct.unpack_from('<I', data, 4)[0]
    status, decoded = mzx0_decompress(io.BytesIO(data[8:]), len(data) - 8, expected, xorff=True)
    if status != 'OK':
        raise ValueError(f'MZX decode failed: {status}')
    result = decoded.read()
    if len(result) != expected:
        raise ValueError(f'MZX length mismatch: expected={expected}, actual={len(result)}')
    return result

def mzx0_compress_lz(data, xorff=False):
    if len(data) % 2:
        raise ValueError('MZX0 input must contain complete 16-bit pairs')
    pairs = [data[index:index + 2] for index in range(0, len(data), 2)]
    encoded = bytearray(b'MZX0' + struct.pack('<I', len(data)))
    ring = [b'\xff\xff' if xorff else b'\x00\x00'] * 64
    ring_write = 0
    last = b'\xff\xff' if xorff else b'\x00\x00'
    budget = 4096
    position = 0
    recent = {}
    while position < len(pairs):
        if budget <= 0:
            budget = 4096
            last = b'\xff\xff' if xorff else b'\x00\x00'
        pair = pairs[position]
        max_length = min(64, len(pairs) - position, budget)
        run_length = 0
        if pair == last:
            while run_length < max_length and pairs[position + run_length] == last:
                run_length += 1
        ring_index = None
        if pair in ring:
            candidates = [index for index, value in enumerate(ring) if value == pair]
            ring_index = candidates[0]
        best_length = 0
        best_distance = 0
        for previous in reversed(recent.get(pair, ())):
            distance = position - previous
            if distance > 256:
                break
            length = 1
            while length < max_length and pairs[position + length] == pairs[position + length - distance]:
                length += 1
            if length > best_length:
                best_length = length
                best_distance = distance
                if length == max_length:
                    break
        if run_length >= max(ring_index is not None, best_length >= 3):
            if run_length > 0:
                encoded.append(run_length - 1 << 2 | 0)
                for output_position in range(position, position + run_length):
                    recent.setdefault(pair, []).append(output_position)
                position += run_length
                budget -= run_length
                continue
        if best_length >= 3:
            encoded.append(best_length - 1 << 2 | 1)
            encoded.append(best_distance - 1)
            for output_position in range(position, position + best_length):
                recent.setdefault(pairs[output_position], []).append(output_position)
            position += best_length
            budget -= best_length
            last = pairs[position - 1]
            continue
        if ring_index is not None:
            encoded.append(ring_index << 2 | 2)
            position += 1
            budget -= 1
            last = pair
            continue
        literal_start = position
        literal_pairs = []
        while position < len(pairs) and len(literal_pairs) < 64 and (len(literal_pairs) < budget):
            pair = pairs[position]
            if position > literal_start:
                if pair == last or pair in ring:
                    break
                following = recent.get(pair, ())
                if any((position - previous <= 256 for previous in reversed(following))):
                    break
            literal_pairs.append(pair)
            ring[ring_write] = pair
            ring_write = ring_write + 1 & 63
            last = pair
            recent.setdefault(pair, []).append(position)
            position += 1
        encoded.append(len(literal_pairs) - 1 << 2 | 3)
        for pair in literal_pairs:
            encoded.extend((byte ^ 255 if xorff else byte for byte in pair))
        budget -= len(literal_pairs)
    return bytes(encoded)

def encode_mzx(data):
    result = mzx0_compress_lz(data, xorff=True)
    if decode_mzx(result) != data:
        raise ValueError('MZX rebuild verification failed')
    return result

def walk_mrg(data):
    parsed = parse_mrg(data)
    if parsed is None:
        return
    entries, _ = parsed
    for index, entry in enumerate(entries):
        if entry is not None:
            yield (index, entry)

def extract_script_streams(data):
    parsed = parse_mrg(data)
    if parsed is None:
        if data[:4] == b'MZX0':
            yield decode_mzx(data)
        return
    entries, _ = parsed
    for entry in entries:
        if entry is not None:
            yield from extract_script_streams(entry)

def load_translation_db(path):
    connection = sqlite3.connect(path)
    result = {}
    for source, machine in connection.execute('SELECT source, machineTrans FROM artificialtrans'):
        item = json.loads(machine)
        if item.get('rengong'):
            result[source] = item['rengong']
    connection.close()
    return result

def load_glyph_table(elf_path):
    image = elf_path.read_bytes()
    encoded = image[TABLE_START:TABLE_END]
    if len(encoded) % 2:
        raise ValueError('Glyph table length is not a sequence of CP932 code units')
    chars = encoded.decode('cp932')
    if len(chars) != len(encoded) // 2 or len(set(chars)) != len(chars):
        raise ValueError('Glyph table is not a unique CP932 character sequence')
    return chars

def collect_script_text(data):
    lines = []
    text_sources = set()
    for stream in extract_script_streams(data):
        decoded = stream.decode('cp932', 'replace')
        for command in decoded.split(';'):
            match = re.match('_([A-Za-z0-9]+)\\((.*)\\)$', command, re.S)
            if not match:
                continue
            name, body = match.groups()
            if name.startswith('ZM'):
                source = clean_dialogue(body)
                lines.append(('ZM', name, body, source))
                text_sources.update(source)
            elif name == 'SELR':
                parts = body.split(',', 2)
                source = parts[1] if len(parts) > 1 else ''
                source = source.rstrip(')')
                lines.append(('SELR', name, body, source))
                text_sources.update(source)
    return (lines, text_sources)

def clean_dialogue(body):
    cleaned = re.sub('<([^,<>]+),[^<>]*>', '\\1', body)
    return cleaned.replace('^', '').replace('@n', '')

def collect_preserved_script_chars(data, source_lines, translations, supplement):
    preserved = set('＊ＡＢ')
    ui_commands = {'MSAD', 'PRAM', 'MTLK', 'MTLK1', 'PCSM', 'PCAT', 'PMYS'}
    source_index = 0
    for stream in extract_script_streams(data):
        decoded = stream.decode('cp932', 'replace')
        for command in decoded.split(';'):
            match = re.match('_([A-Za-z0-9]+)\\((.*)\\)$', command, re.S)
            if not match:
                continue
            name, body = match.groups()
            if name.startswith('ZM'):
                source = source_lines[source_index]
                source_index += 1
                if source not in translations:
                    preserved.update(source)
            elif name == 'SELR':
                source = source_lines[source_index]
                source_index += 1
                if source not in translations and f'SELR\t{source}' not in supplement:
                    preserved.update(source)
            elif name in ui_commands:
                field = extract_ui_text(name, body)
                if field and f'{name}\t{field}' not in supplement and ((name, field) not in UI_OVERRIDES):
                    preserved.update(field)
    if source_index != len(source_lines):
        raise ValueError(f'Source-line alignment mismatch while reserving glyphs: {source_index} != {len(source_lines)}')
    return preserved

def direct_target_chars(translations):
    output = set()
    for target in translations.values():
        output.update(target)
    return output

def make_glyph_encoding(chars, preserved_source, targets):
    slot_for = {char: index for index, char in enumerate(chars)}
    needs_slots = []
    for char in sorted(targets):
        if char in slot_for:
            continue
        try:
            encoded = char.encode('cp932')
        except UnicodeEncodeError:
            needs_slots.append(char)
            continue
        if len(encoded) > 1:
            needs_slots.append(char)
    target_chars = set(targets)
    free = [index for index, char in enumerate(chars) if char not in preserved_source and char not in target_chars]
    if len(needs_slots) > len(free):
        raise ValueError(f'Not enough unused glyph slots: need={len(needs_slots)}, free={len(free)}')
    assigned = {}
    for char, index in zip(needs_slots, free):
        assigned[char] = index
    return (slot_for, assigned)

def encode_visible_text(text, chars, direct_slots, assigned_slots):
    output = bytearray()
    for char in text:
        if char == '^' or char == '\n':
            output.extend(char.encode('ascii'))
            continue
        try:
            encoded = char.encode('cp932')
        except UnicodeEncodeError:
            encoded = None
        if encoded is not None and (len(encoded) == 1 or char in direct_slots):
            output.extend(encoded)
            continue
        if char in assigned_slots:
            output.extend(chars[assigned_slots[char]].encode('cp932'))
            continue
        if encoded is not None:
            output.extend(encoded)
            continue
        raise ValueError(f'No glyph slot for {char!r} U+{ord(char):04X}')
    return bytes(output)

def distribute_breaks(target, source_body):
    breaks = source_body.count('^') + source_body.count('@n')
    if not breaks:
        return target
    pieces = re.split('\\^|@n', clean_dialogue(source_body))
    weights = [max(1, len(piece)) for piece in pieces]
    total_weight = sum(weights)
    output = []
    remaining = target
    consumed_weight = 0
    for index, weight in enumerate(weights[:-1]):
        consumed_weight += weight
        ideal = round(len(target) * consumed_weight / total_weight)
        low = max(len(output), ideal - 8)
        high = min(len(target), ideal + 8)
        candidates = [position for position in range(low, high + 1) if position > 0 and target[position - 1] in '，。！？；、：']
        if candidates:
            split = min(candidates, key=lambda position: abs(position - ideal))
        else:
            split = max(1, min(len(target) - 1, ideal))
        output.append(target[:split])
        target = target[split:]
    output.append(target)
    markers = re.findall('\\^|@n', source_body)
    joined = output[0]
    for marker, piece in zip(markers, output[1:]):
        joined += marker + piece
    return joined

def restore_dynamic_names(target, raw_body):
    full_name = '美原铃'
    surname = '美原'
    given_name = '铃'
    full_count = raw_body.count('＊Ａ＊Ｂ')
    remainder = raw_body.replace('＊Ａ＊Ｂ', '')
    surname_count = remainder.count('＊Ａ')
    given_count = remainder.count('＊Ｂ')
    if full_count:
        for name_variant in (full_name, '美原鈴'):
            target = target.replace(name_variant, '＊Ａ＊Ｂ', full_count)
    for candidate in ('小铃', given_name, '鈴'):
        if given_count and candidate in target:
            count = min(given_count, target.count(candidate))
            target = target.replace(candidate, '＊Ｂ', count)
            given_count -= count
    if surname_count:
        target = target.replace(surname, '＊Ａ', surname_count)
    return target

def replace_call_text(command, name, translation):
    opening = command.find('(')
    if opening < 0:
        return command
    body = command[opening + 1:]
    closings = len(body) - len(body.rstrip(')'))
    body = body[:-closings] if closings else body
    if name in ('PRAM', 'SELR', 'MTLK', 'MTLK1', 'PCSM', 'PCAT', 'PMYS'):
        field_index = {'SELR': 1, 'PRAM': 2, 'MTLK': 1, 'MTLK1': 1, 'PCSM': 2, 'PCAT': 2, 'PMYS': 4}[name]
        fields = body.split(',', field_index)
        if len(fields) <= field_index:
            return command
        old_text = fields[field_index]
        if name in ('MTLK1',) and old_text.endswith('^'):
            translation += '^'
        if name == 'PCAT':
            marker = re.search('\\)_PCAL\\(.*$', old_text, re.S)
            if marker:
                translation += old_text[marker.start():]
        fields[field_index] = translation
        body = ','.join(fields)
    else:
        body = translation
    return command[:opening + 1] + body + ')' * closings

def translated_command(command, source_line, translations, supplement, chars, direct_slots, assigned_slots):
    match = re.match('_([A-Za-z0-9]+)\\(', command)
    if not match:
        return (command, False)
    name = match.group(1)
    key = 'ZM' if name.startswith('ZM') else name
    body_start = command.find('(') + 1
    body = command[body_start:]
    closings = len(body) - len(body.rstrip(')'))
    body = body[:-closings] if closings else body
    target = None
    if key in ('ZM', 'SELR') and source_line in translations:
        target = translations[source_line]
        if key == 'ZM':
            target = restore_dynamic_names(target, body)
            target = distribute_breaks(target, body)
    elif key == 'SELR':
        field = extract_ui_text(key, body)
        target = supplement.get(f'SELR\t{field}')
    elif key not in ('ZM', 'SELR'):
        field = extract_ui_text(key, body)
        target = supplement.get(f'{key}\t{field}') or UI_OVERRIDES.get((key, field))
    if target is None:
        return (command, False)
    if key in ('MTLK', 'MTLK1'):
        target = NAME_LABELS.get(extract_ui_text(key, body), target)
    if key == 'ZM':
        encoded = encode_visible_text(target, chars, direct_slots, assigned_slots).decode('cp932')
        return (command[:body_start] + encoded + ')' * closings, True)
    rewritten = replace_call_text(command, key, target)
    prefix_length = rewritten.find('(') + 1
    last = rewritten.rfind(')')
    prefix = rewritten[:prefix_length]
    encoded_body = rewritten[prefix_length:last]
    encoded_body = encode_visible_text(encoded_body, chars, direct_slots, assigned_slots).decode('cp932')
    return (prefix + encoded_body + rewritten[last:], True)

def extract_ui_text(name, body):
    field_index = {'MSAD': None, 'PRAM': 2, 'SELR': 1, 'MTLK': 1, 'MTLK1': 1, 'PCSM': 2, 'PCAT': 2, 'PMYS': 4}.get(name)
    if field_index is None:
        value = body.rstrip(')')
    else:
        fields = body.split(',', field_index)
        value = fields[field_index] if len(fields) > field_index else ''
        value = value.rstrip(')')
        if name == 'MTLK1':
            value = value.rstrip('^')
        elif name == 'PCAT':
            value = re.split('\\)_PCAL\\(', value, maxsplit=1)[0]
    return value

def transform_script_data(data, context):
    decoded = decode_mzx(data)
    if decoded is None:
        parsed = parse_mrg(data)
        if parsed is None:
            return (data, 0)
        entries, _ = parsed
        changed = 0
        new_entries = []
        for entry in entries:
            if entry is None:
                new_entries.append(None)
            else:
                updated, count = transform_script_data(entry, context)
                new_entries.append(updated)
                changed += count
        return (build_mrg(new_entries), changed) if changed else (data, 0)
    text = decoded.decode('cp932', 'surrogateescape')
    commands = text.split(';')
    rewritten = []
    changes = 0
    for command in commands:
        match = re.match('_([A-Za-z0-9]+)\\(.*', command, re.S)
        if not match:
            rewritten.append(command)
            continue
        name = match.group(1)
        source_line = None
        if name.startswith('ZM'):
            source_line = context['source_lines'][context['source_index']]
            context['source_index'] += 1
        elif name == 'SELR':
            source_line = context['source_lines'][context['source_index']]
            context['source_index'] += 1
        changed_command, changed = translated_command(command, source_line, context['translations'], context['supplement'], context['glyph_chars'], context['direct_slots'], context['assigned_slots'])
        rewritten.append(changed_command)
        changes += int(changed)
    if not changes:
        return (data, 0)
    output = ';'.join(rewritten).encode('cp932', 'surrogateescape')
    return (encode_mzx(output), changes)

def make_context(root, supplement_path):
    source_lines = root.joinpath('source_lines.txt').read_text(encoding='utf-8-sig').splitlines()
    translations = load_translation_db(root.joinpath('translations.sqlite'))
    supplement = json.loads(supplement_path.read_text(encoding='utf-8')) if supplement_path.exists() else {}
    glyph_chars = load_glyph_table(root.joinpath('eboot.elf'))
    script_blob = root.joinpath('decrypted/data/allscr.mrg').read_bytes()
    preserved_source = collect_preserved_script_chars(script_blob, source_lines, translations, supplement)
    targets = direct_target_chars(translations) | set(''.join(supplement.values())) | set(''.join(NAME_LABELS.values())) | set(''.join(UI_OVERRIDES.values()))
    direct_slots, assigned_slots = make_glyph_encoding(glyph_chars, preserved_source, targets)
    return {'source_lines': source_lines, 'source_index': 0, 'translations': translations, 'supplement': supplement, 'glyph_chars': glyph_chars, 'direct_slots': direct_slots, 'assigned_slots': assigned_slots}

def audit(args):
    root = args.root
    blob = root.joinpath('decrypted/data/allscr.mrg').read_bytes()
    streams = list(extract_script_streams(blob))
    sources = root.joinpath('source_lines.txt').read_text(encoding='utf-8-sig').splitlines()
    translations = load_translation_db(root.joinpath('translations.sqlite'))
    glyph_chars = load_glyph_table(root.joinpath('eboot.elf'))
    supplement = json.loads(args.supplement.read_text(encoding='utf-8')) if args.supplement.exists() else {}
    preserved = collect_preserved_script_chars(blob, sources, translations, supplement)
    targets = direct_target_chars(translations) | set(''.join(supplement.values())) | set(''.join(NAME_LABELS.values())) | set(''.join(UI_OVERRIDES.values()))
    print(f'script streams={len(streams)} source_lines={len(sources)} db={len(translations)}')
    print(f'glyph_map={len(glyph_chars)} preserved_script_chars={len(preserved)} free_slots={sum((ch not in preserved and ch not in targets for ch in glyph_chars))}')
    print(f'source_lines_without_translation={len(set(sources) - set(translations))}')
    print(f'translation_target_chars={len(targets)}')

def build_scripts(args):
    root = args.root
    context = make_context(root, args.supplement)
    input_path = root.joinpath('decrypted/data/allscr.mrg')
    output_path = args.output
    output, changed = transform_script_data(input_path.read_bytes(), context)
    if context['source_index'] != len(context['source_lines']):
        raise ValueError(f"Source-line alignment mismatch: {context['source_index']} != {len(context['source_lines'])}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(output)
    verify = list(extract_script_streams(output))
    print(f'wrote {output_path} bytes={len(output)} rewritten_commands={changed} streams={len(verify)}')

def font_palette_lookup(image):
    palette = image.getpalette()
    transparency = image.info.get('transparency')
    colors = []
    for index in range(16):
        red, green, blue = palette[index * 3:index * 3 + 3]
        if isinstance(transparency, bytes) and index < len(transparency):
            alpha = transparency[index]
        elif isinstance(transparency, int):
            alpha = 0 if index == transparency else 255
        elif isinstance(transparency, bytes):
            alpha = 255
        elif isinstance(transparency, (tuple, list)) and index < len(transparency):
            alpha = transparency[index]
        else:
            alpha = 255
        colors.append((red, green, blue, alpha))
    lookup = bytearray(256 * 256)
    for shade in range(256):
        for alpha in range(256):
            best_index = 0
            best_distance = None
            for index, (red, green, blue, palette_alpha) in enumerate(colors):
                distance = 3 * (shade - red) ** 2 + 3 * (shade - green) ** 2 + 3 * (shade - blue) ** 2 + (alpha - palette_alpha) ** 2
                if best_distance is None or distance < best_distance:
                    best_index = index
                    best_distance = distance
            lookup[shade * 256 + alpha] = best_index
    return lookup

def render_glyph_cell(char, face, lookup, outlined):
    scale = 4
    size = 36 * scale
    baseline = 31 * scale
    box = face.getbbox(char, anchor='ls')
    x = size // 2 - (box[0] + box[2]) // 2
    canvas = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.text((x, baseline), char, font=face, anchor='ls', fill=(255, 255, 255, 255), stroke_width=scale if outlined else 0, stroke_fill=(0, 0, 0, 255))
    raster = canvas.resize((36, 36), Image.Resampling.LANCZOS)
    indices = bytearray(36 * 36)
    for offset, (red, green, blue, alpha) in enumerate(raster.getdata()):
        shade = (red + green + blue) // 3
        indices[offset] = lookup[shade * 256 + alpha]
    return bytes(indices)

def mrg_entry_descriptor(offset, size):
    sector_offset, byte_offset = divmod(offset, SECTOR_SIZE)
    sectors = (size + SECTOR_SIZE - 1) // SECTOR_SIZE
    if byte_offset + size > SECTOR_SIZE * sectors:
        sectors += 1
    if sector_offset > 65535 or sectors > 65535:
        raise ValueError('MZP descriptor exceeds 16-bit range')
    return (sector_offset, byte_offset, sectors, size & 65535)

def mzp_padding_size(offset):
    tail = offset % 16
    if tail in (0, 8):
        return 8
    if tail < 8:
        return 8 - tail
    return 16 - tail

def alpha_8bpp_to_4bpp(alpha):
    if alpha >= 254:
        return 128
    best_match = 0
    min_diff = 256
    for value in range(128):
        converted = (value << 1) + (value >> 6)
        difference = abs(alpha - converted)
        if difference < min_diff:
            min_diff = difference
            best_match = value
    return best_match

def repack_mzp_page(png_path, json_path, mzp_path):
    metadata = json.loads(json_path.read_text(encoding='utf-8'))
    image = Image.open(png_path)
    width = metadata['width'] - metadata['tile_x_count'] * metadata['tile_crop'] * 2
    height = metadata['height'] - metadata['tile_y_count'] * metadata['tile_crop'] * 2
    if image.mode != 'P' or image.size != (width, height):
        raise ValueError(f'Unexpected MZP PNG {png_path}: {image.mode}, {image.size}')
    if metadata['entry_count'] != 2 or metadata['bitmap_bpp'] != 4 or metadata['bmp_type'] != 1:
        raise ValueError(f'Unsupported font MZP format in {json_path}')
    palette = image.getpalette()
    transparency = image.info.get('transparency')
    rgba_palette = bytearray()
    for index in range(16):
        red, green, blue = palette[index * 3:index * 3 + 3]
        alpha = transparency[index] if isinstance(transparency, bytes) and index < len(transparency) else 255
        rgba_palette.extend((red, green, blue, alpha_8bpp_to_4bpp(alpha)))
    tile_width = metadata['tile_width']
    tile_height = metadata['tile_height']
    tile = image.crop((0, 0, tile_width, tile_height))
    raw_pixels = tile.tobytes()
    packed_pixels = bytearray((len(raw_pixels) + 1) // 2)
    for index in range(0, len(raw_pixels), 2):
        low = raw_pixels[index] & 15
        high = raw_pixels[index + 1] & 15 if index + 1 < len(raw_pixels) else 0
        packed_pixels[index // 2] = high << 4 | low
    compressed = mzx0_compress_lz(bytes(packed_pixels), xorff=False)
    header = bytearray.fromhex(metadata['origin_head_data'])
    palette_start = metadata['entry_0_start_offset']
    header[palette_start:palette_start + len(rgba_palette)] = rgba_palette
    data_start = 8 + metadata['entry_count'] * 8
    tile_relative_offset = len(header) - data_start
    padding = mzp_padding_size(len(header) + len(compressed))
    descriptor = mrg_entry_descriptor(tile_relative_offset, len(compressed) + padding)
    struct.pack_into('<4H', header, 8 + 8, *descriptor)
    mzp_path.write_bytes(bytes(header) + compressed + b'\xff' * padding)
    entries, _ = parse_mrg(mzp_path.read_bytes())
    if len(entries) != 2 or entries[1][:4] != b'MZX0':
        raise ValueError(f'MZP compressed tile header verification failed: {mzp_path}')
    expected_size = struct.unpack_from('<I', entries[1], 4)[0]
    status, decoded = mzx0_decompress(io.BytesIO(entries[1][8:]), len(entries[1]) - 8, expected_size, xorff=False)
    if status != 'OK' or decoded.read() != bytes(packed_pixels):
        raise ValueError(f'MZP compressed tile verification failed: {mzp_path}')
    unpacked = bytearray()
    for value in packed_pixels:
        unpacked.extend((value & 15, value >> 4))
    expected_pixels = image.tobytes()
    decoded_pixels = bytearray()
    for row in range(height):
        start = row * tile_width
        decoded_pixels.extend(unpacked[start:start + width])
    if decoded_pixels != expected_pixels:
        raise ValueError(f'MZP indexed-pixel verification failed: {mzp_path}')

def restore_missing_font_page(font_name, page_index, png_path, metadata_path, root):
    metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
    outer = parse_mrg(root.joinpath('decrypted/data', f'{font_name}.mrg').read_bytes())
    if outer is None:
        raise ValueError(f'Could not parse {font_name}.mrg')
    outer_entries, _ = outer
    mzp_blob = outer_entries[page_index]
    mzp_entries, _ = parse_mrg(mzp_blob)
    tile = mzp_entries[1]
    expected_size = struct.unpack_from('<I', tile, 4)[0]
    status, decoded = mzx0_decompress(io.BytesIO(tile[8:]), len(tile) - 8, expected_size, xorff=False)
    packed_pixels = decoded.read()
    if status != 'OK' or len(packed_pixels) != expected_size:
        raise ValueError(f'Could not decode missing {font_name} page {page_index:02d}')
    width = metadata['width']
    height = metadata['height']
    tile_width = metadata['tile_width']
    unpacked = bytearray()
    for value in packed_pixels:
        unpacked.extend((value & 15, value >> 4))
    pixels = bytearray()
    for row in range(height):
        start = row * tile_width
        pixels.extend(unpacked[start:start + width])
    palette_start = metadata['entry_0_start_offset']
    palette = mzp_blob[palette_start:palette_start + 64]
    rgb_palette = []
    alpha_palette = []
    for index in range(16):
        red, green, blue, alpha = palette[index * 4:index * 4 + 4]
        rgb_palette.extend((red, green, blue))
        alpha_palette.append(min(255, (alpha << 1) + (alpha >> 6)))
    image = Image.frombytes('P', (width, height), bytes(pixels))
    image.putpalette(rgb_palette)
    image.info['transparency'] = bytes(alpha_palette)
    image.save(png_path, transparency=bytes(alpha_palette))

def rebuild_font_atlas(font_name, assigned_slots, face, root, out_dir):
    source_dir = root.joinpath('glyph_src', font_name, 'mzp-unpacked')
    build_dir = out_dir.joinpath(font_name)
    build_dir.mkdir(parents=True, exist_ok=True)
    replacements = {}
    for char, slot in assigned_slots.items():
        page_index = slot // 196 + 2
        if page_index > 18:
            raise ValueError(f'Glyph slot {slot} is outside the mapped atlas: {char!r}')
        replacements.setdefault(page_index, []).append((slot % 196, char))
    repacked = {}
    palette_lookups = {}
    for page_index, glyphs in sorted(replacements.items()):
        page_name = f'{page_index:02d}'
        source_png = source_dir.joinpath(f'{page_name}.png')
        source_json = source_dir.joinpath(f'{page_name}.json')
        if not source_png.exists():
            restore_missing_font_page(font_name, page_index, source_png, source_json, root)
        image = Image.open(source_png)
        if image.mode != 'P' or image.size != (512, 504):
            raise ValueError(f'Unexpected {font_name} atlas page: {page_name}, {image.mode}, {image.size}')
        lookup_key = (bytes(image.getpalette()), bytes(image.info.get('transparency', b'')))
        lookup = palette_lookups.get(lookup_key)
        if lookup is None:
            lookup = font_palette_lookup(image)
            palette_lookups[lookup_key] = lookup
        for local_index, char in glyphs:
            x = local_index % 14 * 36
            y = local_index // 14 * 36
            pixels = render_glyph_cell(char, face, lookup, font_name == 'gotf')
            tile = Image.frombytes('P', (36, 36), pixels)
            tile.putpalette(image.getpalette())
            image.paste(tile, (x, y))
        output_png = build_dir.joinpath(f'{page_name}.png')
        image.save(output_png, transparency=image.info.get('transparency'))
        output_json = build_dir.joinpath(f'{page_name}.json')
        output_json.write_bytes(source_json.read_bytes())
        output_mzp = build_dir.joinpath(f'{page_name}.mzp')
        repack_mzp_page(output_png, output_json, output_mzp)
        repacked[page_index] = output_mzp.read_bytes()
    original_mrg = root.joinpath('decrypted/data', f'{font_name}.mrg').read_bytes()
    parsed = parse_mrg(original_mrg)
    if parsed is None:
        raise ValueError(f'Could not parse {font_name}.mrg')
    entries, _ = parsed
    for page_index, mzp in repacked.items():
        if page_index >= len(entries):
            raise ValueError(f'Missing {font_name} MZP entry {page_index}')
        entries[page_index] = mzp
    rebuilt = build_mrg(entries)
    out_dir.joinpath(f'{font_name}.mrg').write_bytes(rebuilt)
    reparsed, _ = parse_mrg(rebuilt)
    if reparsed != entries:
        raise ValueError(f'{font_name}.mrg verification failed')
    print(f'rebuilt {font_name}.mrg pages={len(repacked)} glyphs={len(assigned_slots)} bytes={len(rebuilt)}')

def build_fonts(args):
    root = args.root
    supplement = json.loads(args.supplement.read_text(encoding='utf-8')) if args.supplement.exists() else {}
    translations = load_translation_db(root.joinpath('translations.sqlite'))
    glyph_chars = load_glyph_table(root.joinpath('eboot.elf'))
    source_lines = root.joinpath('source_lines.txt').read_text(encoding='utf-8-sig').splitlines()
    script_blob = root.joinpath('decrypted/data/allscr.mrg').read_bytes()
    preserved_source = collect_preserved_script_chars(script_blob, source_lines, translations, supplement)
    targets = direct_target_chars(translations) | set(''.join(supplement.values())) | set(''.join(NAME_LABELS.values())) | set(''.join(UI_OVERRIDES.values()))
    _, assigned_slots = make_glyph_encoding(glyph_chars, preserved_source, targets)
    face = ImageFont.truetype(str(FONT_PATH), 120)
    out_dir = args.output
    out_dir.mkdir(parents=True, exist_ok=True)
    for font_name in ('gotf', 'gotn'):
        rebuild_font_atlas(font_name, assigned_slots, face, root, out_dir)
    receipt = {'font': '霞鹜文楷', 'mapped_glyphs': len(assigned_slots), 'mapped_slots': {char: slot for char, slot in sorted(assigned_slots.items())}, 'source_font_pages': ['gotf', 'gotn'], 'runtime_tested': False}
    out_dir.joinpath('font_build.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--supplement', type=Path, default=ROOT / 'ui_supplement.json')
    subparsers = parser.add_subparsers(dest='mode', required=True)
    subparsers.add_parser('audit')
    build = subparsers.add_parser('build-scripts')
    build.add_argument('--supplement', type=Path, default=ROOT / 'ui_supplement.json')
    build.add_argument('--output', type=Path, default=ROOT / 'build/allscr.mrg')
    fonts = subparsers.add_parser('build-fonts')
    fonts.add_argument('--supplement', type=Path, default=ROOT / 'ui_supplement.json')
    fonts.add_argument('--output', type=Path, default=ROOT / 'build/fonts')
    args = parser.parse_args()
    if args.mode == 'audit':
        audit(args)
    elif args.mode == 'build-scripts':
        build_scripts(args)
    elif args.mode == 'build-fonts':
        build_fonts(args)
if __name__ == '__main__':
    main()
