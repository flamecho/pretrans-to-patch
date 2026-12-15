"""Build a static, version-specific Atmosphere translation overlay."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
import argparse
import copy
import hashlib
import json
import math
import re
import sqlite3
import struct
import unicodedata
import zipfile
import UnityPy
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt
from UnityPy.export.Texture2DConverter import image_to_texture2d
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kaleido_native_tables import extract_arrays, literals, memory_image
from sins_kaleido_assets import _addressable_bundle_map
from sins_kaleido_extract import fullscreen_pages
from unity_addressables_catalog import bundle_crc
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / _ptp_config.value('input_e7572c6624')
EXTRACT = ROOT / _ptp_config.value('input_6862d928ef')
PATCH_WORK = ROOT / _ptp_config.value('input_fdf12856df')
REPORT_WORK = ROOT / _ptp_config.value('input_3db7e24928')
FONT_PATH = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
FONT_LICENSE = ROOT / 'resources/fonts/OFL.txt'
SQLITE_DIR = Path(_ptp_config.value('input_c5a4bf523a'))
OUTPUT_DIR = Path(_ptp_config.value('input_071299d8a7'))
TITLE_ID = '010090802801A000'
PROGRAM_BUILD_ID = 'aef1fb44a4223fba3cc364199ce3aa67'
ACTOR_PC = 35813324
VISIBLE_NATIVE_ARRAYS = {35795676, 35802064, 35813324, 35842664, 30407396, 30408924, 30411668, 30438204, 36006128, 36006296}
MANUAL_TRANSLATIONS = _ptp_config.value('manual_translations_0386f94165')
MANUAL_TRANSLATIONS['ヨルカ'] = ''.join(map(chr, (32422, 23572, 21345)))
ENGLISH_UI = _ptp_config.value('english_ui_8123410111')
JP = re.compile('[\u3040-ヿ]')
EAST_ASIAN = re.compile('[\u3040-ヿ㐀-鿿]')
GIVEN_MACRO = chr(123) + 'GivenName' + chr(125)
FAMILY_MACRO = chr(123) + 'FamilyName' + chr(125)

def normal(value: str) -> str:
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', value))

def load_translations() -> dict[str, str]:
    archive, = SQLITE_DIR.glob('*KALEIDO*.zip')
    with zipfile.ZipFile(archive) as package:
        member, = [item for item in package.namelist() if item.endswith('.sqlite')]
        database = sqlite3.connect(':memory:')
        database.deserialize(package.read(member))
        values = {}
        for source, raw in database.execute('select source,machineTrans from artificialtrans'):
            decoded = json.loads(raw, strict=False)
            target = decoded.get('rengong')
            if isinstance(target, str) and target:
                values[source] = target
        database.close()
    return values

def translation_index(values: dict[str, str]) -> dict[str, str]:
    result = {}
    conflicts = defaultdict(set)
    for source, target in values.items():
        key = normal(source)
        if key in result and result[key] != target:
            conflicts[key].update((result[key], target))
        else:
            result[key] = target
    if conflicts:
        raise ValueError(f'Normalized translation keys conflict: {len(conflicts)}')
    return result

def translations_for_source(source: str, direct: dict[str, str], normalized: dict[str, str]) -> str | None:
    return direct.get(source) or normalized.get(normal(source))

def preserve_dynamic_names(source: str, target: str) -> str:
    if GIVEN_MACRO in source:
        target = target.replace('约尔卡', GIVEN_MACRO)
        if GIVEN_MACRO not in target and '彼は私を' in source and ('お嬢さん' in source):
            target = '（他没有把我当作' + GIVEN_MACRO + '看待，只把我当成“尤尔伍德家的大小姐”而已）'
    if FAMILY_MACRO in source:
        target = target.replace('尤尔乌德', FAMILY_MACRO)
    return target

def split_nameplate(target: str) -> tuple[str, str] | None:
    for opening in ('「', '『', '（', '('):
        boundary = target.find(opening)
        if boundary > 0:
            return (target[:boundary].strip(), target[boundary:])
    return None

def normalize_nameplate(target: str) -> str:
    return re.sub('^\\u5e7c\\u5e74', '年幼的', target)

def native_arrays() -> tuple[list[str], list[dict], dict[int, dict[str, tuple[int, str]]]]:
    metadata = (EXTRACT / 'global-metadata.dat').read_bytes()
    strings = literals(metadata)
    binary = (EXTRACT / 'main').read_bytes()
    if binary[64:80].hex() != PROGRAM_BUILD_ID:
        raise ValueError('Executable Build ID does not match this patch source')
    arrays = extract_arrays(memory_image(binary), strings)
    chapter_tables = defaultdict(list)
    for array in arrays:
        entries = array['values']
        if array['size'] % 3 or not all((index in entries for index in range(array['size']))):
            continue
        triples = [(strings[entries[index]], entries[index + 1], strings[entries[index + 2]]) for index in range(0, array['size'], 3)]
        identifier_count = sum((bool(re.fullmatch('[A-Za-z0-9_]+', key)) for key, _, _ in triples))
        if array['pc'] != 30422020 and identifier_count >= len(triples) * 0.9:
            chapter = next((match.group(1) for key, _, _ in triples if (match := re.match('(EV\\d+)_', key))), None)
            if chapter:
                chapter_tables[chapter].extend(((array['pc'], key, japanese_id, english_id) for key, japanese_id, english_id in triples))
    return (strings, arrays, chapter_tables)

def story_id_translations(strings: list[str], arrays: list[dict], chapter_tables: dict[str, list], direct: dict[str, str], normalized: dict[str, str]) -> tuple[dict[int, str], dict[int, str], set[int], dict]:
    by_pc = {array['pc']: array for array in arrays}
    table_index = {}
    for chapter, records in chapter_tables.items():
        for pc, key, japanese_id, english_id in records:
            table_index.setdefault(pc, {})[key] = (japanese_id, english_id)
    extraction_rows = json.loads((EXTRACT / 'extraction_rows.json').read_text('utf-8'))
    body_targets = defaultdict(Counter)
    speaker_targets = defaultdict(Counter)
    for row in extraction_rows:
        if not row['name']:
            continue
        target = translations_for_source(row['name'] + row['text'], direct, normalized)
        if target is None:
            continue
        split = split_nameplate(target)
        if split is not None:
            speaker_targets[row['name']][normalize_nameplate(split[0])] += 1
        else:
            name_target = translations_for_source(row['name'], direct, normalized)
            if name_target:
                speaker_targets[row['name']][normalize_nameplate(name_target)] += 1
    source_pairs = {}
    missing = []
    story_source_matches = Counter()
    row_locations = defaultdict(set)
    used_keys = set()
    source_missing_key_fallbacks = 0
    for row in extraction_rows:
        script = row['script']
        chapter = script.rsplit('_', 1)[0]
        local = chapter_tables.get(chapter, [])
        if script == 'EV00_01':
            local = [record for records in chapter_tables.values() for record in records if record[0] == 35902984]
        if script.startswith('EV01_') and local:
            first_pc = min((record[0] for record in local))
            local = [record for record in local if record[0] == first_pc]
        if script.startswith('EV03_') and len(local) > 1:
            selected = {'EV03_01': 29199080, 'EV03_02': 29543108, 'EV03_03': 29886932}[script]
            local = [record for record in local if record[0] == selected]
        source_id = next((japanese_id for pc, key, japanese_id, english_id in local if key == row['key']), None)
        if source_id is None:
            if script == 'EV36_01' and row['line'] == 855 and (row['key'] == '01') and (row['text'] == '01'):
                source_missing_key_fallbacks += 1
                continue
            missing.append({'script': script, 'key': row['key'], 'line': row['line']})
            continue
        source_text = strings[source_id]
        source_pairs[source_id] = source_text
        lookup_key = row['name'] + row['text']
        target = translations_for_source(lookup_key, direct, normalized)
        if target is None:
            missing.append({'script': script, 'key': row['key'], 'line': row['line'], 'source': lookup_key})
            continue
        story_source_matches['sqlite_exact' if lookup_key in direct else 'sqlite_nfkc_whitespace'] += 1
        if row['name']:
            split = split_nameplate(target)
            speaker = speaker_targets.get(row['name'], Counter()).most_common(1)
            speaker = speaker[0][0] if speaker else ''
            if split is not None:
                speaker, body = split
            elif speaker and target.startswith(speaker):
                body = target[len(speaker):]
            else:
                missing.append({'script': script, 'key': row['key'], 'line': row['line'], 'bad_translation_format': target})
                continue
        else:
            body = target
            if source_text.startswith(('「', '『', '（', '(')):
                split = split_nameplate(target)
                if split is not None:
                    body = split[1]
        body = preserve_dynamic_names(source_text, body)
        body_targets[source_id][body] += 1
        used_keys.add(lookup_key)
        row_locations[source_id].add((script, row['line']))
    ambiguous = {source_id: dict(values) for source_id, values in body_targets.items() if len(values) > 1}
    missing_speakers = {name: dict(values) for name, values in speaker_targets.items() if len(values) > 1}
    if missing:
        report = {'missing': missing, 'conflicting_story_body_translations': {str(source_id): {'source': strings[source_id], 'translations': translations, 'locations': sorted(row_locations[source_id])} for source_id, translations in ambiguous.items()}, 'conflicting_speaker_translations': missing_speakers}
        (REPORT_WORK / 'sins_story_translation_check.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
        raise ValueError(f'Story translation lookup failed: missing={len(missing)}')
    body_ids = {index: values.most_common(1)[0][0] for index, values in body_targets.items()}
    actor_array, = [array for array in arrays if array['pc'] == ACTOR_PC]
    actor_ids = {actor_index // 3: actor_value for actor_index, actor_value in actor_array['values'].items() if actor_index % 3 == 0}
    actor_source_ids = {value for index, value in actor_ids.items()}
    name_ids = {}
    missing_actor_names = []
    for index, value in actor_ids.items():
        source = strings[value]
        candidates = speaker_targets.get(source, Counter())
        target = candidates.most_common(1)[0][0] if candidates else translations_for_source(source, direct, normalized)
        if target:
            name_ids[value] = normalize_nameplate(target)
        else:
            missing_actor_names.append({'literal_id': value, 'source': source})
    info = {'story_rows': len(extraction_rows), 'story_translation_keys': len(used_keys), 'translated_body_literal_ids': len(body_ids), 'translated_actor_name_literal_ids': len(name_ids), 'actor_names_translated_in_script_context': len(name_ids), 'ambiguous_shared_story_literals_resolved_by_most_common': len(ambiguous), 'ambiguous_nameplate_translations_resolved_by_most_common': len(missing_speakers), 'source_missing_key_fallbacks_left_unchanged': source_missing_key_fallbacks, 'story_translation_provenance': dict(story_source_matches), 'story_source_translation_keys': len(used_keys)}
    return (body_ids, name_ids, actor_source_ids, info)

def generic_translation_ids(strings: list[str], arrays: list[dict], body_ids: dict[int, str], actor_literal_ids: set[int], actor_name_translations: dict[str, str], direct: dict[str, str], normalized: dict[str, str]) -> tuple[dict[int, str], list[dict], dict]:
    changes = {}
    unresolved = {}
    provenance_records = []
    provenance_counts = Counter()
    for array in arrays:
        if array['pc'] not in VISIBLE_NATIVE_ARRAYS and array['pc'] != ACTOR_PC:
            continue
        for slot, literal_id in array['values'].items():
            if array['pc'] == ACTOR_PC and int(slot) % 3 != 0:
                continue
            source = strings[literal_id]
            if literal_id in body_ids or (array['pc'] != ACTOR_PC and (not EAST_ASIAN.search(source))):
                continue
            target = actor_name_translations.get(source) or MANUAL_TRANSLATIONS.get(source) or translations_for_source(source, direct, normalized)
            if target is None:
                unresolved.setdefault(literal_id, {'source': source, 'arrays': []})['arrays'].append(array['pc'])
                continue
            target = preserve_dynamic_names(source, target)
            if literal_id in changes and changes[literal_id] != target:
                unresolved[literal_id] = {'source': source, 'conflicting_targets': [changes[literal_id], target]}
                continue
            changes[literal_id] = target
            if source in actor_name_translations:
                origin = 'sqlite_story_nameplate'
            elif source in MANUAL_TRANSLATIONS:
                origin = 'manual_supplement'
            elif source in direct:
                origin = 'sqlite_exact'
            else:
                origin = 'sqlite_nfkc_whitespace'
            provenance_counts[origin] += 1
            provenance_records.append({'literal_id': literal_id, 'source': source, 'target': target, 'origin': origin})
    report = [{'literal_id': literal_id, **record} for literal_id, record in sorted(unresolved.items())]
    provenance = {'translated_nonstory_literal_ids': len(changes), 'nonstory_translation_provenance': dict(provenance_counts), 'visible_translation_records': provenance_records}
    return (changes, report, provenance)

def patch_metadata_strings(source: bytes, replacements: dict[int, str]) -> tuple[bytes, dict]:
    header = list(struct.unpack_from('<64I', source))
    table_offset, table_size, literal_count, data_offset, old_data_size = header[2:7]
    if table_size != literal_count * 4 or data_offset + old_data_size > len(source):
        raise ValueError('Unexpected string-literal metadata layout')
    offsets = list(struct.unpack_from(f'<{literal_count}I', source, table_offset))
    original_strings = [source[data_offset + start:data_offset + end].decode('utf-8') for start, end in zip(offsets, offsets[1:])]
    if any((index < 0 or index >= len(original_strings) for index in replacements)):
        raise ValueError('Replacement literal ID outside table')
    texts = list(original_strings)
    for literal_id, target in replacements.items():
        if any((character in target for character in '\x00\r')):
            raise ValueError(f'Invalid control in literal {literal_id}')
        texts[literal_id] = target
    output_offsets = [0]
    output_heap = bytearray()
    changed = 0
    for before, target in zip(original_strings, texts):
        data = target.encode('utf-8')
        if target != before:
            changed += 1
        output_heap.extend(data)
        output_offsets.append(len(output_heap))
    if len(output_heap) > old_data_size:
        grown_by = len(output_heap) - old_data_size
    else:
        grown_by = 0
    data_end = data_offset + old_data_size
    output = bytearray(source[:data_offset])
    output.extend(output_heap)
    if not grown_by:
        output.extend(bytes(old_data_size - len(output_heap)))
    output.extend(source[data_end:])
    struct.pack_into(f'<{len(output_offsets)}I', output, table_offset, *output_offsets)
    struct.pack_into('<I', output, 24, len(output_heap))
    if grown_by:
        for position in range(32, 256, 8):
            offset, size = struct.unpack_from('<II', source, position)
            if data_end <= offset < len(source):
                struct.pack_into('<I', output, position, offset + grown_by)
    if len(output) != len(source) + grown_by:
        raise ValueError('Metadata growth verification failed')
    proof = {'source_heap_bytes': old_data_size, 'target_heap_bytes': len(output_heap), 'heap_growth': grown_by, 'changed_unique_literal_ids': changed, 'original_metadata_sha256': hashlib.sha256(source).hexdigest(), 'output_metadata_sha256': hashlib.sha256(output).hexdigest()}
    return (bytes(output), proof)

def text_bearing(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ('m_Text', 'm_text') and isinstance(value, str) and value:
                yield (node, key, value)
            else:
                yield from text_bearing(value)
    elif isinstance(node, list):
        for value in node:
            yield from text_bearing(value)

def patch_font_object(obj, source_font: bytes) -> bool:
    tree = obj.read_typetree()
    old = bytes(tree.get('m_FontData') or b'')
    if old == source_font:
        return False
    if not old:
        return False
    tree['m_FontData'] = source_font
    obj.save_typetree(tree)
    return True

def sdf_atlas(codes: set[int], font_path: Path, point_size: int, pad: int, bold: bool, existing_codes: set[int], width: int=4096, supersample: int=1, stroke_width: float | None=None, area_downsample: bool=False, distance_supersample: int | None=None) -> tuple[Image.Image, list[dict], list[dict]]:
    if supersample < 1:
        raise ValueError(f'Invalid SDF supersampling factor: {supersample}')
    if distance_supersample is None:
        distance_supersample = supersample
    if distance_supersample < 1 or distance_supersample > supersample:
        raise ValueError(f'Invalid SDF distance supersampling factor: {distance_supersample}')
    font = ImageFont.truetype(str(font_path), point_size)
    raster_font = font if supersample == 1 else ImageFont.truetype(str(font_path), point_size * supersample)
    codes = sorted((codes | existing_codes) - {8203, 65279})
    placements = []
    x = 0
    y = 0
    row_height = 0
    for code in codes:
        character = chr(code)
        left, top, right, bottom = font.getbbox(character, anchor='ls')
        glyph_width = max(0, right - left)
        glyph_height = max(0, bottom - top)
        cell_width = max(1, glyph_width + 2 * pad)
        cell_height = max(1, glyph_height + 2 * pad)
        if cell_width > width:
            raise ValueError(f'Font glyph wider than atlas: {character!r}')
        if x + cell_width > width:
            y += row_height
            x = 0
            row_height = 0
        placements.append((code, left, top, glyph_width, glyph_height, x, y, cell_width, cell_height))
        x += cell_width
        row_height = max(row_height, cell_height)
    needed_height = max(1024, y + row_height)
    height = 1 << math.ceil(math.log2(needed_height))
    if height > 8192:
        raise ValueError(f'Font atlas exceeds 8192 rows: {height}')
    atlas = Image.new('L', (width, height), 0)
    glyphs = []
    characters = []
    for index, (code, left, top, glyph_width, glyph_height, x, y, cell_width, cell_height) in enumerate(placements):
        character = chr(code)
        raster_padding = pad * supersample
        patch = Image.new('L', (cell_width * supersample, cell_height * supersample), 0)
        draw = ImageDraw.Draw(patch)
        raster_left, raster_top, _, _ = raster_font.getbbox(character, anchor='ls')
        synthetic_stroke = supersample if bold and stroke_width is None else round(stroke_width * supersample) if stroke_width is not None and character.strip() else 0
        draw.text((raster_padding - raster_left, raster_padding - raster_top), character, font=raster_font, fill=255, anchor='ls', stroke_width=synthetic_stroke, stroke_fill=255)
        if distance_supersample == supersample:
            mask = np.asarray(patch) >= 128
        else:
            distance_size = (cell_width * distance_supersample, cell_height * distance_supersample)
            distance_mask = patch.resize(distance_size, Image.Resampling.LANCZOS)
            mask = np.asarray(distance_mask) >= 128
        if mask.any():
            signed = (distance_transform_edt(mask) - distance_transform_edt(~mask)) / distance_supersample
            distance = np.clip(127.5 + signed * (127.5 / pad), 0, 255).astype('uint8')
            if supersample == 1:
                distance_image = Image.fromarray(distance)
            else:
                high_distance = Image.fromarray(distance.astype('float32'), mode='F')
                resized_distance = high_distance.resize((cell_width, cell_height), Image.Resampling.BOX if area_downsample else Image.Resampling.LANCZOS)
                distance_image = Image.fromarray(np.clip(np.asarray(resized_distance), 0, 255).astype('uint8'))
            atlas.paste(distance_image, (x, y))
        glyph_index = index + 1
        glyphs.append({'m_Index': glyph_index, 'm_Metrics': {'m_Width': float(glyph_width), 'm_Height': float(glyph_height), 'm_HorizontalBearingX': float(left), 'm_HorizontalBearingY': float(-top), 'm_HorizontalAdvance': float(font.getlength(character))}, 'm_GlyphRect': {'m_X': x + pad, 'm_Y': height - y - pad - glyph_height, 'm_Width': glyph_width, 'm_Height': glyph_height}, 'm_Scale': 1.0, 'm_AtlasIndex': 0, 'm_ClassDefinitionType': 0})
        characters.append({'m_ElementType': 1, 'm_Unicode': code, 'm_GlyphIndex': glyph_index, 'm_Scale': 1.0})
    return (atlas, glyphs, characters)

def update_materials(env, texture_id: int, width: int, height: int, gradient_scale: float) -> int:
    modified = 0
    for obj in env.objects:
        if obj.type.name != 'Material':
            continue
        tree = obj.read_typetree()
        saved = tree.get('m_SavedProperties', {})
        matches = any((key == '_MainTex' and value['m_Texture']['m_PathID'] == texture_id for key, value in saved.get('m_TexEnvs', [])))
        if not matches:
            continue
        floats = saved.get('m_Floats', [])
        for index, (key, value) in enumerate(floats):
            if key == '_TextureWidth':
                floats[index] = (key, float(width))
            elif key == '_TextureHeight':
                floats[index] = (key, float(height))
            elif key == '_GradientScale':
                floats[index] = (key, float(gradient_scale))
        obj.save_typetree(tree)
        modified += 1
    return modified

def patch_binary_catalog(source: bytes, payload: dict[str, bytes], original_bundles: dict[str, bytes]) -> tuple[bytes, list[dict]]:
    output = bytearray(source)
    proof = []
    for relative, data in payload.items():
        if not relative.endswith('.bundle'):
            continue
        name = PurePosixPath(relative).name
        old = original_bundles[name]
        key = name.encode('ascii')
        start = source.find(key)
        if start < 0 or source.find(key, start + len(key)) >= 0:
            raise ValueError(f'Cannot uniquely locate binary Addressables record {name}')
        old_pair = struct.pack('<II', bundle_crc(old), len(old))
        low = start + len(key)
        high = min(len(source), start + 512)
        matches = []
        cursor = low
        while True:
            position = source.find(old_pair, cursor, high)
            if position < 0:
                break
            matches.append(position)
            cursor = position + 1
        if len(matches) != 1:
            raise ValueError(f'Cannot uniquely verify CRC/size in binary Addressables record {name}: {matches}')
        offset = matches[0]
        new_pair = struct.pack('<II', bundle_crc(data), len(data))
        if old_pair == new_pair:
            raise ValueError(f'Unexpected unchanged changed-bundle catalog pair: {name}')
        output[offset:offset + len(new_pair)] = new_pair
        proof.append({'bundle': name, 'catalog_offset': offset, 'source_crc32': struct.unpack_from('<I', old_pair)[0], 'target_crc32': struct.unpack_from('<I', new_pair)[0], 'source_size': len(old), 'target_size': len(data)})
    check = bytes(output)
    for item in proof:
        start = check.find(item['bundle'].encode('ascii'))
        pair = struct.pack('<II', item['target_crc32'], item['target_size'])
        if start < 0 or check[item['catalog_offset']:item['catalog_offset'] + 8] != pair:
            raise ValueError('Binary Addressables catalog pair readback failed')
    return (check, proof)

def rebuild_static_font(env, font_obj, tree, codes: set[int], font_path: Path, glyph_cache: dict | None=None, raster_point_size: int | None=None) -> dict:
    old_face = copy.deepcopy(tree['m_FaceInfo'])
    point_size = int(round(old_face['m_PointSize']))
    pad = int(tree['m_AtlasPadding'])
    bold = 'Bold' in old_face.get('m_StyleName', '') or 'Bold' in tree.get('m_Name', '')
    existing_codes = {row['m_Unicode'] for row in tree['m_CharacterTable']}
    raster_size = raster_point_size or point_size
    cache_key = (raster_size, pad, bold, frozenset(codes), frozenset(existing_codes))
    cached = glyph_cache.get(cache_key) if glyph_cache is not None else None
    if cached is None:
        cached = sdf_atlas(codes, font_path, raster_size, pad, bold, existing_codes)
        if glyph_cache is not None:
            glyph_cache[cache_key] = cached
    atlas, source_glyphs, characters = cached
    glyphs = copy.deepcopy(source_glyphs)
    if raster_size != point_size:
        metric_scale = point_size / raster_size
        for glyph in glyphs:
            metrics = glyph['m_Metrics']
            for key in ('m_Width', 'm_Height', 'm_HorizontalBearingX', 'm_HorizontalBearingY', 'm_HorizontalAdvance'):
                metrics[key] *= metric_scale
    texture_ref = tree['m_AtlasTextures'][int(tree['m_AtlasTextureIndex'])]
    if texture_ref['m_FileID'] != 0:
        raise ValueError('Unexpected external static font atlas')
    texture = font_obj.assets_file.objects[texture_ref['m_PathID']]
    texture_tree = texture.read_typetree()
    rgba = Image.new('RGBA', atlas.size, (255, 255, 255, 255))
    rgba.putalpha(atlas)
    encoded, format_id = image_to_texture2d(rgba, 1, texture.platform, texture_tree.get('m_PlatformBlob'))
    texture_tree.update({'m_Width': atlas.width, 'm_Height': atlas.height, 'm_CompleteImageSize': len(encoded), 'm_TextureFormat': int(format_id), 'm_MipCount': 1, 'image data': encoded, 'm_StreamData': {'offset': 0, 'size': 0, 'path': ''}})
    texture.save_typetree(texture_tree)
    face = copy.deepcopy(old_face)
    face['m_FamilyName'] = 'Roboto'
    tree.update({'m_FaceInfo': face, 'm_GlyphTable': glyphs, 'm_CharacterTable': characters, 'm_AtlasWidth': atlas.width, 'm_AtlasHeight': atlas.height, 'm_AtlasPopulationMode': 0, 'm_UsedGlyphRects': [], 'm_FreeGlyphRects': [], 'm_FontFeatureTable': {**tree['m_FontFeatureTable'], 'm_GlyphPairAdjustmentRecords': []}})
    font_obj.save_typetree(tree)
    materials = update_materials(env, texture.path_id, atlas.width, atlas.height, 2 * pad)
    return {'font': tree['m_Name'], 'path_id': font_obj.path_id, 'point_size': old_face['m_PointSize'], 'style': old_face['m_StyleName'], 'glyphs': len(characters), 'atlas': [atlas.width, atlas.height], 'texture_path_id': texture.path_id, 'material_count': materials}

def roboto_named_font(source_font: bytes) -> bytes:
    from io import BytesIO
    font = TTFont(BytesIO(source_font))
    name_table = font['name']
    names = {1: 'Roboto', 4: 'Roboto', 6: 'Roboto-Regular', 16: 'Roboto'}
    for record in name_table.names:
        replacement = names.get(record.nameID)
        if replacement is not None:
            record.string = replacement.encode(record.getEncoding())
    for name_id, value in names.items():
        if not any((record.nameID == name_id for record in name_table.names)):
            name_table.setName(value, name_id, 3, 1, 1033)
    font['name'] = name_table
    output = BytesIO()
    font.save(output)
    renamed = output.getvalue()
    check = TTFont(BytesIO(renamed))
    actual = {name_id: {record.toUnicode() for record in check['name'].names if record.nameID == name_id} for name_id in names}
    if any((values != {names[name_id]} for name_id, values in actual.items())):
        raise ValueError(f'Roboto font-name readback failed: {actual}')
    return renamed

def patch_asset_bundles(payload: dict[str, bytes], translations: dict[str, str], cjk_codes: set[int]) -> tuple[dict[str, bytes], list[dict], dict]:
    input_root = ASSETS / 'verified_addressables'
    catalog = (ASSETS / 'source_assets/Data/StreamingAssets/aa/catalog.bin').read_bytes()
    addressables = _addressable_bundle_map(catalog)
    original = {}
    font_results = []
    native_font_results = []
    bundle_stats = Counter()
    glyph_cache = {}
    source_font = roboto_named_font(FONT_PATH.read_bytes())
    source_font_names = ['Roboto']
    for bundle_path in sorted(input_root.glob('*.bundle')):
        name = bundle_path.name
        original[name] = bundle_path.read_bytes()
        if not any((key.startswith('Scripts/') for key in addressables.get(name, set()))):
            env = UnityPy.load(original[name])
            changed = False
            for obj in env.objects:
                if obj.type.name == 'Font':
                    try:
                        tree = obj.read_typetree()
                    except Exception:
                        continue
                    if tree.get('m_Name') == 'Roboto-Regular' and tree.get('m_FontData'):
                        old = bytes(tree['m_FontData'])
                        old_names = list(tree.get('m_FontNames') or [])
                        if old != source_font or old_names != source_font_names:
                            tree['m_FontData'] = source_font
                            tree['m_FontNames'] = source_font_names
                            obj.save_typetree(tree)
                            changed = True
                            bundle_stats['native_font_objects'] += 1
                            native_font_results.append({'bundle': name, 'path_id': obj.path_id, 'original_bytes': len(old), 'replacement_bytes': len(source_font), 'replacement_sha256': hashlib.sha256(source_font).hexdigest(), 'font_names_before': old_names, 'font_names_after': source_font_names})
                    continue
                if obj.type.name != 'MonoBehaviour':
                    continue
                try:
                    tree = obj.read_typetree()
                except Exception:
                    continue
                if 'm_CharacterTable' in tree and tree.get('m_AtlasPopulationMode') == 1:
                    if tree.get('m_Name') == 'Roboto-Regular SDF':
                        font_results.append(rebuild_static_font(env, obj, tree, cjk_codes, FONT_PATH, glyph_cache, raster_point_size=42))
                        tree['m_IsMultiAtlasTexturesEnabled'] = 0
                        obj.save_typetree(tree)
                        changed = True
                        bundle_stats['dialogue_static_fonts'] += 1
                    continue
                if 'm_CharacterTable' in tree and tree.get('m_Name') in ('DFGOTP3 SDF_termInfo', 'SourceHanSerifJP-Bold SDF'):
                    font_results.append(rebuild_static_font(env, obj, tree, cjk_codes, FONT_PATH))
                    changed = True
                    bundle_stats['static_fonts'] += 1
                    continue
                if 'm_FontData' in tree and tree.get('m_Name') == 'Roboto-Regular':
                    if tree.get('m_FontData'):
                        tree['m_FontData'] = source_font
                        obj.save_typetree(tree)
                        changed = True
                        bundle_stats['native_font_objects'] += 1
                for node, field, value in text_bearing(tree):
                    target = translations.get(value)
                    if target is not None and target != value:
                        node[field] = target
                        changed = True
                        bundle_stats['ui_text_fields'] += 1
                if changed and tree.get('m_CharacterTable') is None:
                    obj.save_typetree(tree)
            if changed:
                packed = next(iter(env.files.values())).save(packer='original')
                check = UnityPy.load(packed)
                if not check.objects:
                    raise ValueError(f'Empty rebuilt Addressables bundle: {name}')
                for replacement in (item for item in native_font_results if item['bundle'] == name):
                    font_obj = next((item for item in check.objects if item.type.name == 'Font' and item.path_id == replacement['path_id']), None)
                    if font_obj is None:
                        raise ValueError(f'Native font missing after bundle rebuild: {name}')
                    font_tree = font_obj.read_typetree()
                    if bytes(font_tree.get('m_FontData') or b'') != source_font or list(font_tree.get('m_FontNames') or []) != source_font_names:
                        raise ValueError(f'Native font data/name readback failed: {name}')
                payload[f'Data/StreamingAssets/aa/Switch/{name}'] = packed
                bundle_stats['changed_bundles'] += 1
    shared_resources = ASSETS / 'source_assets/Data/resources.assets'
    if shared_resources.is_file():
        env = UnityPy.load(str(shared_resources))
        changed = False
        for obj in env.objects:
            if obj.type.name != 'Font':
                continue
            try:
                tree = obj.read_typetree()
            except Exception:
                continue
            if tree.get('m_Name') != 'Roboto-Regular' or not tree.get('m_FontData'):
                continue
            old = bytes(tree['m_FontData'])
            old_names = list(tree.get('m_FontNames') or [])
            if old == source_font and old_names == source_font_names:
                continue
            tree['m_FontData'] = source_font
            tree['m_FontNames'] = source_font_names
            obj.save_typetree(tree)
            changed = True
            bundle_stats['shared_native_font_objects'] += 1
            native_font_results.append({'bundle': 'resources.assets', 'path_id': obj.path_id, 'original_bytes': len(old), 'replacement_bytes': len(source_font), 'replacement_sha256': hashlib.sha256(source_font).hexdigest(), 'font_names_before': old_names, 'font_names_after': source_font_names})
        if changed:
            packed = next(iter(env.files.values())).save(packer='original')
            check = UnityPy.load(packed)
            replaced = [obj for obj in check.objects if obj.type.name == 'Font' and obj.peek_name() == 'Roboto-Regular']
            if not replaced or any((bytes(obj.read_typetree().get('m_FontData') or b'') != source_font or list(obj.read_typetree().get('m_FontNames') or []) != source_font_names for obj in replaced)):
                raise ValueError('Shared native font data/name replacement readback failed')
            payload['Data/resources.assets'] = packed
    catalog_bytes, catalog_proof = patch_binary_catalog(catalog, payload, original)
    payload['Data/StreamingAssets/aa/catalog.bin'] = catalog_bytes
    return (payload, font_results, {'bundle_counts': dict(bundle_stats), 'native_font_replacements': native_font_results, 'catalog': catalog_proof})

def build(manifest_only: bool=False) -> None:
    if not manifest_only and PATCH_WORK.exists() and any(PATCH_WORK.iterdir()):
        raise FileExistsError(f'Refusing to reuse non-empty stage: {PATCH_WORK}')
    if not manifest_only:
        PATCH_WORK.mkdir(parents=True, exist_ok=True)
    if not FONT_PATH.is_file() or not FONT_LICENSE.is_file():
        raise FileNotFoundError('Missing configured LXGW font source or its OFL license')
    direct = load_translations()
    normalized = translation_index(direct)
    strings, arrays, tables = native_arrays()
    body_ids, actor_name_ids, excluded_literal_ids, story_info = story_id_translations(strings, arrays, tables, direct, normalized)
    actor_name_translations = {strings[literal_id]: target for literal_id, target in actor_name_ids.items()}
    nonstory, unresolved, nonstory_info = generic_translation_ids(strings, arrays, body_ids, excluded_literal_ids, actor_name_translations, direct, normalized)
    if unresolved:
        unresolved_path = REPORT_WORK / 'sins_nonstory_visible_strings_untranslated.json'
        unresolved_path.write_text(json.dumps(unresolved, ensure_ascii=False, indent=2), 'utf-8')
        raise ValueError(f'{len(unresolved)} non-story native strings need reviewed translations: {unresolved_path}')
    replacements = {**nonstory, **body_ids, **actor_name_ids}
    modified_metadata, metadata_proof = patch_metadata_strings((EXTRACT / 'global-metadata.dat').read_bytes(), replacements)
    updated_strings = literals(modified_metadata)
    for literal_id, target in replacements.items():
        if updated_strings[literal_id] != target:
            raise ValueError(f'Global metadata literal readback failed at {literal_id}')
    if manifest_only:
        return
    payload = {f'Data/Managed/Metadata/global-metadata.dat': modified_metadata}
    ui_texts = {**ENGLISH_UI}
    ui_texts.update({old: target for old, target in zip(strings, updated_strings) if old != target})
    target_codes = set(range(32, 127))
    for value in replacements.values():
        if value and len(value) < 20000:
            target_codes.update((ord(character) for character in value if character not in '\r\n\t'))
    for value in ui_texts.values():
        target_codes.update(map(ord, value))
    payload, font_results, asset_proof = patch_asset_bundles(payload, ui_texts, target_codes)
    final_name = '[NS-JP]sins of KALEIDO_简体中文补丁_v0.7_Atmosphere.zip'
    final_path = OUTPUT_DIR / final_name
    if final_path.exists():
        raise FileExistsError(f'Refusing to overwrite existing package: {final_path}')
    package_root = PurePosixPath('atmosphere') / 'contents' / TITLE_ID / 'romfs'
    package_manifest = {path: (hashlib.sha256(data).hexdigest(), len(data)) for path, data in sorted(payload.items())}
    report = _ptp_config.value('text_mapping_e02f7b9e96')
    readme = f"[NS-JP] sins of KALEIDO 塔巡りし因果の魔女 简体中文补丁 v0.7\n适用 Title ID：{TITLE_ID}\n程序 Build ID：{PROGRAM_BUILD_ID}{_ptp_config.value('text_data_7cfd09dbc0')}"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(final_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as package:
        package.writestr('安装说明.txt', readme)
        package.writestr('构建摘要.json', json.dumps(report, ensure_ascii=False, indent=2))
        package.writestr('翻译来源.json', json.dumps({'source_database_rows': len(direct), 'story': story_info, 'native_nonstory': {key: value for key, value in nonstory_info.items() if key != 'visible_translation_records'}, 'visible_translation_records': nonstory_info['visible_translation_records'], 'english_ui_manual_translations': ENGLISH_UI, 'manual_supplement_dictionary': MANUAL_TRANSLATIONS}, ensure_ascii=False, indent=2))
        package.writestr('fonts/OFL.txt', FONT_LICENSE.read_bytes())
        for relative, data in sorted(payload.items()):
            package.writestr((package_root / relative).as_posix(), data)
    with zipfile.ZipFile(final_path) as package:
        names = package.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate paths in final archive')
        actual = {}
        for member in names:
            if member.endswith('.json') or member.endswith('.txt') or member.endswith('.dat') or member.endswith('.assets') or member.endswith('.bundle') or member.endswith('.bin') or member.endswith('.hash'):
                data = package.read(member)
                if member.startswith('atmosphere/'):
                    actual[member.removeprefix(package_root.as_posix() + '/')] = hashlib.sha256(data).hexdigest()
        if actual != {path: digest for path, (digest, length) in package_manifest.items()}:
            raise ValueError('Final package payload SHA-256 readback failed')
        if any((name.lower().endswith(('.nsp', '.nca', '.tik', '.keys')) for name in names)):
            raise ValueError('Forbidden game/key material present in package')
    (PATCH_WORK / '构建摘要.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({'package': str(final_path), 'sha256': hashlib.sha256(final_path.read_bytes()).hexdigest(), 'coverage': story_info, 'nonstory': nonstory_info, 'native_metadata': metadata_proof, 'fonts': font_results, 'addressables': asset_proof}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-only', action='store_true')
    args = parser.parse_args()
    build(manifest_only=args.audit_only)
