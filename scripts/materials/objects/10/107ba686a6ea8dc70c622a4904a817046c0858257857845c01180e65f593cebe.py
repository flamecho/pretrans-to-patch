from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import importlib.util
import json
import math
import re
import sys
import zipfile
import copy
from collections import Counter
from pathlib import Path
from typing import Any
WORK = Path(_ptp_config.value('input_8597fb8b72'))
AUDIT = WORK / 'audit'
REPORT_DIR = Path(_ptp_config.value('input_d1a86ead40'))
OUTPUT_DIR = Path(_ptp_config.value('input_4a9924913f'))
BASELINE_ZIP = OUTPUT_DIR / '[NS-JP]Le Mirage Mystique_v1.0.6_简体中文补丁_霞鹜文楷_20261204.zip'
OUTPUT_ZIP = OUTPUT_DIR / '[NS-JP]Le Mirage Mystique_v1.0.7_简体中文补丁_霞鹜文楷_20261204.zip'
PLAN_PATH = AUDIT / 'layout_plan_v107_20261204_r1.json'
REPORT_PATH = REPORT_DIR / '最终静态验收_v1.0.7_20261204.json'
ORIGINAL_MAIN = WORK / 'source-libHac-extract' / '0100E81024F40000' / 'romfs' / 'Data' / 'StreamingAssets' / 'scenario' / 'scenario01'
ORIGINAL_FONT = WORK / 'source-libHac-extract' / '0100E81024F40000' / 'romfs' / 'Data' / 'StreamingAssets' / 'font' / 'font_jp'
SOURCE_AOC_PATH = AUDIT / 'aoc_translation_sources_20261204.json'
PLAN_BUILD_DIR = WORK / '_plan_wrap_v107_20261204_r1'
BUILD_DIR = WORK / '_build_wrap_v107_20261204_r1'
READBACK_DIR = WORK / '_readback_wrap_v107_20261204_r1'
TITLE_ID = '0100E81024F40000'
SCENARIO_ROOT = f'atmosphere/contents/{TITLE_ID}/romfs/Data/StreamingAssets/scenario/'
MAIN_MEMBER = SCENARIO_ROOT + 'scenario01'
FONT_MEMBER = f'atmosphere/contents/{TITLE_ID}/romfs/Data/StreamingAssets/font/font_jp'
RESOURCES_MEMBER = f'atmosphere/contents/{TITLE_ID}/romfs/Data/resources.assets'
MAX_ROWS = 3
REVIEW_THRESHOLD = 15
MIN_ROW_VISIBLE = 6
DEFAULT_NAME = '阿莉娅'
MAX_NAME_CHARS = 7
EXPECTED_BASELINE_SHA = '14bbcbe19dc59f49e7cca3a6ef897d32c6f057f1a62bc9d7e0b66df5a46a2b5f'
PYTHON_DEPS = WORK / 'tools' / 'python-deps'
SKILL_SCRIPTS = Path(_ptp_config.value('input_ce516c3407'))
sys.path.insert(0, str(PYTHON_DEPS))
sys.path.insert(0, str(SKILL_SCRIPTS))
import UnityPy
import jieba
from opencc import OpenCC
from semantic_wrap import plan_wrap
SIMPLIFIER = OpenCC('t2s')
V104_PATH = AUDIT / 'reflow_layout_v104.py'
SPEC = importlib.util.spec_from_file_location('reflow_layout_v104', V104_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f'cannot load shared asset helpers: {V104_PATH}')
V104 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(V104)
FONT_INFO_FACES = {'FontInfoData': 'FOT-TsukuBMinPr6-D SDF', 'FontInfoData_DEBUG': 'FOT-TsukuAOldMinPr6N-M SDF'}
MANUAL_LAYOUT_OVERRIDES = _ptp_config.value('manual_layout_overrides_a1792d9f43')
WRAP_MERGE_PATH = AUDIT / 'wrap_merge_overrides_v107_20261204.json'
LAYOUT_PROTECTED_TERMS = _ptp_config.value('layout_protected_terms_d9988d4753')

def patch_ui_font_mapping(resources_payload: bytes, font_bundle_payload: bytes, output_path: Path) -> tuple[bytes, dict[str, Any]]:
    """Point both Chinese font tables at the replaced, bundled TMP SDF assets."""
    env = UnityPy.load(resources_payload)
    objects = {obj.peek_name(): obj for obj in env.objects if obj.type.name == 'TextAsset' and obj.peek_name() in FONT_INFO_FACES}
    if set(objects) != set(FONT_INFO_FACES):
        raise ValueError('resources.assets is missing a FontInfoData table')
    original_hashes = {(obj.type.name, obj.path_id): sha256(obj.get_raw_data()) for obj in env.objects}
    entry_counts: dict[str, int] = {}
    objects_requiring_update: set[str] = set()
    for name, face in FONT_INFO_FACES.items():
        obj = objects[name]
        original = V104.get_asset_text(obj)
        data = json.loads(original)
        entries = data.get('entries')
        if not isinstance(entries, list) or not entries:
            raise ValueError(f'invalid {name} JSON table')
        actual = [entry.get('data', {}).get('CN') for entry in entries]
        if not actual or set(actual) != {face}:
            for entry in entries:
                entry['data']['CN'] = face
            updated = V104.retain_json_format(data, original)
            tree = obj.read_typetree()
            tree['m_Script'] = V104.encode_script_like(tree['m_Script'], updated)
            obj.save_typetree(tree)
            objects_requiring_update.add(name)
        entry_counts[name] = len(entries)
    payload = V104.dump_unity_payload(env, output_path) if objects_requiring_update else resources_payload
    reread = UnityPy.load(payload)
    readback = {obj.peek_name(): obj for obj in reread.objects if obj.type.name == 'TextAsset' and obj.peek_name() in FONT_INFO_FACES}
    if set(readback) != set(FONT_INFO_FACES):
        raise ValueError('saved resources.assets lost a FontInfoData table')
    for name, face in FONT_INFO_FACES.items():
        table = json.loads(V104.get_asset_text(readback[name]))
        actual = [entry['data']['CN'] for entry in table['entries']]
        if len(actual) != entry_counts[name] or set(actual) != {face}:
            raise ValueError(f'{name} Chinese mapping did not round-trip')
        if 'creamfont-2' in actual:
            raise ValueError(f'{name} still points at the missing creamfont-2 asset')
    font_env = UnityPy.load(font_bundle_payload)
    available_faces: dict[str, int] = {}
    for obj in font_env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        name = obj.peek_name() or ''
        if name in set(FONT_INFO_FACES.values()):
            tree = obj.read_typetree()
            available_faces[name] = len(tree.get('m_CharacterTable', []))
    if not set(FONT_INFO_FACES.values()).issubset(available_faces):
        raise ValueError('a Chinese FontInfoData target is absent from font_jp')
    if any((count < 10000 for count in available_faces.values())):
        raise ValueError(f'replacement TMP font lacks the expected glyph table: {available_faces}')
    after_hashes = {(obj.type.name, obj.path_id): sha256(obj.get_raw_data()) for obj in reread.objects}
    if set(original_hashes) != set(after_hashes):
        raise ValueError('resources.assets object set changed during font map edit')
    changed_objects = {key for key in original_hashes if original_hashes[key] != after_hashes[key]}
    expected_changed = {(objects[name].type.name, objects[name].path_id) for name in objects_requiring_update}
    if changed_objects != expected_changed:
        raise ValueError(f'resources.assets changed unexpected serialized objects: {changed_objects ^ expected_changed}')
    return (payload, {'tables': {name: {'entry_count': entry_counts[name], 'CN_asset': FONT_INFO_FACES[name]} for name in FONT_INFO_FACES}, 'available_font_assets_and_glyph_counts': available_faces, 'only_intended_objects_changed': True, 'changed_font_tables': sorted(objects_requiring_update), 'changed_object_path_ids': sorted((path_id for _, path_id in changed_objects)), 'output_sha256': sha256(payload)})

def audit_ui_font_mapping(resources_payload: bytes, font_bundle_payload: bytes) -> dict[str, Any]:
    resources_env = UnityPy.load(resources_payload)
    objects = {obj.peek_name(): obj for obj in resources_env.objects if obj.type.name == 'TextAsset' and obj.peek_name() in FONT_INFO_FACES}
    if set(objects) != set(FONT_INFO_FACES):
        raise ValueError('packaged resources.assets lacks a FontInfoData table')
    tables: dict[str, dict[str, Any]] = {}
    for name, face in FONT_INFO_FACES.items():
        table = json.loads(V104.get_asset_text(objects[name]))
        actual = [entry['data'].get('CN') for entry in table.get('entries', [])]
        if not actual or set(actual) != {face}:
            raise ValueError(f'packaged {name} has an incorrect CN font mapping')
        tables[name] = {'entry_count': len(actual), 'CN_asset': face}
    font_env = UnityPy.load(font_bundle_payload)
    available_faces: dict[str, int] = {}
    for obj in font_env.objects:
        name = obj.peek_name() or ''
        if obj.type.name == 'MonoBehaviour' and name in set(FONT_INFO_FACES.values()):
            tree = obj.read_typetree()
            available_faces[name] = len(tree.get('m_CharacterTable', []))
    if not set(FONT_INFO_FACES.values()).issubset(available_faces):
        raise ValueError('packaged font_jp lacks a selected Chinese TMP font')
    if any((count < 10000 for count in available_faces.values())):
        raise ValueError(f'packaged selected TMP font is missing its expanded glyph table: {available_faces}')
    return {'tables': tables, 'available_font_assets_and_glyph_counts': available_faces, 'creamfont_2_reference_removed': True}

def simplify_visible_ui_resources(resources_payload: bytes, font_bundle_payload: bytes, output_path: Path) -> tuple[bytes, dict[str, Any]]:
    """Write Simplified Chinese into the user-facing Chinese UI text fields."""
    asset_names = ('SystemTextData', 'dictionary', 'dictionary_cn', 'replaylist', 'bgmlist', 'bgmlist_cn', 'songlist', '_opening')
    env = UnityPy.load(resources_payload)
    objects = {obj.peek_name(): obj for obj in env.objects if obj.type.name == 'TextAsset' and obj.peek_name() in asset_names}
    if set(objects) != set(asset_names):
        raise ValueError(f'resources.assets UI text assets are missing: {sorted(set(asset_names) - set(objects))}')
    original_hashes = {(obj.type.name, obj.path_id): sha256(obj.get_raw_data()) for obj in env.objects}
    changed_objects: set[str] = set()
    asset_report: dict[str, Any] = {}

    def convert_fields(value: Any, keys: set[str]) -> int:
        changed = 0
        if isinstance(value, dict):
            for key, child in value.items():
                if key in keys and isinstance(child, str):
                    converted = SIMPLIFIER.convert(child)
                    if converted != child:
                        value[key] = converted
                        changed += 1
                else:
                    changed += convert_fields(child, keys)
        elif isinstance(value, list):
            for child in value:
                changed += convert_fields(child, keys)
        return changed
    for name in asset_names:
        obj = objects[name]
        original = V104.get_asset_text(obj)
        data = json.loads(original)
        if name == 'SystemTextData':
            entries = data.get('entries')
            if not isinstance(entries, list) or len(entries) != 74:
                raise ValueError('SystemTextData entry table changed')
            changed_fields = 0
            for entry in entries:
                fields = entry.get('data', {})
                source = fields.get('CN', '')
                if not isinstance(source, str) or not source:
                    source = fields.get('JP', '')
                converted = SIMPLIFIER.convert(source) if isinstance(source, str) else ''
                if fields.get('CN') != converted:
                    fields['CN'] = converted
                    changed_fields += 1
            corrected = _ptp_config.value('corrected_34f5467812')
            by_id = {int(entry['id']): entry for entry in entries}
            for selector, translated in corrected.items():
                fields = by_id[selector]['data']
                if fields.get('CN') != translated:
                    fields['CN'] = translated
                    changed_fields += 1
        elif name in {'dictionary', 'dictionary_cn'}:
            if not isinstance(data.get('data'), list):
                raise ValueError(f'{name} glossary table changed')
            changed_fields = convert_fields(data['data'], {'title', 'text', 'ruby'})
        elif name == 'replaylist':
            if not isinstance(data.get('list'), list):
                raise ValueError('replaylist table changed')
            changed_fields = convert_fields(data['list'], {'title', 'synopsis'})
        elif name in {'bgmlist', 'bgmlist_cn', 'songlist'}:
            if not isinstance(data.get('list'), list):
                raise ValueError(f'{name} title table changed')
            changed_fields = convert_fields(data['list'], {'title', 'chara'})
        else:
            if not isinstance(data.get('subtitles'), list):
                raise ValueError('opening subtitle table changed')
            changed_fields = convert_fields(data['subtitles'], {'text'})
        if changed_fields:
            updated = V104.retain_json_format(data, original)
            V104.set_asset_text(obj, updated)
            changed_objects.add(name)
        asset_report[name] = {'entries': len(data.get('entries', data.get('data', data.get('list', data.get('subtitles', []))))), 'simplified_fields_changed': changed_fields}
    if changed_objects:
        payload = V104.dump_unity_payload(env, output_path)
    else:
        payload = resources_payload
    reread = UnityPy.load(payload)
    after_objects = {obj.peek_name(): obj for obj in reread.objects if obj.type.name == 'TextAsset' and obj.peek_name() in asset_names}
    if set(after_objects) != set(asset_names):
        raise ValueError('packaged resources.assets lost a UI text asset')
    visible_text: list[str] = []

    def collect_fields(value: Any, keys: set[str]) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key in keys and isinstance(child, str):
                    visible_text.append(child)
                else:
                    collect_fields(child, keys)
        elif isinstance(value, list):
            for child in value:
                collect_fields(child, keys)
    fields_by_asset = {'SystemTextData': {'CN'}, 'dictionary': {'title', 'text', 'ruby'}, 'dictionary_cn': {'title', 'text', 'ruby'}, 'replaylist': {'title', 'synopsis'}, 'bgmlist': {'title', 'chara'}, 'bgmlist_cn': {'title', 'chara'}, 'songlist': {'title', 'chara'}, '_opening': {'text'}}
    for name in asset_names:
        data = json.loads(V104.get_asset_text(after_objects[name]))
        if name == 'SystemTextData':
            for entry in data['entries']:
                value = entry['data'].get('CN', '')
                if value != SIMPLIFIER.convert(value):
                    raise ValueError(f"SystemTextData CN is not simplified at {entry['id']}")
        collect_fields(data, fields_by_asset[name])
    font = FontMetrics(font_bundle_payload, 'FOT-TsukuBMinPr6-D SDF')
    codepoints = {ord(char) for text in visible_text for char in visible_surface(text) if not char.isspace() and char not in ZERO_WIDTH}
    missing = sorted(codepoints - set(font.advances))
    if missing:
        raise ValueError('Simplified Chinese UI still has missing font glyphs: ' + ' '.join((f'U+{codepoint:04X}' for codepoint in missing)))
    after_hashes = {(obj.type.name, obj.path_id): sha256(obj.get_raw_data()) for obj in reread.objects}
    if set(original_hashes) != set(after_hashes):
        raise ValueError('resources.assets object set changed during UI simplification')
    actual_changed = {key for key in original_hashes if original_hashes[key] != after_hashes[key]}
    expected_changed = {(objects[name].type.name, objects[name].path_id) for name in changed_objects}
    if actual_changed != expected_changed:
        raise ValueError(f'UI simplification changed unexpected resources.assets objects: {actual_changed ^ expected_changed}')
    return (payload, {'assets': asset_report, 'changed_assets': sorted(changed_objects), 'changed_object_path_ids': sorted((path_id for _, path_id in actual_changed)), 'display_strings_checked': len(visible_text), 'unique_visible_codepoints': len(codepoints), 'missing_font_glyph_count': 0, 'output_sha256': sha256(payload)})
RICH_TOKEN_RE = re.compile('\\[[^\\]\\r\\n]*\\]|\\{\\{[^{}\\r\\n]*\\}\\}|<[^>\\r\\n]*>')
SPECIAL_RE = re.compile('……+|…+|\\.{2,}|――+|——+|—+|–+|--+|[。！？!?]+|[，,、]+|[；;：:]+|[「『（(【〔［｛〈《“‘]+|[」』）)】〕］｝〉》”’]+|\\.')
VISIBLE_TAG_RE = re.compile("\\[dic\\s+no=[^\\]]*?\\btext=([^\\]']+)")
RUBY_TAG_RE = re.compile("^\\[([^']*)'([^\\]]*)\\]$")
PROTAGONIST_TAGS = {'[主人公]'}
ZERO_WIDTH = {'\u200b', '\u200c', '\u200d', '\ufeff', '\u2060'}
SENTENCE_MARKS = set('。！？!?')
COMMA_MARKS = set('，,、')
CLAUSE_MARKS = set('；;：:')
OPENING_MARKS = set('「『（(【〔［｛〈《“‘')
CLOSING_MARKS = set('，。、；;：:！？!?」』）)】〕］｝〉》”’')
LINE_START_MARKS = CLOSING_MARKS | set('…—–―-')
DEPENDENT_ENDINGS = _ptp_config.value('dependent_endings_7b17f3c1c9')
DEPENDENT_STARTS = _ptp_config.value('dependent_starts_d462230022')
CONNECTOR_STARTS = _ptp_config.value('connector_starts_f1bc203e9b')
ELLIPSIS_CONTINUATIONS = _ptp_config.value('ellipsis_continuations_b459c787ba')

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def decode_script(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode('utf-8-sig').lstrip('\ufeff')
    return str(value).lstrip('\ufeff')

def load_v104_helpers() -> Any:
    return V104

class FontMetrics:

    def __init__(self, payload: bytes, face_name: str) -> None:
        env = UnityPy.load(payload)
        candidates = [obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and obj.peek_name() == face_name]
        if len(candidates) != 1:
            raise ValueError(f'expected one font face {face_name!r}, found {len(candidates)}')
        tree = candidates[0].read_typetree()
        face = tree.get('m_FaceInfo') or tree.get('m_FaceInfo_Legacy')
        if not face or not face.get('m_PointSize'):
            raise ValueError(f'font face lacks a usable point size: {face_name}')
        self.face_name = face_name
        self.point_size = float(face['m_PointSize'])
        glyphs = {int(g['m_Index']): g for g in tree['m_GlyphTable']}
        self.advances: dict[int, float] = {}
        for char in tree['m_CharacterTable']:
            glyph = glyphs.get(int(char['m_GlyphIndex']))
            if glyph is None:
                continue
            self.advances[int(char['m_Unicode'])] = float(glyph['m_Metrics']['m_HorizontalAdvance']) / self.point_size
        if ord('一') not in self.advances:
            raise ValueError(f'font lacks a fullwidth reference glyph: {face_name}')
        self.em_width = self.advances[ord('一')]

    def plain_width(self, text: str) -> float:
        total = 0.0
        for char in text:
            if char in ZERO_WIDTH:
                continue
            if char in '\r\n':
                raise ValueError('unexpected hard line control in a text span')
            advance = self.advances.get(ord(char))
            if advance is None:
                raise ValueError(f'font {self.face_name!r} has no glyph for U+{ord(char):04X} {char!r}')
            total += advance / self.em_width
        return total

def token_surface(token: str, *, dynamic_name: str=DEFAULT_NAME) -> str:
    if token in PROTAGONIST_TAGS or token.startswith('{{'):
        return dynamic_name
    if token.startswith('<'):
        return ''
    if token.startswith('[dic'):
        match = VISIBLE_TAG_RE.search(token)
        return match.group(1) if match else ''
    ruby = RUBY_TAG_RE.match(token)
    if ruby:
        return ruby.group(1)
    return ''

def visible_surface(text: str, *, dynamic_name: str=DEFAULT_NAME) -> str:
    pieces: list[str] = []
    cursor = 0
    for match in RICH_TOKEN_RE.finditer(text):
        pieces.append(text[cursor:match.start()])
        pieces.append(token_surface(match.group(), dynamic_name=dynamic_name))
        cursor = match.end()
    pieces.append(text[cursor:])
    return ''.join(pieces)

def visible_count(text: str, *, dynamic_name: str=DEFAULT_NAME) -> int:
    return sum((1 for char in visible_surface(text, dynamic_name=dynamic_name) if char not in ZERO_WIDTH and (not char.isspace())))

def dynamic_width(metrics: FontMetrics) -> float:
    return MAX_NAME_CHARS * metrics.em_width

def rendered_width(text: str, metrics: FontMetrics, *, maximum_dynamic_name: bool=True, ignore_one_leading_indent: bool=True) -> float:
    total = 0.0
    cursor = 0
    for match in RICH_TOKEN_RE.finditer(text):
        total += metrics.plain_width(text[cursor:match.start()])
        token = match.group()
        if token in PROTAGONIST_TAGS or token.startswith('{{'):
            if maximum_dynamic_name:
                total += dynamic_width(metrics)
            else:
                total += sum((metrics.advances.get(ord(char), metrics.em_width) / metrics.em_width for char in DEFAULT_NAME))
        elif token.startswith('<'):
            pass
        elif token.startswith('[dic'):
            visible = VISIBLE_TAG_RE.search(token)
            if visible:
                base = visible.group(1)
                ruby_match = re.search("\\btext=[^']*'([^\\]]+)", token)
                base_width = metrics.plain_width(base)
                ruby_width = metrics.plain_width(ruby_match.group(1)) * 0.5 if ruby_match else 0.0
                total += max(base_width, ruby_width)
        else:
            ruby = RUBY_TAG_RE.match(token)
            if ruby:
                total += max(metrics.plain_width(ruby.group(1)), metrics.plain_width(ruby.group(2)) * 0.5)
        cursor = match.end()
    total += metrics.plain_width(text[cursor:])
    if ignore_one_leading_indent and text.startswith('\u3000'):
        total -= metrics.plain_width('\u3000')
    return max(0.0, total)

def normalized_body(text: str) -> str:
    if '\r' in text or '\x0c' in text:
        raise ValueError('hard control found inside a candidate text record')
    return text.replace('\n', '')

def token_sequence(text: str) -> list[str]:
    return RICH_TOKEN_RE.findall(text)

def ending_indent_count(lines: list[str]) -> int:
    return sum((1 for line in lines[1:] if line.startswith('\u3000')))

def tokenized_atoms(body: str, *, char_fallback: bool) -> tuple[list[str], set[int]]:
    atoms: list[str] = []
    word_boundaries = {0}
    body_offset = 0

    def add_plain(chunk: str) -> None:
        nonlocal body_offset
        if not chunk:
            return
        if char_fallback:
            pieces = list(chunk)
        else:
            pieces = jieba.lcut(chunk, HMM=True)
        if ''.join(pieces) != chunk:
            raise ValueError('Chinese segmenter changed text content')
        for piece in pieces:
            atoms.append(piece)
            body_offset += len(piece)
            word_boundaries.add(body_offset)
    cursor = 0
    specials = list(RICH_TOKEN_RE.finditer(body)) + list(SPECIAL_RE.finditer(body))
    specials.sort(key=lambda match: (match.start(), match.end()))
    last_end = 0
    for match in specials:
        if match.start() < last_end:
            continue
        add_plain(body[last_end:match.start()])
        atom = match.group()
        atoms.append(atom)
        body_offset += len(atom)
        last_end = match.end()
        word_boundaries.add(body_offset)
    add_plain(body[last_end:])
    if ''.join(atoms) != body:
        raise ValueError('atomizer did not reconstruct the flattened text')
    return (atoms, word_boundaries)

def is_ellipsis(value: str) -> bool:
    return bool(value) and (value.endswith('…') or value.endswith('...') or value.endswith('……'))

def is_dash(value: str) -> bool:
    return bool(value) and (value.endswith('—') or value.endswith('–') or value.endswith('―') or value.endswith('--'))

def boundary_class(prefix: str, suffix: str, *, word_boundary: bool) -> str | None:
    before = visible_surface(prefix).rstrip()
    after = visible_surface(suffix).lstrip()
    if not before or not after:
        return None
    if after[0] in LINE_START_MARKS:
        return None
    if before[-1] in OPENING_MARKS:
        return None
    if before[-1] in DEPENDENT_ENDINGS:
        return None
    if after[0] in DEPENDENT_STARTS:
        return None
    left = before[-1]
    right = after[0]
    if left.isascii() and right.isascii() and left.isalnum() and right.isalnum():
        return None
    if before.endswith(tuple(CONNECTOR_STARTS)):
        return None
    if left in SENTENCE_MARKS or (left == '.' and (not (len(before) > 1 and before[-2].isdigit()))):
        return 'sentence'
    if left in COMMA_MARKS:
        return 'comma'
    if left in CLAUSE_MARKS:
        return 'other_punctuation'
    if left in '」』）)】〕］｝〉》”’':
        return 'other_punctuation'
    if is_ellipsis(before):
        if after.startswith(ELLIPSIS_CONTINUATIONS) or after[0] in OPENING_MARKS:
            return 'ellipsis_context'
        return 'phrase_after_pause'
    if is_dash(before):
        if suffix.lstrip().startswith('[dic') or after.startswith(('是', '即', '也就是', '名为', '称为', '——')) or after[0] in OPENING_MARKS:
            return 'dash_context'
        return 'phrase_after_pause'
    if left.isspace():
        return 'phrase'
    return 'phrase' if word_boundary else 'inside_word'
BOUNDARY_COSTS: dict[str, tuple[int, int, int]] = {'sentence': (0, 0, 0), 'comma': (0, 1, 0), 'other_punctuation': (0, 2, 0), 'dash_context': (0, 3, 0), 'ellipsis_context': (0, 3, 1), 'phrase_after_pause': (1, 0, 1), 'phrase': (1, 0, 0), 'inside_word': (2, 0, 0)}

def balanced_baseline(atoms: list[str], rows: int, metrics: FontMetrics) -> list[str]:
    if rows == 1:
        return [''.join(atoms)]
    total = sum((rendered_width(atom, metrics) for atom in atoms))
    target = total / rows
    result: list[str] = []
    current: list[str] = []
    current_width = 0.0
    left_rows = rows
    for index, atom in enumerate(atoms):
        remaining_atoms = len(atoms) - index
        if left_rows > 1 and current and (current_width >= target):
            result.append(''.join(current))
            current = []
            current_width = 0.0
            left_rows -= 1
            target = sum((rendered_width(item, metrics) for item in atoms[index:])) / left_rows
        current.append(atom)
        current_width += rendered_width(atom, metrics)
    result.append(''.join(current))
    while len(result) < rows:
        longest = max(range(len(result)), key=lambda i: len(result[i]))
        chars = list(result[longest])
        if len(chars) < 2:
            break
        mid = len(chars) // 2
        result[longest:longest + 1] = [''.join(chars[:mid]), ''.join(chars[mid:])]
    if len(result) > rows:
        result = [''.join(atoms)]
        remaining = list(atoms)
        for _ in range(rows - 1):
            width_so_far = 0.0
            total_left = sum((rendered_width(x, metrics) for x in remaining))
            aim = total_left / (rows - len(result) + 1)
            split_at = 1
            for j, atom in enumerate(remaining[:-1], 1):
                width_so_far += rendered_width(atom, metrics)
                split_at = j
                if width_so_far >= aim:
                    break
            result[-1] = ''.join(remaining[:split_at])
            remaining = remaining[split_at:]
            result.append(''.join(remaining))
    if ''.join(result) != ''.join(atoms):
        raise ValueError('could not construct a baseline layout')
    if len(result) != rows:
        flat = ''.join(atoms)
        cuts = [round(len(flat) * i / rows) for i in range(1, rows)]
        result = []
        start = 0
        for cut in cuts:
            result.append(flat[start:cut])
            start = cut
        result.append(flat[start:])
    return result

def row_is_valid(raw_line: str, metrics: FontMetrics, *, row_count: int, row_index: int, line_width_limit: float, structural_space_guard: bool) -> bool:
    surface = visible_surface(raw_line)
    visible = visible_count(raw_line)
    if not surface.strip():
        return False
    sentence_fragment = row_index < row_count - 1 and visible >= MIN_ROW_VISIBLE and bool(surface.rstrip()) and (surface.rstrip()[-1] in SENTENCE_MARKS)
    if visible < MIN_ROW_VISIBLE and (not sentence_fragment):
        return False
    trimmed = surface.lstrip()
    if row_index > 0 and trimmed and (trimmed[0] in LINE_START_MARKS):
        return False
    if surface.rstrip() and surface.rstrip()[-1] in OPENING_MARKS:
        return False
    if raw_line.startswith(' ') or raw_line.startswith('\t'):
        return False
    if structural_space_guard:
        for index, char in enumerate(raw_line):
            if char == '\u3000' and index not in (0, len(raw_line) - 1):
                return False
    return rendered_width(raw_line, metrics) <= line_width_limit + 1e-06

def source_metrics(original_rows: dict[int, dict[str, Any]], metrics: FontMetrics) -> dict[str, Any]:
    line_count_histogram: Counter[int] = Counter()
    maximum_rows = 0
    maximum_width = 0.0
    maximum_visible_chars = 0
    maximum_sample: dict[str, Any] | None = None
    visible_records = 0
    for sid in range(2, 65):
        row = original_rows.get(sid)
        if row is None:
            continue
        for index, value in enumerate(row['text']):
            if not isinstance(value, str) or not value.strip():
                continue
            visible_records += 1
            lines = value.split('\n')
            line_count_histogram[len(lines)] += 1
            maximum_rows = max(maximum_rows, len(lines))
            for line_index, line in enumerate(lines):
                measured = rendered_width(line, metrics, maximum_dynamic_name=False)
                if line_index > 0 and line.startswith('\u3000'):
                    measured = max(0.0, measured)
                count = visible_count(line)
                if measured > maximum_width:
                    maximum_width = measured
                    maximum_visible_chars = count
                    maximum_sample = {'scenarioID': sid, 'text_index': index, 'line_index': line_index, 'text': line, 'width_em': round(measured, 3), 'visible_characters': count}
    if maximum_rows > MAX_ROWS:
        raise ValueError(f'original source contains more than {MAX_ROWS} rows')
    return {'visible_records': visible_records, 'source_rows_histogram': {str(key): line_count_histogram[key] for key in sorted(line_count_histogram)}, 'maximum_observed_rows': maximum_rows, 'maximum_observed_line_width_em_without_continuation_indent': round(maximum_width, 3), 'maximum_observed_line_visible_characters': maximum_visible_chars, 'maximum_width_sample': maximum_sample, 'line_width_limit_em': 0.0, 'width_basis': 'Original FOT-TsukuBMinPr6-D SDF glyph advances normalized to the fullwidth advance; dictionary text is measured as displayed text, rich-text/control tokens are excluded, and one leading ideographic continuation indent is excluded.'}

def build_known_terms(main_targets: dict[int, dict[str, Any]], aoc_sources: dict[str, Any], resources_payload: bytes) -> list[str]:
    terms: set[str] = set()
    honorifics = _ptp_config.value('honorifics_c36aa174e4')

    def add_name(value: Any) -> None:
        if not isinstance(value, str):
            return
        for match in re.finditer('【[^】/]+/([^】]+)】', value):
            name = match.group(1).strip()
            if len(name) >= 2:
                terms.add(name)
                for honorific in honorifics:
                    terms.add(name + honorific)
    for target in main_targets.values():
        for name in target.get('talkName', []):
            add_name(name)
        for value in target.get('text', []):
            if not isinstance(value, str):
                continue
            for match in VISIBLE_TAG_RE.finditer(value):
                term = match.group(1).strip()
                if len(term) >= 2:
                    terms.add(term)
    for bundle in aoc_sources['bundles']:
        for scenario in bundle['scenarios']:
            for row in scenario['source_rows']:
                add_name(row.get('target_talk_name'))
                text = row.get('target_text')
                if isinstance(text, str):
                    for match in VISIBLE_TAG_RE.finditer(text):
                        term = match.group(1).strip()
                        if len(term) >= 2:
                            terms.add(term)
    resources_env = UnityPy.load(resources_payload)
    for obj in resources_env.objects:
        if obj.type.name != 'TextAsset' or obj.peek_name() != 'dictionary':
            continue
        dictionary = json.loads(V104.get_asset_text(obj))
        for entry in dictionary.get('data', []):
            title = entry.get('title')
            if isinstance(title, str) and len(visible_surface(title)) >= 2:
                terms.add(title)
        break
    terms.update(LAYOUT_PROTECTED_TERMS)
    filtered = sorted((term for term in terms if term and (not RICH_TOKEN_RE.fullmatch(term))), key=lambda term: (-len(term), term))
    for term in filtered:
        jieba.add_word(term, freq=2000000)
    return filtered

def make_wrap_plan(before: str, target_rows: int, metrics: FontMetrics, protected_terms: list[str], *, line_width_limit: float, structural_space_guard: bool=False, fixed_rows: bool=False) -> tuple[str, dict[str, Any]] | None:
    body = normalized_body(before)
    if target_rows <= 1:
        return None
    min_rows = max(1, math.ceil(rendered_width(body, metrics) / line_width_limit - 1e-09))
    if min_rows > MAX_ROWS:
        return None
    term_spans: list[tuple[int, int]] = []
    tag_spans = [(m.start(), m.end()) for m in RICH_TOKEN_RE.finditer(body)]
    for term in protected_terms:
        start = 0
        while True:
            index = body.find(term, start)
            if index < 0:
                break
            end = index + len(term)
            if not any((a <= index and end <= b for a, b in tag_spans)):
                term_spans.append((index, end))
            start = index + 1
    dynamic_name_honorific = re.compile('(?:\\{\\{PERSON_[^{}\\r\\n]+\\}\\}|\\[主人公\\])(?:先生|小姐|女士|夫人|殿下|阁下|大人|老师|君)')
    term_spans.extend(((match.start(), match.end()) for match in dynamic_name_honorific.finditer(body)))
    ascii_spans = [(match.start(), match.end()) for match in re.finditer("[A-Za-z0-9]+(?:[._'-][A-Za-z0-9]+)*", body)]
    numeric_unit_spans = [(match.start(), match.end()) for match in re.finditer('\\d{1,4}年\\d{1,2}月\\d{1,2}日|\\d{1,2}月\\d{1,2}日|\\d+(?:年|月|日|号|號|时|時|分|秒|章|卷|页|頁|元|美元|法郎|倍|岁|歲|人|个|個|件|次|番|本)', body)]

    def allowed_boundary(offset: int) -> bool:
        if any((start < offset < end for start, end in term_spans)):
            return False
        if any((start < offset < end for start, end in ascii_spans)):
            return False
        if any((start < offset < end for start, end in numeric_unit_spans)):
            return False
        return True
    chosen: tuple[str, Any, bool, int] | None = None
    current_lines = before.split('\n')
    row_candidates = [target_rows] if fixed_rows and target_rows <= MAX_ROWS and (target_rows >= min_rows) else [] if fixed_rows else list(range(min(target_rows, MAX_ROWS), min_rows - 1, -1))
    for rows in row_candidates:
        for char_fallback in (False,):
            atoms, word_boundaries = tokenized_atoms(body, char_fallback=char_fallback)
            if len(atoms) < rows:
                continue

            def boundary_cost(prefix: str, suffix: str) -> tuple[int, int, int] | None:
                offset = len(prefix)
                if not allowed_boundary(offset):
                    return None
                kind = boundary_class(prefix, suffix, word_boundary=offset in word_boundaries)
                return BOUNDARY_COSTS.get(kind) if kind else None

            def measure(raw_line: str) -> float:
                return rendered_width(raw_line, metrics)

            def span_valid(raw_line: str, _row: int) -> bool:
                return row_is_valid(raw_line, metrics, row_count=rows, row_index=_row, line_width_limit=line_width_limit, structural_space_guard=structural_space_guard)
            if len(current_lines) == rows:
                baseline_lines = current_lines
            else:
                baseline_lines = [''.join(atoms)] + [''] * (rows - 1)
            try:
                tie_break = 'preserve' if len(current_lines) == rows else 'latest'
                plan = plan_wrap([''] * rows, baseline_lines, atoms, measure, boundary_cost, line_width_limit, tolerance=1e-06, span_valid=span_valid, tie_break=tie_break)
            except ValueError:
                plan = None
            if plan is not None:
                chosen = (''.join(plan.lines), plan, char_fallback, rows)
                break
        if chosen is not None:
            break
    if chosen is None:
        return None
    after, plan, char_fallback, rows = chosen
    after = '\n'.join(plan.lines)
    if after.replace('\n', '') != body:
        raise ValueError('planner changed flattened text')
    if len(after.split('\n')) != rows:
        raise ValueError('planner produced an unexpected row count')
    before_tokens = token_sequence(before)
    after_tokens = token_sequence(after)
    if before_tokens != after_tokens:
        raise ValueError('planner moved or changed a rich token')
    cuts = list(plan.cuts)
    tier_counts: Counter[str] = Counter()
    for cut in cuts:
        kind = boundary_class(body[:cut], body[cut:], word_boundary=True)
        tier_counts[kind or 'unclassified'] += 1
    detail = {'rows_before': len(current_lines), 'rows_after': rows, 'visible_characters': visible_count(body), 'widths_em': [round(value, 3) for value in plan.widths], 'cuts': cuts, 'boundary_tiers': dict(sorted(tier_counts.items())), 'used_character_fallback': char_fallback, 'flattened_sha256': sha256(body.encode('utf-8')), 'tokens_preserved': True}
    return (after, detail)

def manual_layout_detail(before: str, after: str, metrics: FontMetrics, line_width_limit: float) -> dict[str, Any]:
    body = normalized_body(before)
    if after.replace('\n', '') != body:
        raise ValueError('manual wrap override changed flattened text')
    if token_sequence(before) != token_sequence(after):
        raise ValueError('manual wrap override changed tokens')
    lines = after.split('\n')
    widths = [rendered_width(line, metrics) for line in lines]
    if len(lines) > MAX_ROWS:
        raise ValueError('manual wrap override exceeds observed row maximum')
    for index, line in enumerate(lines):
        if not row_is_valid(line, metrics, row_count=len(lines), row_index=index, line_width_limit=line_width_limit, structural_space_guard=False):
            raise ValueError(f'manual wrap override has invalid row {index}: {line!r}')
    cuts: list[int] = []
    offset = 0
    for line in lines[:-1]:
        offset += len(line)
        cuts.append(offset)
    tiers: Counter[str] = Counter()
    for cut in cuts:
        kind = boundary_class(body[:cut], body[cut:], word_boundary=True)
        tiers[kind or 'unclassified'] += 1
    return {'rows_before': source_row_count(before), 'rows_after': len(lines), 'visible_characters': visible_count(body), 'widths_em': [round(width, 3) for width in widths], 'cuts': cuts, 'boundary_tiers': dict(sorted(tiers.items())), 'used_character_fallback': False, 'flattened_sha256': sha256(body.encode('utf-8')), 'tokens_preserved': True}

def source_row_count(value: str) -> int:
    return value.count('\n') + 1

def plan_mainline(baseline_data: bytes, original_rows: dict[int, dict[str, Any]], target_metrics: FontMetrics, protected_terms: list[str], source_width_limit: float) -> tuple[bytes, dict[str, Any]]:
    env, obj, rows = V104.load_main_data(baseline_data)
    changed: list[dict[str, Any]] = []
    evaluated_long = 0
    skipped_short = 0
    unchanged_fit = 0
    fallback_count = 0
    retained_no_safe_alternative: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    line_counts_before: Counter[str] = Counter()
    line_counts_after: Counter[str] = Counter()
    special_break_examples: list[dict[str, Any]] = []
    for sid in range(2, 65):
        if sid not in rows or sid not in original_rows:
            continue
        current_values = rows[sid]['text']
        source_values = original_rows[sid]['text']
        if len(current_values) != len(source_values):
            raise ValueError(f'mainline array length differs at scenario {sid}')
        for index, (before, source) in enumerate(zip(current_values, source_values)):
            if not isinstance(before, str) or not before.strip():
                continue
            if not isinstance(source, str) or not source.strip():
                continue
            if '\r' in before or '\x0c' in before:
                unresolved.append({'scenarioID': sid, 'text_index': index, 'reason': 'hard control'})
                continue
            source_rows = source_row_count(source)
            current_rows = source_row_count(before)
            body = normalized_body(before)
            count = visible_count(body)
            widths_before = [rendered_width(line, target_metrics) for line in before.split('\n')]
            line_counts_before[f'{source_rows}->{current_rows}'] += 1
            if count <= REVIEW_THRESHOLD and max(widths_before, default=0.0) <= source_width_limit:
                skipped_short += 1
                line_counts_after[f'{source_rows}->{current_rows}'] += 1
                continue
            if count > REVIEW_THRESHOLD:
                evaluated_long += 1
            width_rows = max(1, math.ceil(rendered_width(body, target_metrics) / source_width_limit - 1e-09))
            requested_rows = min(MAX_ROWS, max(current_rows, width_rows))
            if requested_rows == 1:
                unchanged_fit += 1
                line_counts_after[f'{source_rows}->{current_rows}'] += 1
                continue
            planned = make_wrap_plan(before, requested_rows, target_metrics, protected_terms, line_width_limit=source_width_limit)
            if planned is None:
                if max(widths_before, default=0.0) <= source_width_limit:
                    retained_no_safe_alternative.append({'scenarioID': sid, 'text_index': index, 'source_rows': source_rows, 'current_rows': current_rows, 'visible_characters': count, 'widths_em': [round(width, 3) for width in widths_before], 'reason': 'current rows fit; no better legal semantic break', 'text': before})
                else:
                    unresolved.append({'scenarioID': sid, 'text_index': index, 'source_rows': source_rows, 'current_rows': current_rows, 'requested_rows': requested_rows, 'visible_characters': count, 'width_em': round(rendered_width(body, target_metrics), 3), 'reason': 'no legal plan and current row exceeds source width', 'text': before})
                line_counts_after[f'{source_rows}->{current_rows}'] += 1
                continue
            after, detail = planned
            if max(detail['widths_em'], default=0.0) > source_width_limit + 1e-06:
                unresolved.append({'scenarioID': sid, 'text_index': index, 'reason': 'width over observed source limit', 'widths_em': detail['widths_em']})
                line_counts_after[f'{source_rows}->{current_rows}'] += 1
                continue
            line_counts_after[f"{source_rows}->{detail['rows_after']}"] += 1
            if detail['used_character_fallback']:
                fallback_count += 1
            if after == before:
                unchanged_fit += 1
                continue
            rows[sid]['text'][index] = after
            entry = {'scenarioID': sid, 'text_index': index, 'source_rows': source_rows, 'before': before, 'after': after, **detail}
            changed.append(entry)
            if any(('ellipsis' in key or 'dash' in key for key in detail['boundary_tiers'])):
                special_break_examples.append({'scenarioID': sid, 'text_index': index, 'before': before, 'after': after, 'boundary_tiers': detail['boundary_tiers']})
    _, _, baseline_targets = V104.load_main_data(baseline_data)
    changed_by_selector = {(record['scenarioID'], record['text_index']): record for record in changed}
    for selector, after in MANUAL_LAYOUT_OVERRIDES.items():
        sid, index = selector
        before = baseline_targets[sid]['text'][index]
        if not isinstance(before, str):
            raise ValueError(f'manual override selector is not text: {sid}/{index}')
        source_rows = source_row_count(original_rows[sid]['text'][index])
        previous = changed_by_selector.pop(selector, None)
        old_output_rows = previous['rows_after'] if previous else source_row_count(before)
        old_key = f'{source_rows}->{old_output_rows}'
        line_counts_after[old_key] -= 1
        if line_counts_after[old_key] <= 0:
            del line_counts_after[old_key]
        retained_no_safe_alternative = [record for record in retained_no_safe_alternative if (record['scenarioID'], record['text_index']) != selector]
        detail = manual_layout_detail(before, after, target_metrics, source_width_limit)
        new_key = f"{source_rows}->{detail['rows_after']}"
        line_counts_after[new_key] += 1
        if old_output_rows > 1 and detail['rows_after'] == 1:
            unchanged_fit += 1
        rows[sid]['text'][index] = after
        if after != before:
            changed_by_selector[selector] = {'scenarioID': sid, 'text_index': index, 'source_rows': source_rows, 'before': before, 'after': after, **detail}
    changed = sorted(changed_by_selector.values(), key=lambda record: (record['scenarioID'], record['text_index']))
    special_break_examples = [{'scenarioID': record['scenarioID'], 'text_index': record['text_index'], 'before': record['before'], 'after': record['after'], 'boundary_tiers': record['boundary_tiers']} for record in changed if any(('ellipsis' in key or 'dash' in key for key in record['boundary_tiers']))]
    old_script = V104.get_asset_text(obj)
    parsed = json.loads(old_script)
    target_map = {int(row['scenarioID']): row for row in parsed['target']}
    for record in changed:
        target_map[record['scenarioID']]['text'][record['text_index']] = record['after']
    updated = V104.retain_json_format(parsed, old_script)
    tree = obj.read_typetree()
    tree['m_Script'] = V104.encode_script_like(tree['m_Script'], updated)
    obj.save_typetree(tree)
    output = V104.dump_unity_payload(env, PLAN_BUILD_DIR / 'scenario01')
    return (output, {'visible_records': sum((1 for sid in range(2, 65) for value in rows[sid]['text'] if isinstance(value, str) and value.strip())), 'long_pages_evaluated_over_15_visible_characters': evaluated_long, 'short_pages_retained_without_forced_reflow': skipped_short, 'single_row_pages_that_fit': unchanged_fit, 'changed_records': len(changed), 'character_level_fallback_records': fallback_count, 'retained_without_safe_alternative': retained_no_safe_alternative, 'line_pair_counts_before': dict(sorted(line_counts_before.items())), 'line_pair_counts_after': dict(sorted(line_counts_after.items())), 'unresolved': unresolved, 'special_punctuation_breaks': special_break_examples, 'records': changed, 'output_sha256': sha256(output)})

def load_aoc_sources() -> dict[str, Any]:
    return json.loads(SOURCE_AOC_PATH.read_text(encoding='utf-8-sig'))

def plan_aoc(baseline_members: dict[str, bytes], sources: dict[str, Any], target_metrics: FontMetrics, protected_terms: list[str], source_width_limit: float) -> tuple[dict[str, bytes], dict[str, Any]]:
    output_members: dict[str, bytes] = {}
    per_bundle: dict[str, Any] = {}
    for bundle in sources['bundles']:
        bundle_name = bundle['name']
        member = SCENARIO_ROOT + bundle_name
        env = UnityPy.load(baseline_members[member])
        objects = {obj.peek_name(): obj for obj in env.objects if obj.type.name == 'TextAsset'}
        data_obj = objects['ScenarioData']
        original_json = V104.get_asset_text(data_obj)
        data = json.loads(original_json)
        target_map = {int(row['scenarioID']): row for row in data['target']}
        scenariolist = json.loads(V104.get_asset_text(objects['scenariolist']))
        script_names = {int(value): key for key, value in zip(scenariolist['keys'], scenariolist['values'])}
        script_states: dict[str, dict[str, Any]] = {}
        for script_name in set(script_names.values()):
            if script_name not in objects:
                raise ValueError(f'AOC script TextAsset missing: {bundle_name}/{script_name}')
            script_obj = objects[script_name]
            script_text = V104.get_asset_text(script_obj)
            lines, endings = V104.split_physical_lines(script_text)
            script_states[script_name] = {'object': script_obj, 'text': script_text, 'lines': lines, 'endings': endings, 'touched': set()}
        changed: list[dict[str, Any]] = []
        evaluated_long = 0
        skipped_short = 0
        single_row_fit = 0
        fallback_count = 0
        retained_no_safe_alternative: list[dict[str, Any]] = []
        unresolved: list[dict[str, Any]] = []
        before_rows: Counter[str] = Counter()
        after_rows: Counter[str] = Counter()
        source_scripts = {int(s['scenario_id']): s for s in bundle['scenarios']}
        for scenario in bundle['scenarios']:
            sid = int(scenario['scenario_id'])
            if sid not in target_map:
                raise ValueError(f'AOC scenario data missing: {bundle_name}/{sid}')
            script_name = scenario['script_asset']
            if script_names.get(sid) != script_name:
                raise ValueError(f'AOC script mapping changed: {bundle_name}/{sid}')
            target = target_map[sid]
            state = script_states[script_name]
            lines = state['lines']
            for source_row in scenario['source_rows']:
                if not source_row['visible'] or not source_row['source_text']:
                    continue
                index = int(source_row['index'])
                if index >= len(target['text']):
                    raise ValueError(f'AOC text selector missing: {sid}/{index}')
                before = target['text'][index]
                source_rows = source_row_count(source_row['source_text'])
                current_rows = source_row_count(before)
                before_rows[f'{source_rows}->{current_rows}'] += 1
                if source_rows != current_rows:
                    raise ValueError(f'AOC baseline row count differs before planning at {sid}/{index}')
                body = normalized_body(before)
                count = visible_count(body)
                line_start = int(source_row['line_start'])
                name_offset = 1 if source_row.get('source_talk_name') else 0
                positions = list(range(line_start + name_offset, line_start + name_offset + source_rows))
                current_lines = before.split('\n')
                if [lines[position] for position in positions] != current_lines:
                    raise ValueError(f'AOC script/data mirror mismatch before edit at {sid}/{index}')
                widths_before = [rendered_width(line, target_metrics) for line in current_lines]
                if count <= REVIEW_THRESHOLD and max(widths_before, default=0.0) <= source_width_limit:
                    skipped_short += 1
                    after_rows[f'{source_rows}->{current_rows}'] += 1
                    continue
                if count > REVIEW_THRESHOLD:
                    evaluated_long += 1
                body_width = rendered_width(body, target_metrics)
                width_rows = max(1, math.ceil(body_width / source_width_limit - 1e-09))
                requested_rows = max(current_rows, width_rows)
                if requested_rows > MAX_ROWS:
                    unresolved.append({'scenarioID': sid, 'text_index': index, 'reason': 'would exceed source three-row maximum', 'body_width_em': round(body_width, 3)})
                    after_rows[f'{source_rows}->{current_rows}'] += 1
                    continue
                if requested_rows == current_rows == 1:
                    single_row_fit += 1
                    after_rows[f'{source_rows}->{current_rows}'] += 1
                    continue
                if requested_rows != current_rows:
                    unresolved.append({'scenarioID': sid, 'text_index': index, 'reason': 'AOC row count change would alter script line indexes', 'current_rows': current_rows, 'required_rows': requested_rows})
                    after_rows[f'{source_rows}->{current_rows}'] += 1
                    continue
                has_structural_indent = any((line.startswith('\u3000') for line in current_lines[1:]))
                planned = make_wrap_plan(before, requested_rows, target_metrics, protected_terms, line_width_limit=source_width_limit, structural_space_guard=has_structural_indent, fixed_rows=True)
                if planned is None:
                    if max(widths_before, default=0.0) <= source_width_limit:
                        retained_no_safe_alternative.append({'scenarioID': sid, 'text_index': index, 'rows': current_rows, 'widths_em': [round(width, 3) for width in widths_before], 'reason': 'current rows fit; no better legal semantic break while preserving physical line indexes', 'text': before})
                    else:
                        unresolved.append({'scenarioID': sid, 'text_index': index, 'reason': 'no legal plan and current row exceeds source width; original layout retained', 'text': before})
                    after_rows[f'{source_rows}->{current_rows}'] += 1
                    continue
                after, detail = planned
                if len(after.split('\n')) != current_rows:
                    raise ValueError('AOC reflow changed physical script line count')
                if max(detail['widths_em'], default=0.0) > source_width_limit + 1e-06:
                    unresolved.append({'scenarioID': sid, 'text_index': index, 'reason': 'width over observed source limit', 'widths_em': detail['widths_em']})
                    after_rows[f'{source_rows}->{current_rows}'] += 1
                    continue
                if detail['used_character_fallback']:
                    fallback_count += 1
                after_rows[f"{source_rows}->{detail['rows_after']}"] += 1
                if after == before:
                    continue
                new_lines = after.split('\n')
                if len(new_lines) != len(positions):
                    raise ValueError(f'AOC physical line count changed at {sid}/{index}')
                for position, new_line in zip(positions, new_lines):
                    lines[position] = new_line
                    state['touched'].add(position)
                target['text'][index] = after
                changed.append({'scenarioID': sid, 'text_index': index, 'source_rows': source_rows, 'before': before, 'after': after, **detail})
            target['scriptText_Line'] = list(lines)
            target['scriptText'] = ''.join((line + ending for line, ending in zip(lines, state['endings'])))
        for script_name, state in script_states.items():
            final_script = ''.join((line + ending for line, ending in zip(state['lines'], state['endings'])))
            if final_script != target_map[next((sid for sid, name in script_names.items() if name == script_name))]['scriptText']:
                raise ValueError(f'AOC mirror mismatch before save: {bundle_name}/{script_name}')
            V104.set_asset_text(state['object'], final_script)
        updated_json = V104.retain_json_format(data, original_json)
        tree = data_obj.read_typetree()
        tree['m_Script'] = V104.encode_script_like(tree['m_Script'], updated_json)
        data_obj.save_typetree(tree)
        output_path = PLAN_BUILD_DIR / bundle_name
        if changed:
            payload = V104.dump_unity_payload(env, output_path / bundle_name)
        else:
            payload = baseline_members[member]
        output_members[member] = payload
        per_bundle[bundle_name] = {'visible_records': sum((1 for scenario in bundle['scenarios'] for row in scenario['source_rows'] if row['visible'] and row['source_text'])), 'long_pages_evaluated_over_15_visible_characters': evaluated_long, 'short_pages_retained_without_forced_reflow': skipped_short, 'single_row_pages_that_fit': single_row_fit, 'changed_records': len(changed), 'character_level_fallback_records': fallback_count, 'retained_without_safe_alternative': retained_no_safe_alternative, 'line_pair_counts_before': dict(sorted(before_rows.items())), 'line_pair_counts_after': dict(sorted(after_rows.items())), 'unresolved': unresolved, 'records': changed, 'output_sha256': sha256(payload)}
    return (output_members, {'visible_records': sum((value['visible_records'] for value in per_bundle.values())), 'long_pages_evaluated_over_15_visible_characters': sum((value['long_pages_evaluated_over_15_visible_characters'] for value in per_bundle.values())), 'short_pages_retained_without_forced_reflow': sum((value['short_pages_retained_without_forced_reflow'] for value in per_bundle.values())), 'single_row_pages_that_fit': sum((value['single_row_pages_that_fit'] for value in per_bundle.values())), 'changed_records': sum((value['changed_records'] for value in per_bundle.values())), 'character_level_fallback_records': sum((value['character_level_fallback_records'] for value in per_bundle.values())), 'retained_without_safe_alternative': sum((len(value['retained_without_safe_alternative']) for value in per_bundle.values())), 'bundles': per_bundle})

def calculate_source_width_limit(original_rows: dict[int, dict[str, Any]], original_font: FontMetrics) -> tuple[float, dict[str, Any]]:
    stats = source_metrics(original_rows, original_font)
    observed = float(stats['maximum_observed_line_width_em_without_continuation_indent'])
    limit = math.ceil(observed * 2) / 2
    if limit <= 0:
        raise ValueError('invalid source-derived width limit')
    stats['line_width_limit_em'] = limit
    return (limit, stats)

def prepare_plan() -> dict[str, Any]:
    for path in (BASELINE_ZIP, ORIGINAL_MAIN, ORIGINAL_FONT, SOURCE_AOC_PATH):
        if not path.is_file():
            raise FileNotFoundError(path)
    baseline_sha = sha256(BASELINE_ZIP.read_bytes())
    if baseline_sha != EXPECTED_BASELINE_SHA:
        raise ValueError('accepted v1.0.6 baseline hash changed')
    original_rows = V104.get_original_main()
    aoc_sources = load_aoc_sources()
    with zipfile.ZipFile(BASELINE_ZIP, 'r') as archive:
        if archive.testzip() is not None:
            raise ValueError('v1.0.6 ZIP CRC test failed')
        baseline_members = {name: archive.read(name) for name in archive.namelist()}
    if MAIN_MEMBER not in baseline_members or FONT_MEMBER not in baseline_members or RESOURCES_MEMBER not in baseline_members:
        raise ValueError('baseline package lacks required Switch members')
    target_metrics = FontMetrics(baseline_members[FONT_MEMBER], 'FOT-TsukuBMinPr6-D SDF')
    original_metrics = FontMetrics(ORIGINAL_FONT.read_bytes(), 'FOT-TsukuBMinPr6-D SDF')
    source_width_limit, source_stats = calculate_source_width_limit(original_rows, original_metrics)
    if source_stats['maximum_observed_rows'] != 3:
        raise ValueError('source row limit differs from the observed three-row maximum')
    _, main_obj, _ = V104.load_main_data(baseline_members[MAIN_MEMBER])
    main_data = json.loads(V104.get_asset_text(main_obj))
    main_targets = {int(row['scenarioID']): row for row in main_data['target']}
    terms = build_known_terms(main_targets, aoc_sources, baseline_members[RESOURCES_MEMBER])
    wrap_merge_overrides = json.loads(WRAP_MERGE_PATH.read_text(encoding='utf-8-sig'))
    if wrap_merge_overrides.get('baseline_sha256') != baseline_sha:
        raise ValueError('wrap-merge review belongs to another baseline')
    merge_values = wrap_merge_overrides.get('merges')
    if not isinstance(merge_values, dict):
        raise ValueError('wrap-merge review has no selector map')
    MANUAL_LAYOUT_OVERRIDES.update({tuple((int(part) for part in selector.split('/'))): text for selector, text in merge_values.items()})
    if PLAN_BUILD_DIR.exists():
        raise FileExistsError(PLAN_BUILD_DIR)
    PLAN_BUILD_DIR.mkdir()
    main_payload, main_plan = plan_mainline(baseline_members[MAIN_MEMBER], original_rows, target_metrics, terms, source_width_limit)
    aoc_payloads, aoc_plan = plan_aoc(baseline_members, aoc_sources, target_metrics, terms, source_width_limit)
    main_changed = {(record['scenarioID'], record['text_index']): record for record in main_plan['records']}
    aoc_changed = {(record['scenarioID'], record['text_index']): record for bundle in aoc_plan['bundles'].values() for record in bundle['records']}
    plan = _ptp_config.value('text_mapping_08d53c77c2')
    PLAN_PATH.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return plan

def create_package(baseline_members: dict[str, bytes], replacements: dict[str, bytes], source_width_limit: float) -> dict[str, Any]:
    if OUTPUT_ZIP.exists():
        raise FileExistsError(OUTPUT_ZIP)
    readme = _ptp_config.value('text_data_074da2fdc2')
    docs = f"# 补译与排版说明\n\n- 版本：v1.0.7；以已验收的 v1.0.6 为基线，复核主线句中断点并统一中文界面资源为简体中文，目标 Title ID 为 `{TITLE_ID}{_ptp_config.value('text_data_4e7ec6d740')}{source_width_limit:.1f}{_ptp_config.value('text_data_6c88ef1767')}"
    manifest_lines = [line.split('  ', 1)[1] for line in baseline_members['SHA256SUMS.txt'].decode('utf-8').splitlines() if line.strip()]
    if len(manifest_lines) != 7:
        raise ValueError('v1.0.6 runtime manifest does not have seven members')
    manifest = {name: sha256(replacements.get(name, baseline_members[name])) for name in manifest_lines}
    package_replacements = {**replacements, 'README_简体中文补丁.md': readme.encode('utf-8'), 'docs/补译与排版说明.md': docs.encode('utf-8'), 'SHA256SUMS.txt': ''.join((f'{manifest[name]}  {name}\n' for name in sorted(manifest))).encode('utf-8')}
    with zipfile.ZipFile(BASELINE_ZIP, 'r') as old:
        infos = old.infolist()
        names = [info.filename for info in infos]
        if len(names) != len(set(names)):
            raise ValueError('v1.0.6 ZIP contains duplicate paths')
        with zipfile.ZipFile(OUTPUT_ZIP, 'w', allowZip64=True) as new:
            for info in infos:
                payload = package_replacements.get(info.filename)
                if payload is None:
                    payload = old.read(info.filename)
                new.writestr(info, payload)
    if READBACK_DIR.exists():
        raise FileExistsError(READBACK_DIR)
    READBACK_DIR.mkdir()
    with zipfile.ZipFile(OUTPUT_ZIP, 'r') as archive:
        if archive.testzip() is not None:
            raise ValueError('v1.0.7 ZIP CRC test failed')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('v1.0.7 ZIP contains duplicate members')
        if set(names) != set(baseline_members):
            raise ValueError('v1.0.7 ZIP member set differs from v1.0.6')
        for name, digest in manifest.items():
            if sha256(archive.read(name)) != digest:
                raise ValueError(f'v1.0.7 manifest mismatch: {name}')
        for name, payload in baseline_members.items():
            if name in package_replacements:
                continue
            if archive.read(name) != payload:
                raise ValueError(f'untouched member changed: {name}')
        readback_payloads = {}
        for member in replacements:
            target_path = READBACK_DIR / member.replace('/', '\\')
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(archive.read(member))
            if sha256(target_path.read_bytes()) != sha256(replacements[member]):
                raise ValueError(f'package readback hash mismatch: {member}')
            readback_payloads[member] = target_path.read_bytes()
    return {'artifact': str(OUTPUT_ZIP), 'artifact_size_bytes': OUTPUT_ZIP.stat().st_size, 'artifact_sha256': sha256(OUTPUT_ZIP.read_bytes()), 'zip_crc': 'passed', 'duplicate_members': 0, 'member_set_preserved': True, 'untouched_members_byte_identical': True, 'manifest_entries': len(manifest), 'readback_payloads': readback_payloads}

def verify_patched_texts(readback_payloads: dict[str, bytes], baseline_members: dict[str, bytes], plan: dict[str, Any], source_width_limit: float) -> dict[str, Any]:
    _, baseline_main_obj, _ = V104.load_main_data(baseline_members[MAIN_MEMBER])
    expected_main_data = json.loads(V104.get_asset_text(baseline_main_obj))
    _, main_obj, main_targets = V104.load_main_data(readback_payloads[MAIN_MEMBER])
    patched_main_data = json.loads(V104.get_asset_text(main_obj))
    expected_main_targets = {int(row['scenarioID']): row for row in expected_main_data['target']}
    for record in plan['mainline']['records']:
        expected_main_targets[record['scenarioID']]['text'][record['text_index']] = record['after']
    if patched_main_data != expected_main_data:
        raise ValueError('mainline fields or arrays changed outside planned soft wraps')
    source_main = V104.get_original_main()
    main_map = main_targets
    main_changed = plan['mainline']['records']
    main_changed_keys = {(record['scenarioID'], record['text_index']) for record in main_changed}
    main_verified = 0
    for record in main_changed:
        value = main_map[record['scenarioID']]['text'][record['text_index']]
        if value != record['after']:
            raise ValueError(f"mainline readback differs at {record['scenarioID']}/{record['text_index']}")
        if value.replace('\n', '') != record['before'].replace('\n', ''):
            raise ValueError(f"mainline flattened text changed at {record['scenarioID']}/{record['text_index']}")
        if token_sequence(value) != token_sequence(record['before']):
            raise ValueError(f"mainline tokens changed at {record['scenarioID']}/{record['text_index']}")
        main_verified += 1
    target_font = FontMetrics(baseline_members[FONT_MEMBER], 'FOT-TsukuBMinPr6-D SDF')
    max_main_rows = 0
    max_main_width = 0.0
    line_starts_bad = 0
    line_ends_open = 0
    changed_line_edge_errors = 0
    after_source_mismatch: Counter[str] = Counter()
    for sid in range(2, 65):
        target = main_map.get(sid)
        source = source_main.get(sid)
        if not target or not source:
            continue
        for text_index, (before, value) in enumerate(zip(source['text'], target['text'])):
            if not isinstance(value, str) or not value.strip():
                continue
            source_rows = source_row_count(before)
            rows = value.split('\n')
            after_source_mismatch[f'{source_rows}->{len(rows)}'] += 1
            max_main_rows = max(max_main_rows, len(rows))
            if len(rows) > MAX_ROWS:
                raise ValueError(f'mainline exceeds {MAX_ROWS} rows: {sid}')
            for row_index, row in enumerate(rows):
                width = rendered_width(row, target_font)
                max_main_width = max(max_main_width, width)
                if width > source_width_limit + 1e-06:
                    raise ValueError(f'mainline width over limit {sid}: {width:.3f}')
                surface = visible_surface(row)
                if row_index > 0 and surface.lstrip() and (surface.lstrip()[0] in LINE_START_MARKS):
                    line_starts_bad += 1
                    if (sid, text_index) in main_changed_keys:
                        changed_line_edge_errors += 1
                if surface.rstrip() and surface.rstrip()[-1] in OPENING_MARKS:
                    line_ends_open += 1
                    if (sid, text_index) in main_changed_keys:
                        changed_line_edge_errors += 1
    if changed_line_edge_errors:
        raise ValueError('mainline reflow introduced forbidden punctuation at a line edge')
    aoc_sources = load_aoc_sources()
    aoc_changed = {(record['scenarioID'], record['text_index']): record for bundle in plan['aoc']['bundles'].values() for record in bundle['records']}
    aoc_verified = 0
    aoc_visible = 0
    aoc_max_rows = 0
    aoc_max_width = 0.0
    aoc_punctuation_errors = 0
    aoc_changed_line_edge_errors = 0
    aoc_bundle_semantic_checks = 0
    for bundle in aoc_sources['bundles']:
        member = SCENARIO_ROOT + bundle['name']
        baseline_env = UnityPy.load(baseline_members[member])
        env = UnityPy.load(readback_payloads[member])
        baseline_assets = {obj.peek_name(): obj for obj in baseline_env.objects if obj.type.name == 'TextAsset'}
        assets = {obj.peek_name(): obj for obj in env.objects if obj.type.name == 'TextAsset'}
        if set(assets) != set(baseline_assets):
            raise ValueError(f"AOC TextAsset set changed: {bundle['name']}")
        baseline_data = json.loads(V104.get_asset_text(baseline_assets['ScenarioData']))
        expected_data = copy.deepcopy(baseline_data)
        data = json.loads(V104.get_asset_text(assets['ScenarioData']))
        target_map = {int(row['scenarioID']): row for row in data['target']}
        expected_target_map = {int(row['scenarioID']): row for row in expected_data['target']}
        scriptlist = json.loads(V104.get_asset_text(baseline_assets['scenariolist']))
        script_names = {int(value): key for key, value in zip(scriptlist['keys'], scriptlist['values'])}
        baseline_script_states: dict[str, dict[str, Any]] = {}
        for script_name in set(script_names.values()):
            baseline_text = V104.get_asset_text(baseline_assets[script_name])
            lines, endings = V104.split_physical_lines(baseline_text)
            baseline_script_states[script_name] = {'lines': list(lines), 'endings': endings}
        bundle_records = plan['aoc']['bundles'][bundle['name']]['records']
        bundle_changed = {(record['scenarioID'], record['text_index']): record for record in bundle_records}
        for scenario in bundle['scenarios']:
            sid = int(scenario['scenario_id'])
            script_name = scenario['script_asset']
            state = baseline_script_states[script_name]
            for source_row in scenario['source_rows']:
                if not source_row['visible'] or not source_row['source_text']:
                    continue
                index = int(source_row['index'])
                record = bundle_changed.get((sid, index))
                if record is None:
                    continue
                expected_target_map[sid]['text'][index] = record['after']
                source_rows = source_row_count(source_row['source_text'])
                line_start = int(source_row['line_start'])
                name_offset = 1 if source_row.get('source_talk_name') else 0
                positions = list(range(line_start + name_offset, line_start + name_offset + source_rows))
                if [state['lines'][position] for position in positions] != record['before'].split('\n'):
                    raise ValueError(f"AOC baseline selector mismatch: {bundle['name']}/{sid}/{index}")
                for position, line in zip(positions, record['after'].split('\n')):
                    state['lines'][position] = line
        for scenario in bundle['scenarios']:
            sid = int(scenario['scenario_id'])
            state = baseline_script_states[scenario['script_asset']]
            expected_target_map[sid]['scriptText_Line'] = list(state['lines'])
            expected_target_map[sid]['scriptText'] = ''.join((line + ending for line, ending in zip(state['lines'], state['endings'])))
        if data != expected_data:
            raise ValueError(f"AOC ScenarioData fields or arrays changed outside planned soft wraps: {bundle['name']}")
        for script_name, state in baseline_script_states.items():
            expected_script = ''.join((line + ending for line, ending in zip(state['lines'], state['endings'])))
            if V104.get_asset_text(assets[script_name]) != expected_script:
                raise ValueError(f"AOC script changed outside planned soft wraps: {bundle['name']}/{script_name}")
        script_asset_names = set(script_names.values())
        for asset_name in set(assets) - script_asset_names - {'ScenarioData'}:
            if V104.get_asset_text(assets[asset_name]) != V104.get_asset_text(baseline_assets[asset_name]):
                raise ValueError(f"unrelated AOC TextAsset changed: {bundle['name']}/{asset_name}")
        if V104.get_asset_text(assets['scenariolist']) != V104.get_asset_text(baseline_assets['scenariolist']):
            raise ValueError(f"AOC scenariolist changed: {bundle['name']}")
        aoc_bundle_semantic_checks += 1
        for scenario in bundle['scenarios']:
            sid = int(scenario['scenario_id'])
            target = target_map[sid]
            script = V104.get_asset_text(assets[scenario['script_asset']])
            if script.splitlines() != target['scriptText_Line']:
                raise ValueError(f"AOC physical line mirror differs: {bundle['name']}/{sid}")
            if script != target['scriptText']:
                raise ValueError(f"AOC raw script mirror differs: {bundle['name']}/{sid}")
            for row in scenario['source_rows']:
                if not row['visible'] or not row['source_text']:
                    continue
                index = int(row['index'])
                value = target['text'][index]
                aoc_visible += 1
                change = aoc_changed.get((sid, index))
                if change:
                    if value != change['after']:
                        raise ValueError(f"AOC readback differs at {bundle['name']}/{sid}/{index}")
                    if value.replace('\n', '') != change['before'].replace('\n', ''):
                        raise ValueError(f"AOC flattened text changed at {bundle['name']}/{sid}/{index}")
                    if token_sequence(value) != token_sequence(change['before']):
                        raise ValueError(f"AOC token changed at {bundle['name']}/{sid}/{index}")
                    aoc_verified += 1
                expected_rows = source_row_count(row['source_text'])
                lines = value.split('\n')
                if len(lines) > MAX_ROWS:
                    raise ValueError('AOC row count exceeds the source three-row maximum')
                if len(lines) != expected_rows:
                    raise ValueError(f"AOC row count differs from source at {bundle['name']}/{sid}/{index}")
                aoc_max_rows = max(aoc_max_rows, len(lines))
                for row_index, line in enumerate(lines):
                    width = rendered_width(line, target_font)
                    aoc_max_width = max(aoc_max_width, width)
                    if width > source_width_limit + 1e-06:
                        raise ValueError(f"AOC width over limit at {bundle['name']}/{sid}/{index}: {width:.3f}")
                    surface = visible_surface(line)
                    if row_index > 0 and surface.lstrip() and (surface.lstrip()[0] in LINE_START_MARKS):
                        aoc_punctuation_errors += 1
                        if change:
                            aoc_changed_line_edge_errors += 1
                    if surface.rstrip() and surface.rstrip()[-1] in OPENING_MARKS:
                        aoc_punctuation_errors += 1
                        if change:
                            aoc_changed_line_edge_errors += 1
    if aoc_verified != sum((len(bundle['records']) for bundle in plan['aoc']['bundles'].values())):
        raise ValueError('AOC changed-record readback count differs')
    if aoc_changed_line_edge_errors:
        raise ValueError(f'AOC reflow introduced {aoc_changed_line_edge_errors} forbidden punctuation line edges')
    if max_main_rows > MAX_ROWS or aoc_max_rows > MAX_ROWS:
        raise ValueError('rendered text exceeds source-observed maximum row count')
    return {'mainline': {'changed_records_read_back': main_verified, 'visible_records_checked': 29377, 'maximum_rows_after': max_main_rows, 'maximum_line_width_em_after': round(max_main_width, 3), 'source_row_pair_counts_after': dict(sorted(after_source_mismatch.items())), 'line_start_punctuation_errors': line_starts_bad, 'line_end_opening_punctuation_errors': line_ends_open, 'changed_record_line_edge_errors': changed_line_edge_errors}, 'aoc': {'changed_records_read_back': aoc_verified, 'visible_records_checked': aoc_visible, 'maximum_rows_after': aoc_max_rows, 'maximum_line_width_em_after': round(aoc_max_width, 3), 'bundle_semantic_checks': aoc_bundle_semantic_checks, 'punctuation_line_edge_errors': aoc_punctuation_errors, 'changed_record_line_edge_errors': aoc_changed_line_edge_errors}}

def build_from_plan(plan: dict[str, Any]) -> dict[str, Any]:
    if plan.get('result') != 'planned' or plan.get('version') != 'v1.0.7':
        raise ValueError('invalid v1.0.7 layout plan')
    if plan.get('planner_sha256') != sha256(Path(__file__).read_bytes()):
        raise ValueError('planner script changed after layout preview')
    if plan['baseline']['sha256'] != EXPECTED_BASELINE_SHA:
        raise ValueError('layout plan has a different baseline')
    if OUTPUT_ZIP.exists() or READBACK_DIR.exists():
        raise FileExistsError('v1.0.7 ZIP or readback folder already exists')
    source_width_limit = float(plan['rendering']['max_line_width_em'])
    if BUILD_DIR.exists():
        raise FileExistsError(BUILD_DIR)
    BUILD_DIR.mkdir()
    with zipfile.ZipFile(BASELINE_ZIP, 'r') as archive:
        if archive.testzip() is not None:
            raise ValueError('v1.0.6 ZIP CRC test failed')
        baseline_members = {name: archive.read(name) for name in archive.namelist()}
    replacements: dict[str, bytes] = {}
    original_rows = V104.get_original_main()
    main_data = V104.load_main_data(baseline_members[MAIN_MEMBER])
    main_env, main_obj, main_targets = main_data
    for record in plan['mainline']['records']:
        target = main_targets[record['scenarioID']]
        if target['text'][record['text_index']] != record['before']:
            raise ValueError(f"mainline plan precondition failed at {record['scenarioID']}/{record['text_index']}")
        target['text'][record['text_index']] = record['after']
    old_script = V104.get_asset_text(main_obj)
    parsed = json.loads(old_script)
    target_map = {int(row['scenarioID']): row for row in parsed['target']}
    for record in plan['mainline']['records']:
        target_map[record['scenarioID']]['text'][record['text_index']] = record['after']
    updated = V104.retain_json_format(parsed, old_script)
    tree = main_obj.read_typetree()
    tree['m_Script'] = V104.encode_script_like(tree['m_Script'], updated)
    main_obj.save_typetree(tree)
    main_payload = V104.dump_unity_payload(main_env, BUILD_DIR / 'scenario01')
    replacements[MAIN_MEMBER] = main_payload
    if sha256(main_payload) != plan['planned_payload_hashes'][MAIN_MEMBER]:
        raise ValueError(f'rebuilt mainline payload hash differs from plan: {MAIN_MEMBER}')
    aoc_sources = load_aoc_sources()
    for bundle in aoc_sources['bundles']:
        bundle_name = bundle['name']
        member = SCENARIO_ROOT + bundle_name
        records = plan['aoc']['bundles'][bundle_name]['records']
        if not records:
            replacements[member] = baseline_members[member]
            continue
        env = UnityPy.load(baseline_members[member])
        assets = {obj.peek_name(): obj for obj in env.objects if obj.type.name == 'TextAsset'}
        data_obj = assets['ScenarioData']
        raw_json = V104.get_asset_text(data_obj)
        data = json.loads(raw_json)
        targets = {int(row['scenarioID']): row for row in data['target']}
        scriptlist = json.loads(V104.get_asset_text(assets['scenariolist']))
        script_names = {int(value): key for key, value in zip(scriptlist['keys'], scriptlist['values'])}
        script_states = {}
        for script_name in set(script_names.values()):
            text = V104.get_asset_text(assets[script_name])
            lines, endings = V104.split_physical_lines(text)
            script_states[script_name] = {'object': assets[script_name], 'text': text, 'lines': lines, 'endings': endings}
        by_selector = {(row['scenarioID'], row['text_index']): row for row in records}
        for scenario in bundle['scenarios']:
            sid = int(scenario['scenario_id'])
            target = targets[sid]
            script_name = scenario['script_asset']
            state = script_states[script_name]
            lines = state['lines']
            for source_row in scenario['source_rows']:
                if not source_row['visible'] or not source_row['source_text']:
                    continue
                index = int(source_row['index'])
                record = by_selector.get((sid, index))
                if record is None:
                    continue
                if target['text'][index] != record['before']:
                    raise ValueError(f'AOC plan precondition failed at {sid}/{index}')
                if source_row_count(record['after']) != source_row_count(record['before']):
                    raise ValueError(f'AOC planned row count changed at {sid}/{index}')
                source_rows = source_row_count(source_row['source_text'])
                line_start = int(source_row['line_start'])
                name_offset = 1 if source_row.get('source_talk_name') else 0
                positions = list(range(line_start + name_offset, line_start + name_offset + source_rows))
                if [lines[pos] for pos in positions] != record['before'].split('\n'):
                    raise ValueError(f'AOC line selector precondition failed at {sid}/{index}')
                for position, line in zip(positions, record['after'].split('\n')):
                    lines[position] = line
                target['text'][index] = record['after']
            target['scriptText_Line'] = list(lines)
            target['scriptText'] = ''.join((line + ending for line, ending in zip(lines, state['endings'])))
        for script_name, state in script_states.items():
            final_script = ''.join((line + ending for line, ending in zip(state['lines'], state['endings'])))
            V104.set_asset_text(state['object'], final_script)
        updated_json = V104.retain_json_format(data, raw_json)
        tree = data_obj.read_typetree()
        tree['m_Script'] = V104.encode_script_like(tree['m_Script'], updated_json)
        data_obj.save_typetree(tree)
        replacements[member] = V104.dump_unity_payload(env, BUILD_DIR / bundle_name / bundle_name)
        if sha256(replacements[member]) != plan['planned_payload_hashes'][member]:
            raise ValueError(f'rebuilt AOC payload hash differs from plan: {member}')
    resources_payload, font_map_build = patch_ui_font_mapping(baseline_members[RESOURCES_MEMBER], baseline_members[FONT_MEMBER], BUILD_DIR / 'resources' / 'resources.assets')
    resources_payload, ui_translation_build = simplify_visible_ui_resources(resources_payload, baseline_members[FONT_MEMBER], BUILD_DIR / 'ui_resources' / 'resources.assets')
    replacements[RESOURCES_MEMBER] = resources_payload
    package = create_package(baseline_members, replacements, source_width_limit)
    verify = verify_patched_texts(package['readback_payloads'], baseline_members, plan, source_width_limit)
    font_map_readback = audit_ui_font_mapping(package['readback_payloads'][RESOURCES_MEMBER], baseline_members[FONT_MEMBER])
    ui_translation_readback_payload, ui_translation_readback = simplify_visible_ui_resources(package['readback_payloads'][RESOURCES_MEMBER], baseline_members[FONT_MEMBER], READBACK_DIR / 'ui_resources' / 'resources.assets')
    if ui_translation_readback_payload != package['readback_payloads'][RESOURCES_MEMBER]:
        raise ValueError('UI text simplification did not survive package readback')
    if package['readback_payloads'][RESOURCES_MEMBER] != resources_payload or font_map_readback['tables'] != font_map_build['tables'] or font_map_readback['available_font_assets_and_glyph_counts'] != font_map_build['available_font_assets_and_glyph_counts']:
        raise ValueError('packaged resources.assets font map differs after readback')
    report = _ptp_config.value('text_mapping_3ce4a825f0')
    if REPORT_PATH.exists():
        raise FileExistsError(REPORT_PATH)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report

def verify_existing_candidate(plan: dict[str, Any]) -> dict[str, Any]:
    if plan.get('result') != 'planned' or plan.get('version') != 'v1.0.7':
        raise ValueError('invalid v1.0.7 layout plan')
    if plan.get('planner_sha256') != sha256(Path(__file__).read_bytes()):
        raise ValueError('planner script changed after layout preview')
    if plan['baseline']['sha256'] != EXPECTED_BASELINE_SHA:
        raise ValueError('layout plan has a different baseline')
    if not OUTPUT_ZIP.is_file():
        raise FileNotFoundError(OUTPUT_ZIP)
    if REPORT_PATH.exists():
        raise FileExistsError(REPORT_PATH)
    with zipfile.ZipFile(BASELINE_ZIP, 'r') as baseline_archive:
        if baseline_archive.testzip() is not None:
            raise ValueError('v1.0.6 ZIP CRC test failed')
        baseline_members = {name: baseline_archive.read(name) for name in baseline_archive.namelist()}
    with zipfile.ZipFile(OUTPUT_ZIP, 'r') as archive:
        if archive.testzip() is not None:
            raise ValueError('v1.0.7 ZIP CRC test failed')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('v1.0.7 ZIP contains duplicate members')
        if set(names) != set(baseline_members):
            raise ValueError('v1.0.7 ZIP member set differs from v1.0.6')
        runtime_names = set(plan['planned_payload_hashes']) | {RESOURCES_MEMBER}
        if not runtime_names.issubset(set(names)):
            raise ValueError('v1.0.7 ZIP is missing planned runtime members')
        readback_payloads = {name: archive.read(name) for name in runtime_names}
        for name, digest in plan['planned_payload_hashes'].items():
            if sha256(readback_payloads[name]) != digest:
                raise ValueError(f'candidate runtime member differs from plan: {name}')
        manifest: dict[str, str] = {}
        for line in archive.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            if not line.strip():
                continue
            digest, name = line.split('  ', 1)
            if name in manifest:
                raise ValueError(f'duplicate checksum manifest entry: {name}')
            manifest[name] = digest
        if len(manifest) != 7:
            raise ValueError('v1.0.7 runtime manifest does not have seven members')
        for name, digest in manifest.items():
            if name not in names or sha256(archive.read(name)) != digest:
                raise ValueError(f'v1.0.7 manifest mismatch: {name}')
        expected_modified_members = runtime_names | {'README_简体中文补丁.md', 'docs/补译与排版说明.md', 'SHA256SUMS.txt'}
        for name, payload in baseline_members.items():
            if name in expected_modified_members:
                continue
            if archive.read(name) != payload:
                raise ValueError(f'untouched member changed: {name}')
    source_width_limit = float(plan['rendering']['max_line_width_em'])
    verify = verify_patched_texts(readback_payloads, baseline_members, plan, source_width_limit)
    font_map_readback = audit_ui_font_mapping(readback_payloads[RESOURCES_MEMBER], baseline_members[FONT_MEMBER])
    ui_translation_payload, ui_translation_readback = simplify_visible_ui_resources(readback_payloads[RESOURCES_MEMBER], baseline_members[FONT_MEMBER], READBACK_DIR / 'ui_resources' / 'resources.assets')
    if ui_translation_payload != readback_payloads[RESOURCES_MEMBER]:
        raise ValueError('v1.0.7 UI text is not fully simplified')
    report = _ptp_config.value('text_mapping_79691995dc')
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report

def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == '--build':
        if not PLAN_PATH.is_file():
            raise FileNotFoundError(f'create the reviewable plan first: {PLAN_PATH}')
        plan = json.loads(PLAN_PATH.read_text(encoding='utf-8-sig'))
        result = build_from_plan(plan)
        print(json.dumps({'result': result['result'], 'artifact': result['artifact'], 'artifact_size_bytes': result['artifact_size_bytes'], 'artifact_sha256': result['artifact_sha256'], 'mainline_changed': result['mainline']['changed_records'], 'aoc_changed': result['aoc']['changed_records'], 'readback': result['static_readback'], 'report': str(REPORT_PATH)}, ensure_ascii=False, indent=2))
    elif len(sys.argv) > 1 and sys.argv[1] == '--verify-existing':
        if not PLAN_PATH.is_file():
            raise FileNotFoundError(f'create the reviewable plan first: {PLAN_PATH}')
        plan = json.loads(PLAN_PATH.read_text(encoding='utf-8-sig'))
        result = verify_existing_candidate(plan)
        print(json.dumps({'result': result['result'], 'artifact': result['artifact'], 'artifact_size_bytes': result['artifact_size_bytes'], 'artifact_sha256': result['artifact_sha256'], 'mainline_changed': result['mainline']['changed_records'], 'aoc_changed': result['aoc']['changed_records'], 'readback': result['static_readback'], 'report': str(REPORT_PATH)}, ensure_ascii=False, indent=2))
    else:
        plan = prepare_plan()
        print(json.dumps({'result': plan['result'], 'baseline': plan['baseline'], 'source_layout': plan['source_layout'], 'mainline': {key: value for key, value in plan['mainline'].items() if key != 'records'}, 'aoc': {'visible_records': plan['aoc']['visible_records'], 'long_pages_evaluated_over_15_visible_characters': plan['aoc']['long_pages_evaluated_over_15_visible_characters'], 'changed_records': plan['aoc']['changed_records'], 'character_level_fallback_records': plan['aoc']['character_level_fallback_records'], 'unresolved': sum((len(bundle['unresolved']) for bundle in plan['aoc']['bundles'].values()))}, 'plan': str(PLAN_PATH)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
