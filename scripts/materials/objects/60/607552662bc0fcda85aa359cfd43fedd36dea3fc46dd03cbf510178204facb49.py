from __future__ import annotations
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import defaultdict
import copy
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
import struct
import tempfile
import unicodedata
import zipfile
import numpy as np
from PIL import Image, ImageFont
from scipy import ndimage
from fontTools import subset as font_subset
from fontTools.ttLib import TTFont
from UnityPy.streams import EndianBinaryWriter
import UnityPy
WORK_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = WORK_ROOT / 'source_unpack'
SOURCE_ASSETS_ROOT = SOURCE_ROOT / 'source_assets' / 'Data'
LOOSE_FONT_RESOURCE_PATH = SOURCE_ASSETS_ROOT / 'Resources' / 'unity default resources'
LOOSE_FONT_RESOURCE_ROMFS_PATH = 'Data/Resources/unity default resources'
ADDRESSABLE_ROOT = SOURCE_ROOT / 'verified_addressables'
EXTERNAL_OWNER_ROOT = SOURCE_ROOT / 'verified_external_owners'
FONT_ROOT = Path(_ptp_config.value('input_f6ae082639'))
FONT_AUDIT_PATH = WORK_ROOT / 'reports' / 'font_preview_2026-11-30_v7_selected_all' / '字体字格总览与字重判定.json'
NONSTORY_PATH = WORK_ROOT / 'reports' / 'nonstory_translation_candidates.json'
NAMEPLATE_PATH = WORK_ROOT / 'reports' / 'nameplate_zh.json'
UNPACK_SUMMARY_PATH = SOURCE_ROOT / 'unpack_summary.json'
ROMFS_INVENTORY_PATH = SOURCE_ROOT / 'romfs_inventory.json'
FULL_FONT_INVENTORY_PATH = WORK_ROOT / 'reports' / 'romfs_font_inventory_2026-11-30.json'
FONT_BUNDLE_EXTRACTION_PATH = WORK_ROOT / 'reports' / 'font_bearing_bundle_extraction_2026-11-30_v2.json'
UI_LEDGER_PATHS = (WORK_ROOT / 'reports' / 'ui_array_translation_ledger_2026-11-30.json', WORK_ROOT / 'reports' / 'ui_array_translation_ledger_supplement_2026-11-30.json')
OUTPUT_PARTIAL = WORK_ROOT / 'stage_fonts_2026-12-01_v9_compact.partial'
OUTPUT_FINAL = WORK_ROOT / 'stage_fonts_2026-12-01_v9_compact'
FONT_SCALE_MULTIPLIER = 1.1
GLYPH_ADVANCE_MULTIPLIER = 0.9
SDF_TYPE_GUID = bytes.fromhex('95a18f96f4201d2d26ded9ca2123d2ad')
TYPE_TREE_BUNDLE = ADDRESSABLE_ROOT / '1bfbf41b97f931b83462a36b22c584af.bundle'
SUPERSAMPLE = 4
SUPPORTED_TARGET_KEYS = {'draft_zh', 'translation_target', 'target_zh', 'zh_target'}
TARGET_FONT_FILES = {'Regular': FONT_ROOT / 'LXGWWenKai-Regular.ttf', 'Medium': FONT_ROOT / 'LXGWWenKai-Medium.ttf'}

def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()

def canonical_json_sha256(value) -> str:
    payload = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return sha256_bytes(payload)

def normalize_typetree_for_serialization(value):
    if isinstance(value, float):
        return struct.unpack('<f', struct.pack('<f', value))[0]
    if isinstance(value, dict):
        return {key: normalize_typetree_for_serialization(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_typetree_for_serialization(item) for item in value]
    return value

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def preview_source_signatures(serialized_file, tree: dict) -> dict:
    refs = tree.get('m_AtlasTextures', [])
    atlas_index = int(tree.get('m_AtlasTextureIndex', 0))
    if atlas_index < 0 or atlas_index >= len(refs):
        raise ValueError(f"Active atlas pointer missing for {tree.get('m_Name')}.")
    atlas_ref = refs[atlas_index]
    if int(atlas_ref.get('m_FileID', 0)) != 0:
        raise ValueError(f"Preview source atlas is external for {tree.get('m_Name')}.")
    atlas_path_id = int(atlas_ref.get('m_PathID', 0))
    texture_candidates = [obj for obj in serialized_file.get_objects() if obj.type.name == 'Texture2D' and int(obj.path_id) == atlas_path_id]
    if len(texture_candidates) != 1:
        raise ValueError(f"Expected one atlas texture {atlas_path_id} for {tree.get('m_Name')}.")
    atlas = texture_candidates[0].read().image.convert('RGBA').getchannel('A')
    face = tree['m_FaceInfo']
    return {'atlas_sha256': sha256_bytes(atlas.tobytes()), 'atlas_dimensions': list(atlas.size), 'preview_glyph_sha256': sha256_bytes(json.dumps({'characters': tree['m_CharacterTable'], 'glyphs': tree['m_GlyphTable'], 'face': face}, sort_keys=True, separators=(',', ':')).encode('utf-8')), 'source_signatures': {'face_info_sha256': canonical_json_sha256(face), 'character_table_sha256': canonical_json_sha256(tree.get('m_CharacterTable', [])), 'glyph_table_sha256': canonical_json_sha256(tree.get('m_GlyphTable', [])), 'face_tables_sha256': canonical_json_sha256({'face_info': face, 'character_table': tree.get('m_CharacterTable', []), 'glyph_table': tree.get('m_GlyphTable', []), 'atlas_width': tree.get('m_AtlasWidth'), 'atlas_height': tree.get('m_AtlasHeight'), 'atlas_padding': tree.get('m_AtlasPadding')})}}

def read_tree_node():
    env = UnityPy.load(str(TYPE_TREE_BUNDLE))
    matches = [obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and getattr(obj.serialized_type, 'script_id', None) == SDF_TYPE_GUID and (obj.serialized_type.node is not None)]
    if not matches:
        raise RuntimeError(f'Could not obtain TMP FontAsset TypeTree from {TYPE_TREE_BUNDLE}.')
    return matches[0].serialized_type.node

def scan_paths() -> list[Path]:
    paths = [path for path in SOURCE_ASSETS_ROOT.glob('*.assets') if path.is_file()]
    if LOOSE_FONT_RESOURCE_PATH.is_file():
        paths.append(LOOSE_FONT_RESOURCE_PATH)
    extraction_report = json.loads(FONT_BUNDLE_EXTRACTION_PATH.read_text('utf-8'))
    if int(extraction_report.get('bundle_count', 0)) != 32 or not extraction_report.get('all_target_files_verified'):
        raise ValueError('Verified font-bundle source list is incomplete.')
    for entry in extraction_report.get('bundles', []):
        local_path = Path(entry['existing_local_path'])
        if not local_path.is_file():
            raise FileNotFoundError(f'Verified font-bearing bundle is missing: {local_path}.')
        paths.append(local_path)
    return sorted(set(paths))

def load_target_corpus() -> tuple[set[int], set[int], dict[str, int]]:
    sys.path.insert(0, str(WORK_ROOT / 'scripts'))
    import plan_story_field_translations as planner
    plan, story_report = planner.build_plan()
    texts = [change.translation_target for change in plan]
    source_texts = []
    for change in plan:
        source_texts.extend((value for value in (change.source_literal, change.translation_source) if isinstance(value, str)))
    provenance = {'story_fields': len(plan), 'story_target_codepoints': len(set(''.join(texts))), 'nameplate_entries': 0, 'native_prompt_entries': 0, 'ui_translation_ledger_fields': 0, 'ui_translation_ledger_codepoint_sources': 0, 'translation_database_scope': "Only translations selected for this game's visible fields are included; unrelated SQLite translations are excluded."}
    nameplates = json.loads(NAMEPLATE_PATH.read_text('utf-8'))['translations']
    texts.extend((value for value in nameplates.values() if isinstance(value, str)))
    source_texts.extend((key for key in nameplates if isinstance(key, str)))
    provenance['nameplate_entries'] = len(nameplates)
    nonstory = json.loads(NONSTORY_PATH.read_text('utf-8'))
    prompts = nonstory['confirmed_visible']['native_system_prompts']['items']
    texts.extend((item['draft_zh'] for item in prompts if isinstance(item.get('draft_zh'), str)))
    provenance['native_prompt_entries'] = len(prompts)

    def walk(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in SUPPORTED_TARGET_KEYS and isinstance(child, str):
                    yield child
                else:
                    yield from walk(child)
        elif isinstance(value, list):
            for child in value:
                yield from walk(child)
    texts.extend(walk(nonstory))
    source_keys = {'source_ja', 'source_jp', 'source_literal', 'source_text', 'original_ja', 'japanese'}

    def collect_strings(value):
        if isinstance(value, dict):
            for child in value.values():
                yield from collect_strings(child)
        elif isinstance(value, list):
            for child in value:
                yield from collect_strings(child)
        elif isinstance(value, str):
            yield value

    def walk_sources(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in source_keys:
                    yield from collect_strings(child)
                else:
                    yield from walk_sources(child)
        elif isinstance(value, list):
            for child in value:
                yield from walk_sources(child)
    source_texts.extend(walk_sources(nonstory))
    ledger_target_texts = []
    for ledger_path in UI_LEDGER_PATHS:
        ledger = json.loads(ledger_path.read_text('utf-8'))
        translated_fields = list(walk(ledger))
        ledger_target_texts.extend(translated_fields)
        source_texts.extend(walk_sources(ledger))
        provenance['ui_translation_ledger_fields'] += len(translated_fields)
        for key in ('target_character_set', 'target_character_set_supplement'):
            characters = ledger.get(key)
            if isinstance(characters, str):
                ledger_target_texts.append(characters)
                provenance['ui_translation_ledger_codepoint_sources'] += len(set(characters))
        characters = ledger.get('scope', {}).get('target_character_set')
        if isinstance(characters, str):
            ledger_target_texts.append(characters)
            provenance['ui_translation_ledger_codepoint_sources'] += len(set(characters))
    texts.extend(ledger_target_texts)
    provenance['ui_translation_ledger_target_codepoints'] = len(set(''.join(ledger_target_texts)))
    renderable_categories = {'Cc', 'Cf', 'Cs', 'Cn', 'Zl', 'Zp'}
    target_codepoints = {ord(char) for text in texts for char in text if unicodedata.category(char) not in renderable_categories}
    source_codepoints = {ord(char) for text in source_texts for char in text if unicodedata.category(char) not in renderable_categories}
    provenance['all_target_text_count'] = len(texts)
    provenance['unique_target_codepoints'] = len(target_codepoints)
    provenance['unique_visible_source_codepoints'] = len(source_codepoints)
    provenance['nonrendering_target_codepoints_excluded'] = len({ord(char) for text in texts for char in text if unicodedata.category(char) in renderable_categories})
    provenance['plan_skipped_records'] = len(story_report.get('skipped_records', []))
    return (target_codepoints, source_codepoints, provenance)

def subset_font_file(source_info: dict, codepoints: set[int], destination: Path) -> dict:
    font = TTFont(str(source_info['path']), lazy=False)
    supported = font.getBestCmap() or {}
    missing = sorted((codepoint for codepoint in codepoints if codepoint not in supported))
    if missing:
        raise ValueError(f"{source_info['path'].name} lacks required glyphs: " + ', '.join((f'U+{codepoint:04X}' for codepoint in missing[:40])))
    options = font_subset.Options()
    options.layout_features = ['*']
    options.name_IDs = ['*']
    options.name_legacy = True
    options.name_languages = ['*']
    options.glyph_names = True
    options.notdef_glyph = True
    options.notdef_outline = True
    options.recommended_glyphs = True
    options.recalc_bounds = True
    options.recalc_timestamp = False
    subsetter = font_subset.Subsetter(options=options)
    subsetter.populate(unicodes=sorted(codepoints))
    subsetter.subset(font)
    destination.parent.mkdir(parents=True, exist_ok=True)
    font.save(destination)
    font.close()
    result = load_font_file(destination)
    result['source_path'] = str(source_info['path'])
    result['source_sha256'] = source_info['sha256']
    result['source_bytes'] = len(source_info['bytes'])
    result['subset_codepoint_count'] = len(codepoints)
    return result

def load_font_file(path: Path):
    font = TTFont(str(path), lazy=False)
    cmap = font.getBestCmap() or {}
    upm = int(font['head'].unitsPerEm)
    names = font['name']
    family = names.getDebugName(16) or names.getDebugName(1) or path.stem
    style = names.getDebugName(17) or names.getDebugName(2) or path.stem.split('-')[-1]
    return {'path': path, 'bytes': path.read_bytes(), 'font': font, 'cmap': cmap, 'units_per_em': upm, 'family': family, 'style': style, 'sha256': sha256_file(path)}

def find_material_gradient_scale(env, tree) -> tuple[float, dict]:
    material_ref = tree.get('m_Material', {})
    material_id = int(material_ref.get('m_PathID', 0))
    material_obj = next((obj for obj in env.objects if obj.type.name == 'Material' and obj.path_id == material_id), None)
    fields = {}
    if material_obj is not None:
        try:
            material = material_obj.read_typetree()
            properties = material.get('m_SavedProperties', {})
            fields = {str(key): value for key, value in properties.get('m_Floats', [])}
        except Exception:
            fields = {}
    gradient = float(fields.get('_GradientScale', tree.get('m_AtlasPadding', 5) + 1))
    return (max(1.0, gradient), {'path_id': material_id, 'name': material_obj.read_typetree().get('m_Name', '') if material_obj else '', 'values': {key: fields[key] for key in ('_FaceDilate', '_GradientScale', '_OutlineSoftness', '_OutlineWidth', '_ScaleRatioA', '_WeightBold', '_WeightNormal') if key in fields}})

def source_metric_maps(tree: dict) -> tuple[set[int], dict[int, float]]:
    glyph_by_index = {int(glyph['m_Index']): glyph for glyph in tree.get('m_GlyphTable', [])}
    codepoints = set()
    advances = {}
    for character in tree.get('m_CharacterTable', []):
        codepoint = int(character['m_Unicode'])
        glyph_index = int(character['m_GlyphIndex'])
        codepoints.add(codepoint)
        glyph = glyph_by_index.get(glyph_index)
        if glyph is not None:
            advances[codepoint] = float(glyph.get('m_Metrics', {}).get('m_HorizontalAdvance', 0.0))
    return (codepoints, advances)

def selection_for_face(face_record: dict) -> tuple[str, float]:
    effect = str(face_record.get('selection_effect', '')).lower()
    selected = str(face_record.get('selected_weight', 'Regular'))
    weight = 'Medium' if selected.startswith('Medium') else 'Regular'
    if '1px solid' in effect:
        return (weight, 1.0)
    match = re.search('([0-9.]+)px', effect)
    if match and 'equivalent smooth' in effect:
        return (weight, float(match.group(1)))
    return (weight, 0.0)

class SkylinePacker:

    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height
        self.nodes = [(0, 0, width)]

    def _fit(self, start: int, rect_width: int, rect_height: int):
        x = self.nodes[start][0]
        if x + rect_width > self.width:
            return None
        width_left = rect_width
        y = self.nodes[start][1]
        index = start
        while width_left > 0:
            if index >= len(self.nodes):
                return None
            node_x, node_y, node_width = self.nodes[index]
            y = max(y, node_y)
            if y + rect_height > self.height:
                return None
            width_left -= node_width
            index += 1
        return y

    def _add_level(self, index: int, x: int, y: int, rect_width: int, rect_height: int):
        self.nodes.insert(index, (x, y + rect_height, rect_width))
        current = index + 1
        while current < len(self.nodes):
            previous_x, previous_y, previous_width = self.nodes[current - 1]
            node_x, node_y, node_width = self.nodes[current]
            overlap = previous_x + previous_width - node_x
            if overlap <= 0:
                break
            node_x += overlap
            node_width -= overlap
            if node_width <= 0:
                self.nodes.pop(current)
            else:
                self.nodes[current] = (node_x, node_y, node_width)
                break
        current = 0
        while current < len(self.nodes) - 1:
            if self.nodes[current][1] == self.nodes[current + 1][1]:
                merged = (self.nodes[current][0], self.nodes[current][1], self.nodes[current][2] + self.nodes[current + 1][2])
                self.nodes[current] = merged
                self.nodes.pop(current + 1)
            else:
                current += 1

    def pack(self, sizes: list[tuple[int, int]]) -> list[tuple[int, int]] | None:
        positions: list[tuple[int, int] | None] = [None] * len(sizes)
        order = sorted(range(len(sizes)), key=lambda index: (max(sizes[index][0], sizes[index][1]), sizes[index][0] * sizes[index][1], sizes[index][1]), reverse=True)
        for item_index in order:
            rect_width, rect_height = sizes[item_index]
            best = None
            for node_index, (x, _, _) in enumerate(self.nodes):
                y = self._fit(node_index, rect_width, rect_height)
                if y is None:
                    continue
                score = (y + rect_height, x, y, node_index)
                if best is None or score < best:
                    best = score
            if best is None:
                return None
            _, x, y, node_index = best
            self._add_level(node_index, x, y, rect_width, rect_height)
            positions[item_index] = (x, y)
        return [position for position in positions if position is not None]

def render_glyph_sdf(font: ImageFont.FreeTypeFont, char: str, point_size: float, padding: int, gradient_scale: float, dilation: float) -> tuple[Image.Image | None, dict, tuple[int, int]]:
    mask, offset = font.getmask2(char, mode='L', anchor='ls')
    mask_size = (mask.size[0], mask.size[1])
    advance = float(font.getlength(char)) / SUPERSAMPLE
    if mask_size[0] == 0 or mask_size[1] == 0:
        return (None, {'m_Width': 0.0, 'm_Height': 0.0, 'm_HorizontalBearingX': 0.0, 'm_HorizontalBearingY': 0.0, 'm_HorizontalAdvance': advance}, (0, 0))
    cell_width = math.ceil(mask_size[0] / SUPERSAMPLE) + 2 * padding
    cell_height = math.ceil(mask_size[1] / SUPERSAMPLE) + 2 * padding
    canvas = np.zeros((cell_height * SUPERSAMPLE, cell_width * SUPERSAMPLE), dtype=np.uint8)
    glyph_mask = np.asarray(mask, dtype=np.uint8).reshape(mask_size[1], mask_size[0])
    origin_x = padding * SUPERSAMPLE
    origin_y = padding * SUPERSAMPLE
    canvas[origin_y:origin_y + mask_size[1], origin_x:origin_x + mask_size[0]] = glyph_mask
    inside = canvas >= 128
    inside_distance = ndimage.distance_transform_edt(inside)
    outside_distance = ndimage.distance_transform_edt(~inside)
    signed_distance = np.where(inside, inside_distance - 0.5, 0.5 - outside_distance)
    signed_distance = signed_distance / SUPERSAMPLE + dilation
    encoded = 128.0 + signed_distance * (127.0 / gradient_scale)
    encoded = np.clip(np.rint(encoded), 0, 255).astype(np.uint8)
    sdf = Image.fromarray(encoded, mode='L').resize((cell_width, cell_height), Image.Resampling.LANCZOS)
    metrics = {'m_Width': mask_size[0] / SUPERSAMPLE + 2.0 * dilation, 'm_Height': mask_size[1] / SUPERSAMPLE + 2.0 * dilation, 'm_HorizontalBearingX': float(offset[0]) / SUPERSAMPLE - dilation, 'm_HorizontalBearingY': -float(offset[1]) / SUPERSAMPLE + dilation, 'm_HorizontalAdvance': advance}
    return (sdf, metrics, (cell_width, cell_height))

def build_face_atlas(face_record: dict, source_codepoints: set[int], source_advances: dict[int, float], target_codepoints: set[int], font_info: dict[str, dict], source_tree: dict, gradient_scale: float) -> tuple[dict, dict]:
    weight, dilation = selection_for_face(face_record)
    target_font_info = font_info[weight]
    cmap = target_font_info['cmap']
    target_missing = sorted((codepoint for codepoint in target_codepoints if codepoint not in cmap))
    if target_missing:
        raise ValueError(f"{face_record['asset_name']} target font lacks translated codepoints: " + ', '.join((f'U+{codepoint:04X}' for codepoint in target_missing[:40])))
    missing_source = sorted((codepoint for codepoint in source_codepoints if codepoint not in cmap))
    if missing_source:
        raise ValueError(f"{face_record['asset_name']} selected font lacks source codepoints: " + ', '.join((f'U+{codepoint:04X}' for codepoint in missing_source[:80])))
    render_codepoints = sorted((codepoint for codepoint in source_codepoints | target_codepoints if codepoint in cmap and codepoint not in (0, 9, 10, 13)))
    point_size = float(source_tree['m_FaceInfo']['m_PointSize'])
    padding = max(1, int(source_tree.get('m_AtlasPadding', 5)))
    render_font = ImageFont.truetype(str(target_font_info['path']), max(1, round(point_size * SUPERSAMPLE)), layout_engine=ImageFont.Layout.BASIC)
    glyph_data = []
    for codepoint in render_codepoints:
        char = chr(codepoint)
        sdf, metrics, cell_size = render_glyph_sdf(render_font, char, point_size, padding, gradient_scale, dilation)
        if codepoint in source_advances:
            metrics['m_HorizontalAdvance'] = source_advances[codepoint]
        metrics['m_HorizontalAdvance'] *= GLYPH_ADVANCE_MULTIPLIER
        glyph_data.append({'codepoint': codepoint, 'sdf': sdf, 'metrics': metrics, 'cell_size': cell_size})
    nonempty = [entry for entry in glyph_data if entry['sdf'] is not None]
    sizes = [entry['cell_size'] for entry in nonempty]
    packed_area = sum((width * height for width, height in sizes))
    minimum_area = math.ceil(packed_area * 1.15)
    atlas_sides = (256, 512, 1024, 2048, 4096, 8192, 16384)
    largest_glyph_width = max((width for width, _ in sizes))
    largest_glyph_height = max((height for _, height in sizes))
    trial_sizes = sorted(((width, height) for width in atlas_sides for height in atlas_sides if width >= largest_glyph_width and height >= largest_glyph_height and (width * height >= minimum_area)), key=lambda size: (size[0] * size[1], max(size), size[0], size[1]))
    packed = None
    atlas_dimensions = None
    for width, height in trial_sizes:
        candidate = SkylinePacker(width, height).pack(sizes)
        if candidate is not None:
            packed = candidate
            atlas_dimensions = (width, height)
            break
    if packed is None or atlas_dimensions is None:
        raise RuntimeError(f"Could not fit {len(nonempty)} glyphs for {face_record['asset_name']} within a 16384x16384 atlas.")
    atlas_width, atlas_height = atlas_dimensions
    atlas = Image.new('L', atlas_dimensions, 0)
    table_template = copy.deepcopy(source_tree['m_CharacterTable'][0]) if source_tree.get('m_CharacterTable') else {'m_ElementType': 1, 'm_Unicode': 0, 'm_GlyphIndex': 0, 'm_Scale': 1.0}
    glyph_template = copy.deepcopy(source_tree['m_GlyphTable'][0]) if source_tree.get('m_GlyphTable') else {'m_Index': 1, 'm_Metrics': {}, 'm_GlyphRect': {}, 'm_Scale': 1.0, 'm_AtlasIndex': 0, 'm_ClassDefinitionType': 0}
    used_rect_template = copy.deepcopy(source_tree['m_UsedGlyphRects'][0]) if source_tree.get('m_UsedGlyphRects') else {'m_X': 0, 'm_Y': 0, 'm_Width': 0, 'm_Height': 0}
    placements = {entry['codepoint']: position for entry, position in zip(nonempty, packed)}
    character_table = []
    glyph_table = []
    used_rects = []
    for glyph_index, entry in enumerate(glyph_data, start=1):
        codepoint = entry['codepoint']
        sdf = entry['sdf']
        metrics = entry['metrics']
        if sdf is None:
            glyph_rect = {'m_X': 0, 'm_Y': 0, 'm_Width': 0, 'm_Height': 0}
        else:
            left, top = placements[codepoint]
            atlas.paste(sdf, (left, top))
            glyph_rect = {'m_X': int(left), 'm_Y': int(atlas_height - top - sdf.height), 'm_Width': int(sdf.width), 'm_Height': int(sdf.height)}
            used_rect = copy.deepcopy(used_rect_template)
            used_rect.update(glyph_rect)
            used_rects.append(used_rect)
        glyph = copy.deepcopy(glyph_template)
        glyph['m_Index'] = glyph_index
        glyph['m_Metrics'] = metrics
        glyph['m_GlyphRect'] = glyph_rect
        glyph['m_Scale'] = 1.0
        glyph['m_AtlasIndex'] = 0
        glyph['m_ClassDefinitionType'] = 0
        glyph_table.append(glyph)
        character = copy.deepcopy(table_template)
        character['m_Unicode'] = codepoint
        character['m_GlyphIndex'] = glyph_index
        character['m_Scale'] = 1.0
        character_table.append(character)
    report = {'asset_name': face_record['asset_name'], 'selected_weight': weight, 'dilation_px': dilation, 'source_style': face_record['style'], 'source_point_size': point_size, 'source_units_per_em': source_tree['m_FaceInfo'].get('m_UnitsPerEM'), 'target_font_units_per_em': target_font_info['units_per_em'], 'gradient_scale': gradient_scale, 'atlas_padding': padding, 'source_character_count': len(source_codepoints), 'target_character_count': len(target_codepoints), 'final_character_count': len(character_table), 'final_glyph_count': len(glyph_table), 'missing_source_codepoints': missing_source, 'atlas_dimensions': [atlas_width, atlas_height], 'packed_glyph_count': len(nonempty), 'zero_ink_glyph_count': len(glyph_data) - len(nonempty), 'atlas_alpha_sha256': sha256_bytes(atlas.tobytes())}
    atlas_stream = io.BytesIO()
    atlas.save(atlas_stream, format='PNG', optimize=True)
    generated = {'atlas_png': atlas_stream.getvalue(), 'character_table': character_table, 'glyph_table': glyph_table, 'used_glyph_rects': used_rects, 'dimensions': atlas_dimensions, 'report': report}
    return (generated, report)

def collect_source_inventory(font_tree_node, source_paths: list[Path] | None=None) -> tuple[list[Path], dict, dict, dict]:
    face_audit = json.loads(FONT_AUDIT_PATH.read_text('utf-8'))
    face_records = {entry['asset_name']: entry for entry in face_audit['tmp_faces']}
    preview_references = {}
    for name, record in face_records.items():
        instances = record.get('instances', [])
        if not instances:
            raise ValueError(f'Font preview audit has no source instance: {name}.')
        preview_instance = instances[0]
        key = (Path(preview_instance['file']).resolve(), int(preview_instance['path_id']))
        if key in preview_references:
            raise ValueError(f'Duplicate preview source reference: {key}.')
        preview_references[key] = {'face_name': name, 'preview_path': record['preview'], 'sample': record['sample'], 'expected_atlas_sha256': record['atlas_sha256'], 'record': record}
    dfhsg9_preview = json.loads((WORK_ROOT / 'reports' / 'dfhsg9_native_cell_preview_2026-11-30' / 'preview_audit.json').read_text('utf-8'))
    dfhsg9_key = (Path(dfhsg9_preview['source_path']).resolve(), int(dfhsg9_preview['source_path_id']))
    preview_references[dfhsg9_key] = {'face_name': 'DFHSG9 SDF_advNameplate', 'preview_path': dfhsg9_preview['preview'], 'sample': dfhsg9_preview['sample'], 'expected_atlas_sha256': dfhsg9_preview['source_atlas_sha256'], 'expected_source_signatures': dfhsg9_preview['source_signatures'], 'record': dfhsg9_preview}
    face_records['DFHSG9 SDF_advNameplate'] = {'asset_name': 'DFHSG9 SDF_advNameplate', 'family': 'DFHSGothic-W9', 'style': 'Regular', 'point_size': 40.0, 'selected_weight': 'Medium 500', 'selection_effect': '1px solid dilation', 'sample': '的不用我中文日志心人', 'weight_reason': 'DFHSGothic-W9 has heavy source-cell ink despite its Regular style field; the selected Medium 500 plus 1px baked expansion best matches the measured source ink coverage.'}
    source_paths = scan_paths() if source_paths is None else source_paths
    file_hashes = {}
    face_instances = defaultdict(list)
    face_sources = {}
    face_signature_variants = defaultdict(set)
    font_objects = []
    scan_errors = []
    validated_preview_references = {}
    for path in source_paths:
        try:
            env = UnityPy.load(str(path))
            file_hashes[str(path)] = sha256_file(path)
            for obj in env.objects:
                if obj.type.name == 'Font':
                    tree = obj.read_typetree()
                    font_objects.append({'path': path, 'path_id': int(obj.path_id), 'name': str(tree.get('m_Name', '')), 'font_names': list(tree.get('m_FontNames', [])), 'source_sha256': sha256_bytes(bytes(tree.get('m_FontData', [])))})
                elif obj.type.name == 'MonoBehaviour' and getattr(obj.serialized_type, 'script_id', None) == SDF_TYPE_GUID:
                    tree = obj.read_typetree(nodes=font_tree_node)
                    if not {'m_CharacterTable', 'm_GlyphTable', 'm_FaceInfo', 'm_AtlasTextures'}.issubset(tree):
                        continue
                    name = str(tree.get('m_Name', ''))
                    preview_reference = preview_references.get((path.resolve(), int(obj.path_id)))
                    if preview_reference is not None:
                        if preview_reference['face_name'] != name:
                            raise ValueError(f'Preview source face name mismatch at {path}:{obj.path_id}.')
                        preview_signatures = preview_source_signatures(obj.assets_file, tree)
                        if preview_signatures['atlas_sha256'] != preview_reference['expected_atlas_sha256']:
                            raise ValueError(f'Preview atlas source changed for {name}.')
                        expected_signatures = preview_reference.get('expected_source_signatures')
                        if expected_signatures and preview_signatures['source_signatures'] != expected_signatures:
                            raise ValueError(f'Preview source table signature changed for {name}.')
                        source_codepoints = {int(item['m_Unicode']) for item in tree['m_CharacterTable']}
                        if any((ord(char) not in source_codepoints for char in preview_reference['sample'])):
                            raise ValueError(f'Preview sample no longer maps to source glyphs: {name}.')
                        validated_preview_references[name] = {'preview': preview_reference['preview_path'], 'source_path': str(path), 'path_id': int(obj.path_id), 'sample': preview_reference['sample'], 'source_atlas_sha256': preview_signatures['atlas_sha256'], 'source_signatures': preview_signatures['source_signatures'], 'preview_glyph_sha256': preview_signatures['preview_glyph_sha256']}
                    record = face_records.get(name)
                    if record is None and name != 'LiberationSans SDF - Fallback':
                        raise ValueError(f'Unrecognized TMP FontAsset {name!r} in {path.name}.')
                    codepoints, advances = source_metric_maps(tree)
                    face_info = tree.get('m_FaceInfo', {})
                    source_signatures = {'face_info_sha256': canonical_json_sha256(face_info), 'character_table_sha256': canonical_json_sha256(tree.get('m_CharacterTable', [])), 'glyph_table_sha256': canonical_json_sha256(tree.get('m_GlyphTable', [])), 'face_tables_sha256': canonical_json_sha256({'face_info': face_info, 'character_table': tree.get('m_CharacterTable', []), 'glyph_table': tree.get('m_GlyphTable', []), 'atlas_width': tree.get('m_AtlasWidth'), 'atlas_height': tree.get('m_AtlasHeight'), 'atlas_padding': tree.get('m_AtlasPadding')})}
                    face_signature_variants[name].add(source_signatures['face_tables_sha256'])
                    instance = {'path': path, 'assets_file_name': object_payload_key(obj)[0], 'path_id': int(obj.path_id), 'name': name, 'codepoints': codepoints, 'advances': advances, 'fallback': not codepoints, 'units_per_em': face_info.get('m_UnitsPerEM'), 'source_signatures': source_signatures, 'atlas_refs': [{'file_id': int(pointer.get('m_FileID', 0)), 'path_id': int(pointer.get('m_PathID', 0))} for pointer in tree.get('m_AtlasTextures', [])], 'atlas_texture_index': int(tree.get('m_AtlasTextureIndex', 0)), 'material_ref': {'file_id': int(tree.get('m_Material', {}).get('m_FileID', 0)), 'path_id': int(tree.get('m_Material', {}).get('m_PathID', 0))}, 'external_names': [str(external.name) for external in getattr(obj.assets_file, 'externals', [])]}
                    if record is not None:
                        face_instances[name].append(instance)
                        if name not in face_sources:
                            face_sources[name] = {'codepoints': set(codepoints), 'advances': dict(advances)}
                        else:
                            previous = face_sources[name]
                            if previous['codepoints'] != codepoints:
                                face_sources[name]['codepoints'] |= codepoints
                            for codepoint, advance in advances.items():
                                face_sources[name]['advances'].setdefault(codepoint, advance)
                    else:
                        face_instances[name].append(instance)
        except Exception as exc:
            scan_errors.append({'file': str(path), 'error': str(exc)})
    if scan_errors:
        raise RuntimeError(f'Source scan errors: {scan_errors[:3]}.')
    expected_instances = int(face_audit['source_scan']['tmp_font_instances'])
    expected_fonts = int(face_audit['source_scan']['unity_dynamic_font_objects'])
    observed_instances = sum((len(entries) for entries in face_instances.values()))
    if observed_instances < expected_instances:
        raise ValueError(f'Previewed at least {expected_instances} TMP FontAssets, found only {observed_instances}.')
    missing_preview_refs = set(face_records) - {'LiberationSans SDF - Fallback'} - set(validated_preview_references)
    if missing_preview_refs:
        raise ValueError(f'TMP faces are missing a source-bound preview or immutable signature: {sorted(missing_preview_refs)}.')
    if len(font_objects) < expected_fonts:
        raise ValueError(f'Previewed at least {expected_fonts} Unity Font objects, found only {len(font_objects)}.')
    if set(face_records) - set(face_instances):
        raise ValueError(f'Missing TMP faces: {sorted(set(face_records) - set(face_instances))}.')
    return (source_paths, file_hashes, face_audit, {'face_records': face_records, 'face_instances': face_instances, 'face_sources': face_sources, 'face_signature_variants': {name: sorted(hashes) for name, hashes in face_signature_variants.items()}, 'font_objects': font_objects, 'validated_preview_references': validated_preview_references, 'scan_errors': scan_errors})

def map_romfs_paths(unpack_summary: dict) -> dict[str, str]:
    mapping = {}
    for entry in unpack_summary.get('source_assets', []):
        relpath = entry['path']
        mapping[relpath.replace('\\', '/')] = relpath.replace('\\', '/')
    for entry in unpack_summary.get('addressable_bundles', []):
        key = entry.get('path') or entry.get('file')
        romfs_path = entry.get('romfs_path')
        if key and romfs_path:
            mapping[str(key).replace('\\', '/')] = str(romfs_path).replace('\\', '/')
    for entry in unpack_summary.get('asset_bundles', []):
        key = entry.get('path') or entry.get('file')
        romfs_path = entry.get('romfs_path')
        if key and romfs_path:
            mapping[str(key).replace('\\', '/')] = str(romfs_path).replace('\\', '/')
    for entry in unpack_summary.get('script_bundles', []):
        if entry.get('path') and entry.get('romfs_path'):
            mapping[str(entry['path']).replace('\\', '/')] = str(entry['romfs_path']).replace('\\', '/')
    return mapping

def update_font_object(font_obj, target_font_info):
    tree = font_obj.read_typetree()
    tree['m_FontData'] = list(target_font_info['bytes'])
    tree['m_FontNames'] = [target_font_info['family']]
    font_obj.save_typetree(tree)
    return {'name': tree.get('m_Name', ''), 'assets_file_name': object_payload_key(font_obj)[0], 'path_id': int(font_obj.path_id), 'target_family': target_font_info['family'], 'target_style': target_font_info['style'], 'target_font_sha256': target_font_info['sha256'], 'font_data_bytes': len(target_font_info['bytes'])}

def change_font_asset_tree(obj, tree: dict, generated: dict | None, target_font_info: dict, is_empty_fallback: bool, type_tree_node=None):
    face = tree['m_FaceInfo']
    old_point_size = float(face['m_PointSize'])
    old_scale = float(face['m_Scale'])
    if old_scale <= 0:
        raise ValueError(f"Invalid TMP face scale for {tree.get('m_Name')}.")
    face['m_FamilyName'] = target_font_info['family']
    face['m_Scale'] = old_scale * FONT_SCALE_MULTIPLIER
    if generated is None:
        face['m_StyleName'] = 'Regular'
    else:
        face['m_StyleName'] = generated['report']['selected_weight']
        tree['m_CharacterTable'] = generated['character_table']
        tree['m_GlyphTable'] = generated['glyph_table']
        tree['m_UsedGlyphRects'] = generated['used_glyph_rects']
        tree['m_FreeGlyphRects'] = []
        tree['m_AtlasWidth'], tree['m_AtlasHeight'] = generated['dimensions']
        tree['m_AtlasPopulationMode'] = 0
        tree['m_AtlasTextureIndex'] = 0
    if is_empty_fallback:
        tree['m_AtlasPopulationMode'] = 1
    if float(face['m_PointSize']) != old_point_size:
        raise ValueError(f"TMP point size changed for {tree.get('m_Name')}.")
    obj.save_typetree(tree, nodes=type_tree_node)

def save_container(env, path: Path) -> bytes:
    container = next(iter(env.files.values()))
    if path.suffix.lower() == '.bundle':
        return container.save(packer='original')
    return container.save()

def object_payload_key(obj) -> tuple[str, int, str]:
    assets_file_name = str(getattr(obj.assets_file, 'name', ''))
    if not assets_file_name:
        raise ValueError(f'Serialized object {obj.path_id} has no assets file name.')
    return (assets_file_name, int(obj.path_id), obj.type.name)

def collect_object_payloads(env) -> dict[tuple[str, int, str], bytes]:
    return {object_payload_key(obj): bytes(obj.data) if obj.data is not None else obj.get_raw_data() for obj in env.objects}

def addressable_map(summary: dict, romfs_inventory: list[dict]) -> dict[str, str]:
    result = {}
    for section_name in ('addressable_bundles', 'asset_bundles', 'script_bundles'):
        for entry in summary.get(section_name, []):
            name = entry.get('path') or entry.get('file')
            romfs_path = entry.get('romfs_path')
            if name and romfs_path:
                result[Path(str(name).replace('\\', '/')).name] = str(romfs_path).replace('\\', '/')
    inventory_paths = defaultdict(set)
    for entry in romfs_inventory:
        romfs_path = str(entry.get('path', '')).replace('\\', '/')
        name = Path(romfs_path).name
        if name.endswith('.bundle'):
            inventory_paths[name].add(romfs_path)
    for name in set(inventory_paths) | set(result):
        paths = inventory_paths.get(name, set())
        if len(paths) > 1:
            raise ValueError(f'Ambiguous same-name bundle RomFS paths for {name}: {sorted(paths)}.')
        if paths:
            indexed_path = next(iter(paths))
            mapped_path = result.get(name)
            if mapped_path and mapped_path != indexed_path:
                raise ValueError(f'Catalog and RomFS bundle path conflict for {name}: {mapped_path} != {indexed_path}.')
            result[name] = indexed_path
        elif name not in result:
            raise ValueError(f'Bundle {name} has no exact RomFS path.')
    return result

def verified_bundle_source_map(source_paths: list[Path], bundle_romfs: dict[str, str]) -> dict[Path, str]:
    extraction_report = json.loads(FONT_BUNDLE_EXTRACTION_PATH.read_text('utf-8'))
    if not extraction_report.get('all_target_files_verified'):
        raise ValueError('Font-bearing bundle extraction was not fully verified.')
    if int(extraction_report.get('bundle_count', 0)) != 32 or int(extraction_report.get('catalog_entry_count', 0)) != 32 or int(extraction_report.get('catalog_verified_bundle_count', 0)) != 32 or (int(extraction_report.get('catalog_mismatch_bundle_count', 0)) != 0) or (int(extraction_report.get('unlisted_overlay_bundle_count', -1)) != 0):
        raise ValueError('Font bundle catalog coverage is incomplete or mismatched.')
    extracted_by_local_path = {}
    extracted_by_romfs_path = {}
    for entry in extraction_report.get('bundles', []):
        romfs_path = str(entry['romfs_path']).replace('\\', '/')
        local_path = Path(entry['existing_local_path']).resolve()
        if entry.get('extraction_status') not in {'already_verified', 'extracted_ivfc_verified'}:
            raise ValueError(f'Unverified font bundle extraction: {romfs_path}.')
        if entry.get('catalog_status') != 'catalog_entry_verified':
            raise ValueError(f'Unverified font bundle catalog entry: {romfs_path}.')
        if not entry.get('catalog_size_matches_file'):
            raise ValueError(f'Font bundle catalog size mismatch: {romfs_path}.')
        if not entry.get('catalog_crc_matches_decompressed_block_stream'):
            raise ValueError(f'Font bundle catalog CRC mismatch: {romfs_path}.')
        if not local_path.is_file():
            raise FileNotFoundError(f'Verified font bundle is missing: {local_path}.')
        if sha256_file(local_path) != entry['sha256']:
            raise ValueError(f'Verified bundle hash mismatch: {local_path}.')
        if local_path in extracted_by_local_path:
            raise ValueError(f'Duplicate local extraction path: {local_path}.')
        extracted_by_local_path[local_path] = romfs_path
        extracted_by_romfs_path[romfs_path] = local_path
        if bundle_romfs.get(local_path.name) != romfs_path:
            raise ValueError(f'Bundle name does not resolve to its exact RomFS path: {local_path.name} -> {bundle_romfs.get(local_path.name)!r}, expected {romfs_path!r}.')
    if len(extracted_by_romfs_path) != int(extraction_report['bundle_count']):
        raise ValueError('Font-bearing bundle extraction paths are not unique.')
    extracted_local_paths = set(extracted_by_local_path)
    for path in source_paths:
        if path.suffix.lower() != '.bundle':
            continue
        resolved_path = path.resolve()
        if path.parent.resolve() == (SOURCE_ROOT / 'verified_font_bundles').resolve():
            if resolved_path not in extracted_by_local_path:
                raise ValueError(f'Unregistered font-bearing bundle source: {path}.')
            continue
        romfs_path = bundle_romfs.get(path.name)
        if not romfs_path:
            raise ValueError(f'No exact RomFS mapping for scanned bundle {path}.')
        if Path(romfs_path).name != path.name:
            raise ValueError(f'Bundle name mismatch for {path}: mapped to {romfs_path}.')
    font_bundle_folder_paths = {path.resolve() for path in (SOURCE_ROOT / 'verified_font_bundles').glob('*.bundle')}
    manifest_font_bundle_paths = {local_path for local_path in extracted_local_paths if local_path.parent == (SOURCE_ROOT / 'verified_font_bundles').resolve()}
    if font_bundle_folder_paths != manifest_font_bundle_paths:
        raise ValueError('The verified-font-bundles folder does not exactly match the extraction manifest.')
    return {path.resolve(): romfs_path for path, romfs_path in extracted_by_local_path.items()} | {path.resolve(): bundle_romfs[path.name] for path in source_paths if path.suffix.lower() == '.bundle' and path.resolve() not in extracted_by_local_path}

def assert_full_font_inventory(source_paths: list[Path], face_instances: dict, font_objects: list[dict], bundle_romfs: dict[str, str], bundle_source_romfs: dict[Path, str], source_asset_paths: set[str]) -> dict:
    if not FULL_FONT_INVENTORY_PATH.is_file():
        raise FileNotFoundError(f'Full ROMFS font scan is required before building: {FULL_FONT_INVENTORY_PATH}')
    full_inventory = json.loads(FULL_FONT_INVENTORY_PATH.read_text('utf-8'))
    if full_inventory.get('bundle_files_scanned') != full_inventory.get('bundle_files_expected'):
        raise ValueError('Full ROMFS bundle font scan is incomplete.')
    if full_inventory.get('source_asset_files_scanned') != full_inventory.get('source_asset_files_expected'):
        raise ValueError('Full source asset font scan is incomplete.')
    if full_inventory.get('errors'):
        raise ValueError(f"Full ROMFS font scan contains parse/type-tree errors: {full_inventory['errors'][:5]}.")
    if full_inventory.get('unresolved_or_ambiguous_refs'):
        raise ValueError(f"Full ROMFS font scan contains unresolved external pointers: {full_inventory['unresolved_or_ambiguous_refs'][:5]}.")

    def romfs_path_for(path: Path) -> str:
        if path.suffix.lower() == '.bundle':
            mapped = bundle_source_romfs.get(path.resolve())
            if not mapped:
                raise ValueError(f'Missing RomFS mapping for {path.name}.')
            return mapped
        relative_path = 'Data/' + path.relative_to(SOURCE_ASSETS_ROOT).as_posix()
        if relative_path not in source_asset_paths:
            raise ValueError(f'Missing source asset mapping for {relative_path}.')
        return relative_path
    full_tmp_keys = {(entry['path'], int(entry['path_id']), entry['name']) for entry in full_inventory.get('tmp_font_asset_instances_list', [])}
    local_tmp_keys = {(romfs_path_for(instance['path']), int(instance['path_id']), name) for name, instances in face_instances.items() for instance in instances}
    if full_tmp_keys != local_tmp_keys:
        raise ValueError(f'Extracted TMP font inventory does not exactly match the full ROMFS scan. Missing={sorted(full_tmp_keys - local_tmp_keys)[:20]}, extra={sorted(local_tmp_keys - full_tmp_keys)[:20]}.')
    full_font_keys = {(entry['path'], int(entry['path_id']), entry['name'], entry['font_data_sha256']) for entry in full_inventory.get('unity_font_objects_list', [])}
    local_font_keys = {(romfs_path_for(entry['path']), int(entry['path_id']), entry['name'], entry['source_sha256']) for entry in font_objects}
    if full_font_keys != local_font_keys:
        raise ValueError(f'Extracted Unity Font inventory does not exactly match the full ROMFS scan. Missing={sorted(full_font_keys - local_font_keys)[:20]}, extra={sorted(local_font_keys - full_font_keys)[:20]}.')
    local_files = {path.resolve() for path in source_paths}
    expected_local_files = {path.resolve() for path in source_paths if path.suffix.lower() == '.bundle' or path.suffix.lower() == '.assets' or path.resolve() == LOOSE_FONT_RESOURCE_PATH.resolve()}
    if local_files != expected_local_files:
        raise ValueError('Unexpected non-bundle font scan input.')
    return full_inventory

def serialized_file_owner_index(source_paths: list[Path]) -> dict[str, list[Path]]:
    owners = defaultdict(set)
    for path in source_paths:
        env = UnityPy.load(str(path))
        for obj in env.objects:
            name = str(getattr(obj.assets_file, 'name', ''))
            if name:
                owners[name].add(path)
    return {name: sorted(paths) for name, paths in owners.items()}

def resolve_pointer_owner(source_path: Path, serialized_file, file_id: int, owners: dict[str, list[Path]]) -> Path:
    if file_id == 0:
        return source_path
    external_index = file_id - 1
    if isinstance(serialized_file, (list, tuple)):
        external_names = list(serialized_file)
    else:
        external_names = [str(getattr(external, 'name', external)) for external in getattr(serialized_file, 'externals', [])]
    if external_index < 0 or external_index >= len(external_names):
        raise ValueError(f'Invalid external fileID {file_id} in {source_path.name}.')
    external_name = str(external_names[external_index])
    owner_paths = owners.get(external_name, [])
    if len(owner_paths) != 1:
        raise ValueError(f'External PPtr owner is unresolved for {source_path.name}: fileID={file_id}, CAB={external_name}, exact_owner_candidates={[str(path) for path in owner_paths]}.')
    return owner_paths[0]

def main():
    if OUTPUT_PARTIAL.exists() or OUTPUT_FINAL.exists():
        raise FileExistsError(f'Refusing to overwrite staged output: {OUTPUT_PARTIAL} or {OUTPUT_FINAL}.')
    for path in TARGET_FONT_FILES.values():
        if not path.is_file():
            raise FileNotFoundError(path)
    unpack_summary = json.loads(UNPACK_SUMMARY_PATH.read_text('utf-8'))
    default_resources_probe = json.loads((WORK_ROOT / 'reports' / 'unity_default_resources_font_static_probe_2026-11-30.json').read_text('utf-8'))
    source_asset_records = {str(entry['path']).replace('\\', '/'): entry for entry in unpack_summary.get('source_assets', [])}
    source_asset_records[LOOSE_FONT_RESOURCE_ROMFS_PATH] = {'path': LOOSE_FONT_RESOURCE_ROMFS_PATH, 'size': default_resources_probe['source_bytes'], 'sha256': default_resources_probe['source_sha256']}
    source_paths = scan_paths()
    for path in source_paths:
        if path.suffix.lower() == '.bundle':
            continue
        relative_path = 'Data/' + path.relative_to(SOURCE_ASSETS_ROOT).as_posix()
        source_record = source_asset_records.get(relative_path)
        if source_record is None:
            raise ValueError(f'Cached ROMFS font inventory references an unlisted asset: {relative_path}.')
        if path.stat().st_size != int(source_record['size']) or sha256_file(path) != source_record['sha256']:
            raise ValueError(f'Cached ROMFS font inventory source hash mismatch: {path}.')
    source_tree_node = read_tree_node()
    source_paths, source_hashes, face_audit, inventory = collect_source_inventory(source_tree_node, source_paths)
    target_codepoints, visible_source_codepoints, corpus_provenance = load_target_corpus()
    source_font_info = {weight: load_font_file(path) for weight, path in TARGET_FONT_FILES.items()}
    face_records = inventory['face_records']
    face_sources = inventory['face_sources']
    face_instances = inventory['face_instances']
    font_objects = inventory['font_objects']
    required_font_codepoints = target_codepoints | visible_source_codepoints
    corpus_provenance['required_font_codepoints'] = len(required_font_codepoints)
    subset_workspace = tempfile.TemporaryDirectory(prefix='sins-of-kaleido-font-subset-')
    subset_root = Path(subset_workspace.name)
    font_info = {weight: subset_font_file(source_info, required_font_codepoints, subset_root / f'LXGWWenKai-{weight}-subset.ttf') for weight, source_info in source_font_info.items()}
    signature_variants = {name: hashes for name, hashes in inventory['face_signature_variants'].items() if len(hashes) > 1}
    if signature_variants:
        raise ValueError(f'Same-name TMP faces differ in FaceInfo, CharacterTable, GlyphTable, or atlas dimensions; review separate source-cell previews before building: {signature_variants}.')
    for face_name, record in face_records.items():
        selected_weight, _ = selection_for_face(record)
        missing_target = sorted((codepoint for codepoint in target_codepoints if codepoint not in font_info[selected_weight]['cmap']))
        if missing_target:
            raise ValueError(f'{face_name} selected file lacks translated glyphs: ' + ', '.join((f'U+{codepoint:04X}' for codepoint in missing_target[:40])))
    source_asset_paths = {str(entry['path']).replace('\\', '/') for entry in unpack_summary.get('source_assets', [])}
    if LOOSE_FONT_RESOURCE_PATH.is_file():
        source_asset_paths.add(LOOSE_FONT_RESOURCE_ROMFS_PATH)
    romfs_inventory = json.loads(ROMFS_INVENTORY_PATH.read_text('utf-8'))
    bundle_romfs = addressable_map(unpack_summary, romfs_inventory)
    bundle_source_romfs = verified_bundle_source_map(source_paths, bundle_romfs)
    cab_owner_index = serialized_file_owner_index(source_paths)
    full_font_inventory = assert_full_font_inventory(source_paths, face_instances, font_objects, bundle_romfs, bundle_source_romfs, source_asset_paths)
    atlas_updates = defaultdict(dict)
    for face_name, instances in face_instances.items():
        for instance in instances:
            external_names = instance['external_names']
            for reference in instance['atlas_refs']:
                if reference['path_id'] == 0:
                    continue
                resolve_pointer_owner(instance['path'], external_names, reference['file_id'], cab_owner_index)
            material_reference = instance['material_ref']
            if material_reference['path_id'] != 0:
                instance['material_owner_path'] = resolve_pointer_owner(instance['path'], external_names, material_reference['file_id'], cab_owner_index)
            if instance['fallback']:
                continue
            atlas_index = instance['atlas_texture_index']
            atlas_references = instance['atlas_refs']
            if atlas_index < 0 or atlas_index >= len(atlas_references):
                raise ValueError(f"Missing active atlas for {face_name} in {instance['path']}.")
            atlas_reference = atlas_references[atlas_index]
            atlas_owner_path = resolve_pointer_owner(instance['path'], external_names, atlas_reference['file_id'], cab_owner_index)
            atlas_asset_file_name = instance['assets_file_name'] if atlas_reference['file_id'] == 0 else external_names[atlas_reference['file_id'] - 1]
            instance['atlas_owner_path'] = atlas_owner_path
            instance['atlas_asset_file_name'] = atlas_asset_file_name
            instance['atlas_path_id'] = atlas_reference['path_id']
            atlas_key = (atlas_asset_file_name, int(atlas_reference['path_id']))
            update = atlas_updates[atlas_owner_path].setdefault(atlas_key, {'face_name': face_name, 'instances': []})
            if update['face_name'] != face_name:
                raise ValueError(f"Atlas texture {atlas_reference['path_id']} in {atlas_owner_path} is shared by different face assets: {update['face_name']!r}, {face_name!r}.")
            update['instances'].append(instance)
    for font_object in font_objects:
        if font_object['path'].suffix.lower() == '.bundle':
            if font_object['path'].resolve() not in bundle_source_romfs:
                raise ValueError(f"Missing RomFS mapping for font bundle {font_object['path']}.")
        else:
            relpath = 'Data/' + font_object['path'].relative_to(SOURCE_ASSETS_ROOT).as_posix()
            if relpath not in source_asset_paths:
                raise ValueError(f"Missing source asset mapping for {font_object['path']}.")
    target_files = sorted({entry['path'] for entries in face_instances.values() for entry in entries} | {entry['path'] for entry in font_objects} | {entry['atlas_owner_path'] for entries in face_instances.values() for entry in entries if 'atlas_owner_path' in entry})
    output_by_file = {}
    file_records = []
    generated_faces = {}
    face_instance_records = []
    font_object_records = []
    for face_name in face_records:
        instances = face_instances.get(face_name, [])
        source_instance = next((instance for instance in instances if instance['codepoints']), None)
        if source_instance is None:
            raise ValueError(f'Missing source glyphs for TMP face {face_name!r}.')
        source_env = UnityPy.load(str(source_instance['path']))
        source_obj = next((obj for obj in source_env.objects if obj.type.name == 'MonoBehaviour' and int(obj.path_id) == source_instance['path_id']), None)
        if source_obj is None:
            raise ValueError(f"Could not reload TMP face {face_name!r} from {source_instance['path']}.")
        source_tree = source_obj.read_typetree(nodes=source_tree_node)
        material_owner_path = source_instance.get('material_owner_path', source_instance['path'])
        material_env = source_env if material_owner_path == source_instance['path'] else UnityPy.load(str(material_owner_path))
        gradient_scale, material = find_material_gradient_scale(material_env, source_tree)
        generated, _ = build_face_atlas(face_records[face_name], visible_source_codepoints, face_sources[face_name]['advances'], target_codepoints, font_info, source_tree, gradient_scale)
        generated['material'] = material
        generated_faces[face_name] = generated
    OUTPUT_PARTIAL.mkdir(parents=True, exist_ok=False)
    stage_romfs = OUTPUT_PARTIAL / 'romfs'
    stage_romfs.mkdir()
    for source_path in target_files:
        env = UnityPy.load(str(source_path))
        before_payloads = collect_object_payloads(env)
        changed_payload_keys = set()
        expected_monos = {}
        file_font_records = []
        file_face_records = []
        for obj in env.objects:
            if obj.type.name == 'Font':
                old_tree = obj.read_typetree()
                font_name = str(old_tree.get('m_Name', ''))
                target_font = font_info['Regular']
                result = update_font_object(obj, target_font)
                file_font_records.append(result)
                changed_payload_keys.add(object_payload_key(obj))
                continue
            if obj.type.name != 'MonoBehaviour' or getattr(obj.serialized_type, 'script_id', None) != SDF_TYPE_GUID:
                continue
            tree = obj.read_typetree(nodes=source_tree_node)
            face_name = str(tree.get('m_Name', ''))
            fallback = face_name == 'LiberationSans SDF - Fallback'
            if fallback:
                target_font = font_info['Regular']
                change_font_asset_tree(obj, tree, None, target_font, True, source_tree_node)
                expected_monos[object_payload_key(obj)] = {'tree': copy.deepcopy(tree), 'atlas_hash': None, 'atlas_path_id': 0, 'atlas_asset_file_name': '', 'atlas_owner_path': None, 'face_name': face_name, 'source_units_per_em': tree['m_FaceInfo'].get('m_UnitsPerEM'), 'target_font_units_per_em': target_font['units_per_em']}
                file_face_records.append({'asset_name': face_name, 'path_id': int(obj.path_id), 'dynamic_empty_fallback': True, 'target_family': target_font['family'], 'target_weight': 'Regular', 'source_units_per_em': tree['m_FaceInfo'].get('m_UnitsPerEM'), 'target_font_units_per_em': target_font['units_per_em'], 'units_per_em_preserved': True, 'source_font_path_id': int(tree.get('m_SourceFontFile', {}).get('m_PathID', 0)), 'character_count': 0})
                changed_payload_keys.add(object_payload_key(obj))
                continue
            if face_name not in face_records:
                raise ValueError(f'Unmapped TMP face {face_name!r} in {source_path}.')
            generated = generated_faces[face_name]
            selected_weight = generated['report']['selected_weight']
            target_font = font_info[selected_weight]
            instance = next((current for current in face_instances[face_name] if current['path'] == source_path and current['path_id'] == int(obj.path_id)), None)
            if instance is None:
                raise ValueError(f'Missing indexed TMP instance {face_name!r} at {source_path}:{obj.path_id}.')
            texture_path_id = int(instance['atlas_path_id'])
            texture_owner_path = instance['atlas_owner_path']
            change_font_asset_tree(obj, tree, generated, target_font, False, source_tree_node)
            expected_monos[object_payload_key(obj)] = {'tree': copy.deepcopy(tree), 'atlas_hash': generated['report']['atlas_alpha_sha256'], 'atlas_path_id': texture_path_id, 'atlas_asset_file_name': instance['atlas_asset_file_name'], 'atlas_owner_path': str(texture_owner_path), 'face_name': face_name, 'source_units_per_em': tree['m_FaceInfo'].get('m_UnitsPerEM'), 'target_font_units_per_em': target_font['units_per_em']}
            file_face_records.append({'asset_name': face_name, 'path_id': int(obj.path_id), 'atlas_path_id': texture_path_id, 'atlas_owner_path': str(texture_owner_path), 'target_family': target_font['family'], 'target_weight': selected_weight, 'dilation_px': generated['report']['dilation_px'], 'point_size': generated['report']['source_point_size'], 'source_units_per_em': instance['units_per_em'], 'target_font_units_per_em': target_font['units_per_em'], 'units_per_em_preserved': True, 'source_signatures': instance['source_signatures'], 'character_count': generated['report']['final_character_count'], 'glyph_count': generated['report']['final_glyph_count'], 'atlas_dimensions': generated['report']['atlas_dimensions'], 'atlas_alpha_sha256': generated['report']['atlas_alpha_sha256']})
            changed_payload_keys.add(object_payload_key(obj))
        expected_atlas_textures = {}
        streamed_texture_updates = {}
        streamed_texture_count = 0
        streamed_texture_bytes_appended = 0
        for atlas_key, update in atlas_updates.get(source_path, {}).items():
            atlas_asset_file_name, texture_path_id = atlas_key
            face_name = update['face_name']
            generated = generated_faces[face_name]
            texture_obj = next((candidate for candidate in env.objects if candidate.type.name == 'Texture2D' and str(candidate.assets_file.name) == atlas_asset_file_name and (int(candidate.path_id) == texture_path_id)), None)
            if texture_obj is None:
                raise ValueError(f'Could not resolve atlas {texture_path_id} for {face_name} in owner file {source_path.name}.')
            dimensions = generated['dimensions']
            atlas_image = Image.open(io.BytesIO(generated['atlas_png'])).convert('L')
            target_rgba = Image.new('RGBA', dimensions, (255, 255, 255, 255))
            target_rgba.putalpha(atlas_image)
            texture = texture_obj.read()
            stream_data = copy.deepcopy(texture.m_StreamData)
            image_bytes = None
            stream_metadata_changed = False
            if source_path.suffix.lower() == '.bundle' and stream_data:
                stream_path = str(stream_data.path or '')
                stream_offset = int(stream_data.offset or 0)
                stream_size = int(stream_data.size or 0)
                original_stream_size = stream_size
                original_stream_offset = stream_offset
                if stream_path and stream_size:
                    texture.set_image(target_rgba, target_format=int(texture.m_TextureFormat), mipmap_count=1)
                    image_bytes = bytes(texture.image_data)
                    stream_name = Path(stream_path.replace('\\', '/')).name
                    resource_reader = env.get_cab(stream_name)
                    if resource_reader is None:
                        raise ValueError(f'Missing streamed atlas resource {stream_name} for {source_path.name}:{texture_path_id}.')
                    resource_bytes = streamed_texture_updates.get(stream_name)
                    if resource_bytes is None:
                        resource_bytes = bytearray(resource_reader.bytes)
                        streamed_texture_updates[stream_name] = resource_bytes
                    stream_end = stream_offset + stream_size
                    if stream_offset < 0 or stream_end > len(resource_bytes):
                        raise ValueError(f'Streamed atlas range is out of bounds for {source_path.name}:{texture_path_id}.')
                    if len(image_bytes) <= stream_size:
                        resource_bytes[stream_offset:stream_offset + len(image_bytes)] = image_bytes
                        stream_data.size = len(image_bytes)
                    else:
                        new_offset = len(resource_bytes) + 15 & ~15
                        resource_bytes.extend(b'\x00' * (new_offset - len(resource_bytes)))
                        resource_bytes.extend(image_bytes)
                        stream_data.offset = new_offset
                        stream_data.size = len(image_bytes)
                        streamed_texture_bytes_appended += len(image_bytes)
                    texture.image_data = b''
                    texture.m_StreamData = stream_data
                    streamed_texture_count += 1
                    stream_metadata_changed = int(stream_data.size) != original_stream_size or int(stream_data.offset) != original_stream_offset
            else:
                stream_metadata_changed = False
            if image_bytes is None:
                texture.set_image(target_rgba, target_format=int(texture.m_TextureFormat), mipmap_count=1)
            texture.save()
            texture_key = object_payload_key(texture_obj)
            if image_bytes is None or stream_metadata_changed:
                changed_payload_keys.add(texture_key)
            expected_atlas_textures[texture_key] = generated['report']['atlas_alpha_sha256']
        if streamed_texture_updates:
            container = next(iter(env.files.values()))
            for stream_name, resource_bytes in streamed_texture_updates.items():
                resource_key = next((key for key in container.files if Path(str(key).replace('\\', '/')).name == stream_name), None)
                if resource_key is None:
                    raise ValueError(f'Streamed atlas file {stream_name} is absent from {source_path.name}.')
                resource_reader = container.files[resource_key]
                resource_writer = EndianBinaryWriter(bytes(resource_bytes), endian=resource_reader.endian)
                resource_writer.flags = resource_reader.flags
                container.files[resource_key] = resource_writer
        after_expected_keys = {key for key in before_payloads if key in changed_payload_keys}
        output_bytes = save_container(env, source_path)
        if not output_bytes:
            raise ValueError(f'Empty serialized output for {source_path}.')
        if source_path.suffix.lower() == '.bundle':
            romfs_path = bundle_source_romfs.get(source_path.resolve())
            if not romfs_path:
                raise ValueError(f'Missing RomFS mapping for {source_path}.')
        else:
            source_relpath = 'Data/' + source_path.relative_to(SOURCE_ASSETS_ROOT).as_posix()
            if source_relpath not in source_asset_paths:
                raise ValueError(f'Missing RomFS mapping for {source_relpath}.')
            romfs_path = source_relpath
        destination = stage_romfs.joinpath(*Path(romfs_path).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(output_bytes)
        output_by_file[str(source_path)] = {'destination': destination, 'bytes': output_bytes, 'expected_monos': expected_monos, 'expected_font_objects': file_font_records, 'expected_changed_keys': after_expected_keys, 'expected_atlas_textures': expected_atlas_textures, 'file_face_records': file_face_records}
        file_records.append({'source': str(source_path), 'romfs_path': romfs_path, 'source_sha256': source_hashes[str(source_path)], 'staged_sha256': sha256_bytes(output_bytes), 'source_bytes': source_path.stat().st_size, 'staged_bytes': len(output_bytes), 'changed_object_count': len(changed_payload_keys), 'streamed_atlas_payloads_updated': streamed_texture_count, 'streamed_atlas_bytes_appended': streamed_texture_bytes_appended, 'fonts_replaced': len(file_font_records), 'tmp_faces_replaced': len(file_face_records), 'objects': file_face_records})
        face_instance_records.extend([{'source': str(source_path), **entry} for entry in file_face_records])
        font_object_records.extend([{'source': str(source_path), **entry} for entry in file_font_records])
    readback_errors = []
    readback_counts = {'tmp_faces': 0, 'font_objects': 0, 'atlas_textures': 0}
    readback_envs = {}
    readback_objects = {}
    for source_path, output in output_by_file.items():
        env = UnityPy.load(str(output['destination']))
        readback_envs[source_path] = env
        readback_objects[source_path] = {object_payload_key(obj): obj for obj in env.objects}
    for source_path, output in output_by_file.items():
        env = readback_envs[source_path]
        output_objects = readback_objects[source_path]
        for key, expected in output['expected_monos'].items():
            obj = output_objects.get(key)
            if obj is None:
                readback_errors.append({'file': str(output['destination']), 'object': key, 'error': 'missing'})
                continue
            actual_tree = obj.read_typetree(nodes=source_tree_node)
            actual_units_per_em = actual_tree['m_FaceInfo'].get('m_UnitsPerEM')
            if actual_units_per_em != expected['source_units_per_em']:
                readback_errors.append({'file': str(output['destination']), 'object': key, 'error': 'm_UnitsPerEM was not preserved', 'source_units_per_em': expected['source_units_per_em'], 'actual_units_per_em': actual_units_per_em, 'target_font_units_per_em': expected['target_font_units_per_em']})
            if normalize_typetree_for_serialization(actual_tree) != normalize_typetree_for_serialization(expected['tree']):
                readback_errors.append({'file': str(output['destination']), 'object': key, 'error': 'TMP tree mismatch'})
                continue
            readback_counts['tmp_faces'] += 1
        for texture_key, expected_hash in output['expected_atlas_textures'].items():
            texture_obj = output_objects.get(texture_key)
            if texture_obj is None:
                readback_errors.append({'file': str(output['destination']), 'object': texture_key, 'error': 'atlas texture missing in staged owner'})
                continue
            actual_alpha = texture_obj.read().image.convert('RGBA').getchannel('A')
            if sha256_bytes(actual_alpha.tobytes()) != expected_hash:
                readback_errors.append({'file': str(output['destination']), 'object': texture_key, 'error': 'atlas alpha mismatch in staged owner'})
                continue
            readback_counts['atlas_textures'] += 1
        for key, expected in output['expected_monos'].items():
            if expected['atlas_hash'] is None:
                continue
            owner_key = str(Path(expected['atlas_owner_path']))
            owner_objects = readback_objects.get(owner_key)
            if owner_objects is None:
                readback_errors.append({'file': str(output['destination']), 'object': key, 'error': 'atlas owner was not staged', 'atlas_owner': expected['atlas_owner_path']})
                continue
            texture_obj = owner_objects.get((expected['atlas_asset_file_name'], expected['atlas_path_id'], 'Texture2D'))
            if texture_obj is None:
                readback_errors.append({'file': expected['atlas_owner_path'], 'object': expected['atlas_path_id'], 'error': 'referenced atlas texture missing in staged owner', 'font_asset': key})
                continue
            actual_alpha = texture_obj.read().image.convert('RGBA').getchannel('A')
            if sha256_bytes(actual_alpha.tobytes()) != expected['atlas_hash']:
                readback_errors.append({'file': expected['atlas_owner_path'], 'object': expected['atlas_path_id'], 'error': 'referenced atlas alpha mismatch', 'font_asset': key})
        for font_record in output['expected_font_objects']:
            obj = output_objects.get((font_record['assets_file_name'], font_record['path_id'], 'Font'))
            if obj is None:
                readback_errors.append({'file': str(output['destination']), 'object': font_record['path_id'], 'error': 'Font object missing'})
                continue
            tree = obj.read_typetree()
            target_info = font_info['Regular']
            if bytes(tree.get('m_FontData', [])) != target_info['bytes']:
                readback_errors.append({'file': str(output['destination']), 'object': font_record['path_id'], 'error': 'Font TTF data mismatch'})
            elif tree.get('m_FontNames', []) != [target_info['family']]:
                readback_errors.append({'file': str(output['destination']), 'object': font_record['path_id'], 'error': 'Font family-name mismatch'})
            else:
                readback_counts['font_objects'] += 1
        expected_keys = output['expected_changed_keys']
        original_env = UnityPy.load(source_path)
        original_payloads = collect_object_payloads(original_env)
        output_payloads = collect_object_payloads(env)
        if original_payloads.keys() != output_payloads.keys():
            readback_errors.append({'file': str(output['destination']), 'error': 'serialized object set changed'})
        else:
            changed = {key for key, payload in original_payloads.items() if output_payloads[key] != payload}
            if not expected_keys.issubset(changed):
                readback_errors.append({'file': str(output['destination']), 'error': f'expected object payloads did not change: {sorted(expected_keys - changed)}'})
            if changed - expected_keys:
                readback_errors.append({'file': str(output['destination']), 'error': f'unexpected object payload changes: {sorted(changed - expected_keys)}'})
    if readback_errors:
        raise RuntimeError(f'Font stage readback errors: {readback_errors[:5]}.')
    font_face_reports = []
    for face_name, generated in generated_faces.items():
        font_face_reports.append({**generated['report'], 'family': font_info[generated['report']['selected_weight']]['family'], 'target_font_sha256': font_info[generated['report']['selected_weight']]['sha256'], 'original_material': generated['material'], 'readback_instance_count': sum((1 for record in face_instance_records if record.get('asset_name') == face_name and (not record.get('dynamic_empty_fallback'))))})
    manifest = {'title': 'sins of KALEIDO Nintendo Switch compact all-font replacement stage', 'created_date': '2026-12-01', 'complete': True, 'runtime_tested': False, 'source_root': str(SOURCE_ROOT), 'target_font_files': {weight: {'path': info['source_path'], 'family': info['family'], 'style': info['style'], 'sha256': info['sha256'], 'bytes': len(info['bytes']), 'source_path': info['source_path'], 'source_sha256': info['source_sha256'], 'source_bytes': info['source_bytes'], 'subset_codepoint_count': info['subset_codepoint_count']} for weight, info in font_info.items()}, 'target_translation_corpus': corpus_provenance, 'scan': {'files_scanned': len(source_paths), 'scan_errors': inventory['scan_errors'], 'tmp_font_instances': sum((len(v) for v in face_instances.values())), 'unique_tmp_faces': len(face_records), 'unity_font_objects': len(font_objects), 'unique_unity_font_definitions': len({(item['name'], item['source_sha256']) for item in font_objects}), 'source_signature_hashes': inventory['face_signature_variants'], 'all_same_name_face_signatures_match': not signature_variants, 'full_romfs_inventory': {'report': str(FULL_FONT_INVENTORY_PATH), 'report_sha256': sha256_file(FULL_FONT_INVENTORY_PATH), 'bundle_files_scanned': full_font_inventory['bundle_files_scanned'], 'source_asset_files_scanned': full_font_inventory['source_asset_files_scanned'], 'tmp_font_asset_instances': full_font_inventory['tmp_font_asset_instances'], 'tmp_face_names': full_font_inventory['tmp_face_names'], 'unity_font_object_instances': full_font_inventory['unity_font_object_instances'], 'unity_font_definition_count': full_font_inventory['unity_font_definition_count'], 'external_pointer_refs': full_font_inventory['external_pointer_refs'], 'resolved_external_owner_refs': full_font_inventory['resolved_external_owner_refs']}, 'atlas_owner_closure': {'unique_owner_files_staged': len(atlas_updates), 'active_atlas_references': sum((len(update['instances']) for owner_updates in atlas_updates.values() for update in owner_updates.values())), 'external_active_atlas_references': sum((1 for owner_updates in atlas_updates.values() for update in owner_updates.values() for instance in update['instances'] if instance['atlas_owner_path'] != instance['path'])), 'all_atlas_and_material_owners_unique': True}}, 'selection_policy': {'regular': 'Target Regular 400, preserving source point sizes, materials, layout settings, and m_UnitsPerEM while increasing TMP face scale by 10%.', 'noto_sans_sc_bold': 'Target Medium 500 with +1px baked solid SDF dilation.', 'noto_sans_jp_bold': 'Target Medium 500 with +1px baked solid SDF dilation.', 'source_han_serif_jp_bold': 'Target Medium 500 with +0.226px baked smooth SDF dilation.', 'dfgothic_w3': 'Target Regular 400.', 'unity_dynamic_fonts': 'All serialized Unity Font definitions use target Regular 400; component styles and sizes are unchanged.', 'fallback': 'Preserve the existing dynamic TMP fallback mode and its source Font link to the replaced Unity Font.', 'units_per_em': 'Preserve each source TMP m_UnitsPerEM value exactly; the source value is reported alongside target font UPM because generated glyph metrics are rasterized at the original TMP point size.', 'display_scale': 'Multiply m_FaceInfo.m_Scale by 1.10 for all TMP font assets; atlas dimensions and glyph payloads are unchanged by this adjustment.'}, 'face_reports': font_face_reports, 'font_object_count': len(font_object_records), 'font_object_replacements': font_object_records, 'tmp_instance_replacements': face_instance_records, 'readback': {**readback_counts, 'errors': readback_errors, 'all_staged_fonts_reparsed': True, 'all_expected_object_sets_preserved': True}, 'files': file_records, 'source_hashes': source_hashes, 'limitations': ['Static SDFs are regenerated from supplied TTF outlines at four-times supersampling; the game has not been launched.', 'Original TMP material values and UI component font sizes remain unchanged; the static atlas preview does not emulate the TMP shader.', 'All TMP font assets use a 1.10 face-scale multiplier; runtime wrapping and clipping still require device testing.', 'Existing horizontal advances are retained for source codepoints; newly added characters use target TTF advances.', 'Dynamic Unity Font objects use the supplied Regular TTF; component-side fontStyle settings remain unchanged.', 'The empty LiberationSans TMP fallback remains dynamic and points to the replaced LiberationSans Unity Font object.']}
    manifest_path = OUTPUT_PARTIAL / 'font_stage_manifest.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    OUTPUT_PARTIAL.rename(OUTPUT_FINAL)
    print(json.dumps({'stage': str(OUTPUT_FINAL), 'files_changed': len(file_records), 'tmp_instances': manifest['scan']['tmp_font_instances'], 'tmp_unique_faces': manifest['scan']['unique_tmp_faces'], 'unity_font_objects': manifest['font_object_count'], 'atlas_textures_readback': readback_counts['atlas_textures'], 'readback_errors': len(readback_errors), 'packed_faces': [{'name': face['asset_name'], 'size': face['atlas_dimensions'], 'glyphs': face['final_glyph_count']} for face in font_face_reports], 'manifest': str(OUTPUT_FINAL / 'font_stage_manifest.json')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
