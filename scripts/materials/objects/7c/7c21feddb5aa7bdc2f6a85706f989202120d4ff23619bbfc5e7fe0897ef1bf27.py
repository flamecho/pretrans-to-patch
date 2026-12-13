"""Extend Digit's four native Switch font atlases and UTF-8 glyph maps."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import hashlib
import json
import mmap
import os
import struct
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from digit_scd import iter_commands, parse_container, parse_message
from digit_ui_zh import UI_TRANSLATIONS
ROOT = Path(__file__).resolve().parents[1]
FONT_PATH = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
NAME_SUPPLEMENT_FONT_PATH = Path(_ptp_config.value('input_686550bcfd'))
NAME_SUPPLEMENT_FONT_FAMILY = 'Noto Serif SC Black'
NATIVE_HELPER = Path(__file__).with_name('digit_font_native.cs')
CORE_SOURCE = ROOT / _ptp_config.value('input_35a62630d1') / 'romfs' / 'Data' / 'CORE.lzs'
FONT_BUILD = ROOT / _ptp_config.value('input_35a62630d1') / 'font_build'
FONT_SHADER_DIR = ROOT / _ptp_config.value('input_35a62630d1') / 'romfs' / 'resource' / 'shader'
FONT_MAPS = (('KERNING.BIN', 'FONT.DDS', 72, 36, 52, 4.8, (41, 20, 24)), ('KERNING_ENTRY.BIN', 'FONT_ENTRY.DDS', 88, 44, 64, 5.8, (139, 48, 49)), ('KERNING_NAME.BIN', 'FONT_NAME.DDS', 88, 44, 64, 0.0, None), ('KERNING_NAME_W.BIN', 'FONT_NAME_W.DDS', 88, 44, 64, 0.0, None))
NAME_FONT_MAPS = ('KERNING_NAME.BIN', 'KERNING_NAME_W.BIN')
NAMEPLATE_NATIVE_GLYPH_ALIASES = _ptp_config.value('nameplate_native_glyph_aliases_fd9aa15bda')
CORE_TABLE_BYTES = 4096
CORE_ROW_BYTES = 64
CORE_ROW_COUNT = CORE_TABLE_BYTES // CORE_ROW_BYTES
CORE_ALIGN = 4096
ATLAS_SIZE = 8192
DDS_HEADER_SIZE = 128
DEFAULT_FAMILY_NAME = '零崎'
DEFAULT_GIVEN_NAME_SOURCE = '紘可'
DEFAULT_GIVEN_NAME = '纮可'
DYNAMIC_NAME_MARKER = '&'

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as source:
        while True:
            chunk = source.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

def audit_nameplate_tint():
    vertex_path = FONT_SHADER_DIR / 'FontRender_vs.nvn'
    fragment_path = FONT_SHADER_DIR / 'FontRender_ps.nvn'
    vertex_shader = vertex_path.read_bytes()
    fragment_shader = fragment_path.read_bytes()
    vertex_tint = b'MUL.F32 result.attrib[0], vertex.attrib[2], R0;'
    fragment_tint = b'MUL.F32 result_color0, R0, fragment.attrib[0];'
    if vertex_shader[:4] != b'BNVN' or b'!!NVvp5.0' not in vertex_shader:
        raise ValueError('FontRender_vs.nvn is not the expected native vertex shader')
    if fragment_shader[:4] != b'BNVN' or b'!!NVfp5.0' not in fragment_shader:
        raise ValueError('FontRender_ps.nvn is not the expected native fragment shader')
    if vertex_tint not in vertex_shader or b'color' not in vertex_shader:
        raise ValueError('Native font vertex color/uniform multiply was not found')
    if fragment_tint not in fragment_shader:
        raise ValueError('Native font atlas-times-vertex-color multiply was not found')
    return {'font_maps': list(NAME_FONT_MAPS), 'localized_glyph_rgb_mask': '#FFFFFF', 'localized_glyph_outline_px': 0.0, 'localized_glyph_shadow': False, 'final_color_source': 'The untouched FontRender vertex shader multiplies vertex color by its color uniform; the fragment shader multiplies sampled atlas RGBA by that interpolated color.', 'runtime_tint_preserved': True, 'vertex_shader': {'path': 'resource/shader/FontRender_vs.nvn', 'sha256': hashlib.sha256(vertex_shader).hexdigest(), 'vertex_and_uniform_color_multiply_verified': True}, 'fragment_shader': {'path': 'resource/shader/FontRender_ps.nvn', 'sha256': hashlib.sha256(fragment_shader).hexdigest(), 'atlas_and_vertex_color_multiply_verified': True}}

def quote_powershell(value):
    return "'" + str(value).replace("'", "''") + "'"

def call_native(method, arguments):
    runner = FONT_BUILD / (method + '.ps1')
    lines = ["$ErrorActionPreference = 'Stop'", '$source = Get-Content -LiteralPath ' + quote_powershell(NATIVE_HELPER) + ' -Raw -Encoding UTF8', 'Add-Type -TypeDefinition $source -ReferencedAssemblies System.Drawing', '[DigitFontNative]::' + method + '(' + ', '.join((quote_powershell(arg) for arg in arguments)) + ')']
    runner.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(runner)], capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(f'{method} failed ({result.returncode}):\n{result.stdout[-4000:]}\n{result.stderr[-4000:]}')

def utf8_key(character):
    encoded = character.encode('utf-8')
    if len(encoded) > 3:
        raise ValueError(f'Four-byte UTF-8 glyphs are not supported by the native table: U+{ord(character):04X}')
    return int.from_bytes(encoded.ljust(3, b'\x00'), 'big')

def parse_table(data):
    if len(data) < 4:
        raise ValueError('Truncated KERNING table')
    count = struct.unpack_from('<I', data)[0]
    if len(data) != 4 + count * 28:
        raise ValueError(f'Invalid KERNING table size: count={count}, bytes={len(data)}')
    rows = [data[4 + index * 28:4 + (index + 1) * 28] for index in range(count)]
    keys = [struct.unpack_from('<I', row, 0)[0] for row in rows]
    if keys != sorted(keys):
        raise ValueError('Native UTF-8 glyph map is not sorted')
    return rows

def table_key_set(rows):
    return {struct.unpack_from('<I', row, 0)[0] for row in rows}

def table_cp932_codes(rows):
    return {struct.unpack_from('<I', row, 4)[0] for row in rows}

def load_required_characters(script_dir):
    required = set(DEFAULT_FAMILY_NAME + DEFAULT_GIVEN_NAME_SOURCE + DEFAULT_GIVEN_NAME + '数乱digitIdea Factory Co., Ltd.')
    nameplate_required = set(DEFAULT_FAMILY_NAME + DEFAULT_GIVEN_NAME)
    required.update(''.join(UI_TRANSLATIONS.values()))
    required.update('数乱digitIdea Factory Co., Ltd.')
    required.update('%s')
    for script_path in sorted(script_dir.glob('*.lzs')):
        from digit_scd import decompress_lzs
        script = decompress_lzs(script_path.read_bytes())
        _, bytecode_offset, bytecode_size = parse_container(script)
        bytecode = script[bytecode_offset:bytecode_offset + bytecode_size]
        for _start, _end, opcode, payload in iter_commands(bytecode):
            if opcode != 16:
                continue
            message = parse_message(payload)
            text = message['text'].decode('utf-8').rstrip('\x00')
            name = message['name'].decode('utf-8').rstrip('\x00')
            required.update(text)
            required.update(name)
            required.update(text.replace(DYNAMIC_NAME_MARKER, DEFAULT_GIVEN_NAME))
            required.update(name.replace(DYNAMIC_NAME_MARKER, DEFAULT_GIVEN_NAME))
            nameplate_required.update(name.replace(DYNAMIC_NAME_MARKER, DEFAULT_GIVEN_NAME))
    return ({character for character in required if character not in '\x00\r\n'}, {character for character in nameplate_required if character not in '\x00\r\n'})

def read_font_cmap(path):
    data = path.read_bytes()
    num_tables = struct.unpack_from('>H', data, 4)[0]
    tables = {}
    for index in range(num_tables):
        offset = 12 + index * 16
        tag = data[offset:offset + 4]
        table_offset, table_length = struct.unpack_from('>II', data, offset + 8)
        tables[tag] = data[table_offset:table_offset + table_length]
    cmap = tables.get(b'cmap')
    if cmap is None:
        raise ValueError('LXGW Wenkai font has no cmap table')
    num_subtables = struct.unpack_from('>H', cmap, 2)[0]
    subtables = []
    for index in range(num_subtables):
        platform, encoding, offset = struct.unpack_from('>HHI', cmap, 4 + index * 8)
        fmt = struct.unpack_from('>H', cmap, offset)[0]
        subtables.append((fmt, offset))
    codepoints = set()
    for fmt, offset in subtables:
        if fmt != 12:
            continue
        group_count = struct.unpack_from('>I', cmap, offset + 12)[0]
        for index in range(group_count):
            start, end, glyph = struct.unpack_from('>III', cmap, offset + 16 + index * 12)
            if glyph:
                codepoints.update(range(start, end + 1))
    if codepoints:
        return codepoints
    for fmt, offset in subtables:
        if fmt != 4:
            continue
        length = struct.unpack_from('>H', cmap, offset + 2)[0]
        subtable = cmap[offset:offset + length]
        segment_count = struct.unpack_from('>H', subtable, 6)[0] // 2
        end_start = 14
        start_start = end_start + segment_count * 2 + 2
        delta_start = start_start + segment_count * 2
        range_start = delta_start + segment_count * 2
        for index in range(segment_count):
            end = struct.unpack_from('>H', subtable, end_start + index * 2)[0]
            start = struct.unpack_from('>H', subtable, start_start + index * 2)[0]
            delta = struct.unpack_from('>h', subtable, delta_start + index * 2)[0]
            range_offset = struct.unpack_from('>H', subtable, range_start + index * 2)[0]
            for codepoint in range(start, end + 1):
                if codepoint == 65535:
                    continue
                if range_offset == 0:
                    glyph = codepoint + delta & 65535
                else:
                    glyph_position = range_start + index * 2 + range_offset + (codepoint - start) * 2
                    glyph = struct.unpack_from('>H', subtable, glyph_position)[0]
                    if glyph:
                        glyph = glyph + delta & 65535
                if glyph:
                    codepoints.add(codepoint)
        break
    return codepoints

def decode_name(row):
    raw = row[16:64].split(b'\x00', 1)[0]
    return raw.decode('ascii')

def copy_core_assets(core_plain, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    modified = {}
    with open(core_plain, 'rb') as source:
        source.seek(0, os.SEEK_END)
        source_size = source.tell()
        source.seek(0)
        header = source.read(CORE_TABLE_BYTES)
        if len(header) != CORE_TABLE_BYTES:
            raise ValueError('Truncated CORE asset table')
        for index in range(CORE_ROW_COUNT):
            row_offset = index * CORE_ROW_BYTES
            row = header[row_offset:row_offset + CORE_ROW_BYTES]
            name = decode_name(row)
            if not name:
                continue
            offset, size = struct.unpack_from('<II', row, 4)
            if offset < CORE_TABLE_BYTES or offset + size > source_size:
                raise ValueError(f'CORE asset out of bounds: {name} {offset:#x}+{size:#x}')
            if name in {entry[0] for entry in FONT_MAPS} | {entry[1] for entry in FONT_MAPS}:
                destination = output_dir / name
                source.seek(offset)
                with destination.open('wb') as target:
                    remaining = size
                    while remaining:
                        chunk = source.read(min(1024 * 1024, remaining))
                        if not chunk:
                            raise ValueError(f'Truncated CORE asset {name}')
                        target.write(chunk)
                        remaining -= len(chunk)
                modified[name] = (index, offset, size)
    expected = {entry[0] for entry in FONT_MAPS} | {entry[1] for entry in FONT_MAPS}
    if set(modified) != expected:
        raise ValueError(f'Missing native font assets: {sorted(expected - set(modified))}')
    return modified

def allocate_slots(table_rows, cell, needed):
    occupied = []
    for row in table_rows:
        x0, y0, x1, y1 = struct.unpack_from('<4f', row, 12)
        x0, y0, x1, y1 = (round(value * ATLAS_SIZE) for value in (x0, y0, x1, y1))
        if 0 <= x0 < x1 <= ATLAS_SIZE and 0 <= y0 < y1 <= ATLAS_SIZE:
            occupied.append((x0, y0, x1, y1))
    slots = []
    for y in range(0, ATLAS_SIZE - cell + 1, cell):
        for x in range(0, ATLAS_SIZE - cell + 1, cell):
            if all((x + cell <= left or x >= right or y + cell <= top or (y >= bottom) for left, top, right, bottom in occupied)):
                slots.append((x, y))
                if len(slots) == needed:
                    return slots
    raise ValueError(f'Only {len(slots)} free {cell}px atlas slots for {needed} glyphs')

def is_full_width(character):
    if character in ('—', '―'):
        return True
    return unicodedata.east_asian_width(character) in ('F', 'W')

def pack_records(rows, assignments, slots, cell, logical_size, uv_overrides=None, glyph_aliases=None):
    uv_overrides = uv_overrides or {}
    glyph_aliases = glyph_aliases or {}
    records = []
    for original in rows:
        key = struct.unpack_from('<I', original, 0)[0]
        override = uv_overrides.get(key)
        if override is None:
            records.append(original)
            continue
        row = bytearray(original)
        x, y, width, height = override
        struct.pack_into('<4f', row, 12, x / ATLAS_SIZE, y / ATLAS_SIZE, (x + width) / ATLAS_SIZE, (y + height) / ATLAS_SIZE)
        records.append(bytes(row))
    original_keys = table_key_set(rows)
    original_rows = {struct.unpack_from('<I', row, 0)[0]: row for row in rows}
    extension = []
    for character, code in assignments.items():
        key = utf8_key(character)
        if key in original_keys:
            raise ValueError(f'Refusing to replace an existing glyph key: U+{ord(character):04X}')
        glyph_width = logical_size if is_full_width(character) else max(1, logical_size // 2)
        native_alias = glyph_aliases.get(character)
        if native_alias is not None:
            source_row = original_rows.get(utf8_key(native_alias))
            if source_row is None:
                raise ValueError(f'Missing native Japanese alias glyph for {character!r}: {native_alias!r}')
            uv = struct.unpack_from('<4f', source_row, 12)
            record = struct.pack('<IIHH4f', key, code, glyph_width, logical_size, *uv)
            record_details = {'native_japanese_glyph_alias': native_alias, 'source_utf8_key': f'0x{utf8_key(native_alias):08X}'}
        else:
            x, y = slots[character]
            record = struct.pack('<IIHH4f', key, code, glyph_width, logical_size, x / ATLAS_SIZE, y / ATLAS_SIZE, (x + cell) / ATLAS_SIZE, (y + cell) / ATLAS_SIZE)
            record_details = {'atlas_x': x, 'atlas_y': y}
        records.append(record)
        extension.append({'character': character, 'codepoint': f'U+{ord(character):04X}', 'utf8_key': f'0x{key:08X}', 'cp932_slot': f'0x{code:04X}', **record_details})
    records.sort(key=lambda row: struct.unpack_from('<I', row, 0)[0])
    keys = [struct.unpack_from('<I', row, 0)[0] for row in records]
    if keys != sorted(keys):
        raise ValueError('Rebuilt font map is not sorted')
    return (struct.pack('<I', len(records)) + b''.join(records), extension)

def atlas_rect(row):
    return tuple((round(value * ATLAS_SIZE) for value in struct.unpack_from('<4f', row, 12)))

def plan_localized_glyphs(rows, required, cell):
    rows_by_key = {struct.unpack_from('<I', row, 0)[0]: (index, row) for index, row in enumerate(rows)}
    occupied_bins = {}
    for index, row in enumerate(rows):
        x0, y0, x1, y1 = atlas_rect(row)
        if not (0 <= x0 < x1 <= ATLAS_SIZE and 0 <= y0 < y1 <= ATLAS_SIZE):
            continue
        for grid_y in range(y0 // cell, (y1 - 1) // cell + 1):
            for grid_x in range(x0 // cell, (x1 - 1) // cell + 1):
                occupied_bins.setdefault((grid_x, grid_y), []).append(index)
    safe_positions = {}
    safe_regions = {}
    relocated = []
    for character in sorted(required, key=ord):
        if character.isspace():
            continue
        key = utf8_key(character)
        indexed_row = rows_by_key.get(key)
        if indexed_row is None:
            continue
        row_index, row = indexed_row
        x0, y0, x1, y1 = atlas_rect(row)
        aligned_to_blocks = 0 <= x0 < x1 <= ATLAS_SIZE and 0 <= y0 < y1 <= ATLAS_SIZE and all((value % 4 == 0 for value in (x0, y0, x1, y1)))
        if aligned_to_blocks:
            overlapping = False
            for grid_y in range(y0 // cell, (y1 - 1) // cell + 1):
                for grid_x in range(x0 // cell, (x1 - 1) // cell + 1):
                    for other_index in occupied_bins.get((grid_x, grid_y), ()):
                        if other_index == row_index:
                            continue
                        ox0, oy0, ox1, oy1 = atlas_rect(rows[other_index])
                        if not (x1 <= ox0 or x0 >= ox1 or y1 <= oy0 or (y0 >= oy1)):
                            overlapping = True
                            break
                    if overlapping:
                        break
                if overlapping:
                    break
        else:
            overlapping = True
        if overlapping:
            relocated.append(character)
            continue
        safe_positions[character] = (x0, y0)
        safe_regions[character] = (x1 - x0, y1 - y0)
    missing = [character for character in required if utf8_key(character) not in rows_by_key]
    return (safe_positions, safe_regions, relocated, missing)

def patch_localized_uvs(rows, characters, slots, cell):
    overrides = {}
    existing_keys = {struct.unpack_from('<I', row, 0)[0] for row in rows}
    for character in characters:
        key = utf8_key(character)
        if key not in existing_keys:
            continue
        x, y = slots[character]
        overrides[key] = (x, y, cell, cell)
    return overrides

def patch_atlas(path, tile_file, glyphs, slots, cell, regions=None):
    regions = regions or {}
    tile_bytes = cell * cell
    row_blocks = cell // 4
    with open(tile_file, 'rb') as source, open(path, 'r+b') as atlas:
        for character in glyphs:
            tile = source.read(tile_bytes)
            if len(tile) != tile_bytes:
                raise ValueError(f'Glyph renderer ended early at U+{ord(character):04X}')
            x, y = slots[character]
            width, height = regions.get(character, (cell, cell))
            if x % 4 or y % 4 or width % 4 or height % 4 or (width > cell) or (height > cell):
                raise ValueError(f'Unsafe BC3 glyph rectangle at U+{ord(character):04X}')
            write_blocks = width // 4
            write_rows = height // 4
            for block_row in range(write_rows):
                block_offset = DDS_HEADER_SIZE + ((y // 4 + block_row) * (ATLAS_SIZE // 4) + x // 4) * 16
                tile_offset = block_row * row_blocks * 16
                atlas.seek(block_offset)
                atlas.write(tile[tile_offset:tile_offset + write_blocks * 16])
        if source.read(1):
            raise ValueError('Unexpected extra rendered glyph tiles')

def build_core_plain(original_path, output_path, asset_dir):
    with open(original_path, 'rb') as source:
        source.seek(0, os.SEEK_END)
        original_size = source.tell()
        source.seek(0)
        original_map = mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ)
        header = bytearray(original_map[:CORE_TABLE_BYTES])
        with open(output_path, 'wb') as target:
            target.write(header)
            for index in range(CORE_ROW_COUNT):
                row_offset = index * CORE_ROW_BYTES
                row = original_map[row_offset:row_offset + CORE_ROW_BYTES]
                name = decode_name(row)
                if not name:
                    continue
                old_offset, old_size = struct.unpack_from('<II', row, 4)
                if old_offset < CORE_TABLE_BYTES or old_offset + old_size > original_size:
                    raise ValueError(f'CORE asset out of bounds while rebuilding: {name}')
                aligned = target.tell() + CORE_ALIGN - 1 & ~(CORE_ALIGN - 1)
                target.write(b'\x00' * (aligned - target.tell()))
                replacement = asset_dir / name
                if replacement.exists():
                    size = replacement.stat().st_size
                    with replacement.open('rb') as payload:
                        while True:
                            chunk = payload.read(1024 * 1024)
                            if not chunk:
                                break
                            target.write(chunk)
                else:
                    size = old_size
                    target.write(original_map[old_offset:old_offset + old_size])
                struct.pack_into('<II', header, row_offset + 4, aligned, size)
            target.seek(0)
            target.write(header)
        original_map.close()

def verify_core_and_maps(core_plain, core_compressed, required_by_map, expected_maps, expected_localized_uvs, expected_atlas_patches):
    check_plain = FONT_BUILD / 'CORE.verify.dec'
    call_native('DecompressLzsFile', (core_compressed, check_plain))
    if sha256_file(core_plain) != sha256_file(check_plain):
        raise ValueError('Recompressed CORE.lzs failed independent decompression readback')
    actual_maps = {}
    asset_locations = {}
    atlas_entries = {patch['atlas']: patch for patch in expected_atlas_patches.values()}
    with check_plain.open('rb') as source:
        source.seek(0, os.SEEK_END)
        size = source.tell()
        source.seek(0)
        for index in range(CORE_ROW_COUNT):
            source.seek(index * CORE_ROW_BYTES + 16)
            raw_name = source.read(48).split(b'\x00', 1)[0]
            if not raw_name:
                continue
            name = raw_name.decode('ascii')
            if name not in expected_maps and name not in atlas_entries:
                continue
            source.seek(index * CORE_ROW_BYTES + 4)
            offset, length = struct.unpack('<II', source.read(8))
            if offset + length > size:
                raise ValueError(f'Rebuilt CORE asset out of bounds: {name}')
            asset_locations[name] = (offset, length)
            if name in atlas_entries:
                continue
            source.seek(offset)
            rows = parse_table(source.read(length))
            keys = table_key_set(rows)
            required = required_by_map[name]
            missing = sorted((character for character in required if utf8_key(character) not in keys))
            if missing:
                raise ValueError(f'Font map {name} still misses {len(missing)} required codepoints')
            missing_default_name = sorted((character for character in DEFAULT_FAMILY_NAME + DEFAULT_GIVEN_NAME if utf8_key(character) not in keys))
            if missing_default_name:
                raise ValueError(f"Font map {name} misses default-name codepoints: {''.join(missing_default_name)}")
            rows_by_key = {struct.unpack_from('<I', row, 0)[0]: row for row in rows}
            for key, expected_rect in expected_localized_uvs[name].items():
                actual_rect = atlas_rect(rows_by_key[key])
                if actual_rect != expected_rect:
                    raise ValueError(f'Localized glyph UV readback mismatch in {name}: {key:#010x}')
            actual_maps[name] = {'entries': len(rows), 'map_sha256': expected_maps[name]['map_sha256'], 'readback_entries': len(keys), 'default_name_codepoints_mapped': len(DEFAULT_FAMILY_NAME + DEFAULT_GIVEN_NAME), 'localized_glyph_uv_entries': len(expected_localized_uvs[name])}
    if set(actual_maps) != set(expected_maps):
        raise ValueError('CORE font map readback is incomplete')
    if set(atlas_entries) - set(asset_locations):
        raise ValueError('CORE atlas readback is incomplete')
    atlas_readback = {}
    with check_plain.open('rb') as source:
        for patch in expected_atlas_patches.values():
            atlas_offset, atlas_length = asset_locations[patch['atlas']]
            if atlas_length < DDS_HEADER_SIZE + ATLAS_SIZE * ATLAS_SIZE:
                raise ValueError(f"Truncated rebuilt font atlas: {patch['atlas']}")
            tile_bytes = patch['cell'] * patch['cell']
            row_blocks = patch['cell'] // 4
            with patch['tiles'].open('rb') as tiles:
                for character in patch['characters']:
                    tile = tiles.read(tile_bytes)
                    if len(tile) != tile_bytes:
                        raise ValueError(f'Truncated tile readback at U+{ord(character):04X}')
                    x, y = patch['positions'][character]
                    width, height = patch['regions'][character]
                    write_blocks = width // 4
                    for block_row in range(height // 4):
                        position = atlas_offset + DDS_HEADER_SIZE + ((y // 4 + block_row) * (ATLAS_SIZE // 4) + x // 4) * 16
                        source.seek(position)
                        actual = source.read(write_blocks * 16)
                        expected = tile[block_row * row_blocks * 16:block_row * row_blocks * 16 + write_blocks * 16]
                        if actual != expected:
                            raise ValueError(f'Localized glyph atlas readback mismatch at U+{ord(character):04X}')
                if tiles.read(1):
                    raise ValueError(f"Unexpected extra atlas tile bytes for {patch['atlas']}")
            atlas_readback[patch['atlas']] = {'localized_glyph_tiles_verified': len(patch['characters']), 'atlas_bytes': atlas_length}
    return {'font_maps': actual_maps, 'atlases': atlas_readback}

def build_font_patch(script_dir, output_core_path):
    FONT_BUILD.mkdir(parents=True, exist_ok=True)
    nameplate_style = audit_nameplate_tint()
    asset_dir = FONT_BUILD / 'assets'
    asset_dir.mkdir(parents=True, exist_ok=True)
    original_plain = FONT_BUILD / 'CORE.original.dec'
    call_native('DecompressLzsFile', (CORE_SOURCE, original_plain))
    original_core_hash = sha256_file(CORE_SOURCE)
    original_plain_hash = sha256_file(original_plain)
    modified_assets = copy_core_assets(original_plain, asset_dir)
    required, nameplate_required = load_required_characters(script_dir)
    default_name_characters = set(DEFAULT_FAMILY_NAME + DEFAULT_GIVEN_NAME)
    if not default_name_characters.issubset(required):
        missing = sorted(default_name_characters - required, key=ord)
        raise ValueError('Default name characters are not in the required glyph set: ' + ''.join(missing))
    cmap = read_font_cmap(FONT_PATH)
    missing_font = sorted((character for character in required if ord(character) not in cmap))
    if missing_font:
        raise ValueError('LXGW Wenkai lacks required characters: ' + ' '.join((f'U+{ord(c):04X}' for c in missing_font[:64])))
    nameplate_cmap = read_font_cmap(NAME_SUPPLEMENT_FONT_PATH)
    missing_nameplate_font = sorted((character for character in nameplate_required if ord(character) not in nameplate_cmap))
    if missing_nameplate_font:
        raise ValueError(f'{NAME_SUPPLEMENT_FONT_FAMILY} lacks nameplate characters: ' + ' '.join((f'U+{ord(character):04X}' for character in missing_nameplate_font[:64])))
    map_rows = {}
    map_missing = {}
    existing_codes = set()
    for map_name, _atlas_name, _cell, _logical, _em, _stroke, _outline_rgb in FONT_MAPS:
        rows = parse_table((asset_dir / map_name).read_bytes())
        map_rows[map_name] = rows
        existing_codes.update(table_cp932_codes(rows))
        keys = table_key_set(rows)
        required_for_map = nameplate_required if map_name in NAME_FONT_MAPS else required
        map_missing[map_name] = sorted((character for character in required_for_map if utf8_key(character) not in keys))
    pua_codes = []
    for lead in range(240, 250):
        for trail in range(64, 253):
            if trail == 127:
                continue
            code = lead << 8 | trail
            try:
                decoded = bytes((lead, trail)).decode('cp932')
            except UnicodeDecodeError:
                continue
            if 57344 <= ord(decoded) <= 63743 and code not in existing_codes:
                pua_codes.append(code)
    next_pua = iter(pua_codes)
    assignments = {}
    for character in sorted(set().union(*map_missing.values()), key=ord):
        try:
            encoded = character.encode('cp932')
            code = int.from_bytes(encoded, 'big')
        except UnicodeEncodeError:
            code = 0
        if code == 0 or code in existing_codes:
            try:
                code = next(next_pua)
            except StopIteration as error:
                raise ValueError('No unused CP932 user-defined codes remain') from error
        existing_codes.add(code)
        assignments[character] = code
    nameplate_aliases_by_map = {}
    for map_name in NAME_FONT_MAPS:
        keys = table_key_set(map_rows[map_name])
        aliases = {character: alias for character, alias in NAMEPLATE_NATIVE_GLYPH_ALIASES.items() if character in map_missing[map_name] and utf8_key(alias) in keys}
        missing_aliases = set(map_missing[map_name]) & NAMEPLATE_NATIVE_GLYPH_ALIASES.keys()
        if set(aliases) != missing_aliases:
            raise ValueError(f'Native Japanese alias glyphs are missing from {map_name}')
        nameplate_aliases_by_map[map_name] = aliases
    font_reports = {}
    expected_atlas_patches = {}
    expected_localized_uvs = {}
    required_by_map = {}
    for map_name, atlas_name, cell, logical_size, em_size, stroke_size, outline_rgb in FONT_MAPS:
        rows = map_rows[map_name]
        required_for_map = nameplate_required if map_name in NAME_FONT_MAPS else required
        required_by_map[map_name] = required_for_map
        if map_name in NAME_FONT_MAPS:
            safe_positions, safe_regions, relocated, missing = ({}, {}, [], map_missing[map_name])
            native_aliases = nameplate_aliases_by_map[map_name]
            glyphs_to_render = [character for character in missing if character not in native_aliases]
        else:
            safe_positions, safe_regions, relocated, missing = plan_localized_glyphs(rows, required_for_map, cell)
            native_aliases = {}
            glyphs_to_render = missing
        if set(missing) != set(map_missing[map_name]):
            raise ValueError(f'Localized font coverage plan diverged for {map_name}')
        relocated = sorted(relocated, key=ord)
        missing = sorted(missing, key=ord)
        new_slots_needed = relocated + glyphs_to_render
        allocated = allocate_slots(rows, cell, len(new_slots_needed)) if new_slots_needed else []
        positions = dict(safe_positions)
        positions.update(zip(new_slots_needed, allocated, strict=True))
        regions = dict(safe_regions)
        regions.update({character: (cell, cell) for character in new_slots_needed})
        rendered_glyphs = sorted(positions, key=ord)
        uv_overrides = patch_localized_uvs(rows, relocated, positions, cell)
        manifest = FONT_BUILD / (map_name + '.tsv')
        manifest.write_text(''.join((f"{ord(character):X}\t{cell}\t{em_size}\t{stroke_size:.2f}\t{''.join((f'{channel:02X}' for channel in outline_rgb or (0, 0, 0)))}\n" for character in rendered_glyphs)), encoding='utf-8')
        tiles = FONT_BUILD / (map_name + '.tiles')
        font_path = NAME_SUPPLEMENT_FONT_PATH if map_name in NAME_FONT_MAPS else FONT_PATH
        font_family = NAME_SUPPLEMENT_FONT_FAMILY if map_name in NAME_FONT_MAPS else ''
        call_native('RenderAndCompressGlyphs', (font_path, font_family, manifest, tiles))
        patch_atlas(asset_dir / atlas_name, tiles, rendered_glyphs, positions, cell, regions)
        packed_table, extension = pack_records(rows, {character: assignments[character] for character in missing}, positions, cell, logical_size, uv_overrides, native_aliases)
        if map_name in NAME_FONT_MAPS:
            original_rows = {struct.unpack_from('<I', row, 0)[0]: row for row in rows}
            patched_rows = {struct.unpack_from('<I', row, 0)[0]: row for row in parse_table(packed_table)}
            if any((patched_rows.get(key) != row for key, row in original_rows.items())):
                raise ValueError(f'Original nameplate font map entries changed in {map_name}')
        (asset_dir / map_name).write_bytes(packed_table)
        expected_localized_uvs[map_name] = {utf8_key(character): (x, y, x + width, y + height) for character, ((x, y), (width, height)) in ((character, (positions[character], regions[character])) for character in rendered_glyphs)}
        if native_aliases:
            original_rows_by_key = {struct.unpack_from('<I', row, 0)[0]: row for row in rows}
            expected_localized_uvs[map_name].update({utf8_key(character): atlas_rect(original_rows_by_key[utf8_key(alias)]) for character, alias in native_aliases.items()})
        expected_atlas_patches[map_name] = {'atlas': atlas_name, 'tiles': tiles, 'characters': rendered_glyphs, 'positions': positions, 'regions': regions, 'cell': cell}
        font_reports[map_name] = {'atlas': atlas_name, 'required': len(required_for_map), 'original_entries': len(rows), 'added': len(extension), 'repainted_existing_entries': 0 if map_name in NAME_FONT_MAPS else len(rendered_glyphs) - len(extension), 'preserved_required_original_entries': len(required_for_map) - len(map_missing[map_name]), 'preserved_original_map_entries': len(rows) if map_name in NAME_FONT_MAPS else 0, 'relocated_existing_entries': len(relocated), 'output_entries': len(rows) + len(extension), 'rendered_font_family': 'native Japanese atlas aliases + Noto Serif SC Black fallback' if map_name in NAME_FONT_MAPS else 'LXGW WenKai', 'raster_fallback_font_family': NAME_SUPPLEMENT_FONT_FAMILY if map_name in NAME_FONT_MAPS else None, 'native_japanese_glyph_aliases': [{'character': character, 'alias': alias} for character, alias in sorted(native_aliases.items(), key=lambda item: ord(item[0]))], 'native_japanese_glyph_alias_count': len(native_aliases), 'rasterized_missing_glyph_count': len(glyphs_to_render) if map_name in NAME_FONT_MAPS else 0, 'supplemental_glyphs_only': map_name in NAME_FONT_MAPS, 'existing_nameplate_glyphs_preserved': map_name in NAME_FONT_MAPS, 'localized_glyph_outline_px': stroke_size, 'localized_glyph_outline_rgb': '#' + ''.join((f'{channel:02X}' for channel in outline_rgb)) if outline_rgb else None, 'localized_glyph_shadow': False, 'localized_glyph_rgb_mask': '#FFFFFF', 'localized_glyph_tint_source': 'Native FontRender vertex color and material color' if map_name in NAME_FONT_MAPS else None, 'native_nameplate_tint_preserved': map_name in NAME_FONT_MAPS, 'new_glyphs': extension, 'atlas_sha256': sha256_file(asset_dir / atlas_name), 'map_sha256': sha256_file(asset_dir / map_name), 'cell_size': cell}
    output_core_path = Path(output_core_path)
    output_core_path.parent.mkdir(parents=True, exist_ok=True)
    plain_output = FONT_BUILD / 'CORE.patched.dec'
    build_core_plain(original_plain, plain_output, asset_dir)
    call_native('CompressLzsFile', (plain_output, output_core_path))
    readback = verify_core_and_maps(plain_output, output_core_path, required_by_map, font_reports, expected_localized_uvs, expected_atlas_patches)
    report = {'source': 'Data/CORE.lzs', 'original_core_lzs_sha256': original_core_hash, 'original_core_plain_sha256': original_plain_hash, 'output_core_lzs_sha256': sha256_file(output_core_path), 'output_core_plain_sha256': sha256_file(plain_output), 'font_source': str(FONT_PATH), 'font_source_sha256': sha256_file(FONT_PATH), 'nameplate_supplement_font_source': str(NAME_SUPPLEMENT_FONT_PATH), 'nameplate_supplement_font_sha256': sha256_file(NAME_SUPPLEMENT_FONT_PATH), 'required_character_count': len(required), 'required_characters': ''.join(sorted(required, key=ord)), 'nameplate_required_character_count': len(nameplate_required), 'nameplate_required_characters': ''.join(sorted(nameplate_required, key=ord)), 'default_name': DEFAULT_FAMILY_NAME + DEFAULT_GIVEN_NAME, 'default_name_source_given': DEFAULT_GIVEN_NAME_SOURCE, 'dynamic_name_marker': DYNAMIC_NAME_MARKER, 'dynamic_name_default_expansion': DEFAULT_GIVEN_NAME, 'default_name_codepoints': [{'character': character, 'codepoint': f'U+{ord(character):04X}'} for character in sorted(default_name_characters, key=ord)], 'default_name_mapping': {'mapped_in_every_font': all((values['default_name_codepoints_mapped'] == len(default_name_characters) for values in readback['font_maps'].values())), 'readback_by_font': {name: values['default_name_codepoints_mapped'] for name, values in readback['font_maps'].items()}}, 'unmapped_after_patch': [], 'runtime_tested': False, 'cp932_user_defined_slots_used': sum((code >= 61504 for code in assignments.values())), 'fonts': font_reports, 'nameplate_style': nameplate_style, 'readback': readback}
    return report
