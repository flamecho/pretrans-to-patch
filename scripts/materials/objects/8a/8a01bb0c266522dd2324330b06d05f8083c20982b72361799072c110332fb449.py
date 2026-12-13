"""Build a static Atmosphere localization patch for Kamigami no Asobi Unite Edition."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
import argparse
from collections import Counter, defaultdict
import copy
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata
import zipfile
import UnityPy
from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image, ImageFont
ROOT = Path(__file__).resolve().parents[1]
TITLE_ID = '01006530151F0000'
DEFAULT_NSP = Path(_ptp_config.value('input_b16f13cf5f'))
DEFAULT_DB = Path(_ptp_config.value('input_4481f4e067'))
DEFAULT_FONT = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
DEFAULT_OUTPUT = Path(_ptp_config.value('input_c8766f77d9'))
PATCH_VERSION = '0.2.7'
PATCH_FONT_NAMES = ['LXGW WenKai']
DEFAULT_WORK = ROOT / _ptp_config.value('input_98ca4eac75')
DEFAULT_AUX_BILINGUAL = Path(_ptp_config.value('input_fe1d28230b'))
DEFAULT_AUX_TARGET = Path(_ptp_config.value('input_f0ccfbfb7c'))
EXTRACTOR_SCRIPTS = ROOT / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts'
RESOURCE_PATHS = ('//Data/StreamingAssets/scenario/scenario00', '//Data/StreamingAssets/scenario/scenario01', '//Data/data.unity3d', '//Data/StreamingAssets/scene/scene', '//Data/StreamingAssets/scene/scene_fd', '//Data/StreamingAssets/ui/uiobj00')
PLACEHOLDER_DEFAULTS = (('[主人公氏名]', '草薙\u3000結衣'), ('[主人公苗字]', '草薙'), ('[主人公愛称]', 'ユイ'), ('[主人公]', '結衣'))
PLACEHOLDER_ZH = _ptp_config.value('placeholder_zh_be91b008b8')
NAME_TRANSLATIONS = _ptp_config.value('name_translations_9ba52de481')
UI_TRANSLATIONS = _ptp_config.value('ui_translations_bc353b0362')
TITLE_TRANSLATIONS = dict((line.split('|', 1) for line in _ptp_config.value('text_data_448fa3cbbd').strip().splitlines()))

class TranslationMap:

    def __init__(self, db_zip: Path):
        self.exact: dict[str, set[str]] = defaultdict(set)
        self.normalized: dict[str, set[str]] = defaultdict(set)
        self.exact_provenance: dict[tuple[str, str], set[str]] = defaultdict(set)
        self.normalized_provenance: dict[tuple[str, str], set[str]] = defaultdict(set)
        self.target_chars = set()
        with zipfile.ZipFile(db_zip) as archive:
            databases = [name for name in archive.namelist() if name.lower().endswith(('.sqlite', '.db'))]
            if len(databases) != 1:
                raise ValueError(f'expected one SQLite file in translation archive, found {databases!r}')
            connection = sqlite3.connect(':memory:')
            try:
                connection.deserialize(archive.read(databases[0]))
                rows = connection.execute('select id,source,machineTrans,origin from artificialtrans')
                self.row_count = 0
                self.manual_count = 0
                for row_id, source, machine_trans, origin in rows:
                    self.row_count += 1
                    record = json.loads(machine_trans or '{}')
                    translation = record.get('rengong')
                    if not isinstance(translation, str) or not translation.strip():
                        continue
                    self.manual_count += 1
                    self.target_chars.update(translation)
                    for key, field in ((source, 'source'), (origin, 'origin')):
                        if not key:
                            continue
                        self.exact[key].add(translation)
                        self.normalized[self.normalize(key)].add(translation)
                        reference = f'{row_id}:{field}'
                        self.exact_provenance[key, translation].add(reference)
                        self.normalized_provenance[self.normalize(key), translation].add(reference)
                self.license_text = archive.read('LICENSE').decode('utf-8', 'replace')
            finally:
                connection.close()

    @staticmethod
    def normalize(text: str) -> str:
        return re.sub('\\s+', '', unicodedata.normalize('NFKC', text))

    def lookup(self, source: str) -> tuple[str | None, str, tuple[str, ...]]:
        values = self.exact.get(source)
        kind = 'exact'
        provenance = self.exact_provenance
        lookup_key = source
        if not values:
            lookup_key = self.normalize(source)
            values = self.normalized.get(lookup_key)
            provenance = self.normalized_provenance
            kind = 'normalized'
        if not values:
            return (None, 'missing', ())
        if len(values) != 1:
            return (None, 'ambiguous', ())
        target = next(iter(values))
        return (target, kind, tuple(sorted(provenance[lookup_key, target])))

def contains_japanese_text(text: str) -> bool:
    return any((12288 <= ord(char) <= 12351 or 12352 <= ord(char) <= 12543 or 12688 <= ord(char) <= 13311 or (13312 <= ord(char) <= 40959) or (63744 <= ord(char) <= 64255) or (131072 <= ord(char) <= 191471) for char in text))

def auxiliary_category(name: str, data: dict) -> str | None:
    if name == 'dictionary' and isinstance(data.get('data'), list):
        return 'dictionary'
    if name == 'MythologyMonologue' and isinstance(data.get('data'), list):
        return 'mythology_short'
    if 'pantheonclassData' in data or 'QuizItemClassdata' in data:
        return 'quiz'
    return None

def iter_json_japanese_strings(value):
    if isinstance(value, str):
        if value and contains_japanese_text(value):
            yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from iter_json_japanese_strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_json_japanese_strings(child)

def auxiliary_paragraphs(text: str):
    normalized = text.replace('\r\n', '\n').replace('\r', '\n')
    for paragraph in re.split('\\n\\s*\\n', normalized):
        paragraph = paragraph.replace('\n', '').strip()
        if paragraph and contains_japanese_text(paragraph):
            yield paragraph

def restore_auxiliary_name_placeholders(source: str, target: str) -> tuple[str, int]:
    family_marker = chr(13099)
    given_marker = chr(13130)
    family_present = family_marker in source
    given_present = given_marker in source
    replacements = 0
    if family_present and given_present:
        for family_name in ('草薙',):
            for separator in ('', ' ', '\u3000'):
                combined_name = family_name + separator + '结衣'
                if combined_name in target:
                    target = target.replace(combined_name, family_marker + given_marker)
                    replacements += 1
    if family_present and '草薙' in target:
        target = target.replace('草薙', family_marker)
        replacements += 1
    if given_present:
        for given_name in ('结衣', '結衣', 'ユイ'):
            if given_name in target:
                target = target.replace(given_name, given_marker)
                replacements += 1
    return (target, replacements)

def load_auxiliary_translations(payload: bytes, translations: TranslationMap, bilingual_path: Path, target_path: Path) -> tuple[dict[str, str], dict[str, str], dict[str, int]]:
    if not bilingual_path.is_file() or not target_path.is_file():
        raise FileNotFoundError('the bilingual and translated auxiliary text files are required')
    import UnityPy
    ordered_sources = []
    seen = set()
    categories = Counter()
    for obj in UnityPy.load(payload).objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        raw = asset.m_Script.decode('utf-8') if isinstance(asset.m_Script, bytes) else asset.m_Script
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(data, dict):
            continue
        category = auxiliary_category(asset.m_Name, data)
        if category is None:
            continue
        for source in iter_json_japanese_strings(data):
            target, _, _ = translations.lookup(source)
            if target is not None:
                continue
            for paragraph in auxiliary_paragraphs(source):
                if paragraph in seen:
                    continue
                seen.add(paragraph)
                ordered_sources.append(paragraph)
                categories[category] += 1
    targets = target_path.read_text(encoding='utf-8-sig').splitlines()
    if len(ordered_sources) != len(targets):
        raise ValueError(f'auxiliary source/target row count mismatch: {len(ordered_sources)} != {len(targets)}')
    if any((not target.strip() for target in targets)):
        raise ValueError('auxiliary translated text contains blank rows')
    bilingual_lines = bilingual_path.read_text(encoding='utf-8-sig').splitlines()
    if len(bilingual_lines) % 2:
        raise ValueError('bilingual auxiliary file must contain source/target line pairs')
    bilingual_targets: dict[str, set[str]] = defaultdict(set)
    for source, target in zip(bilingual_lines[0::2], bilingual_lines[1::2]):
        bilingual_targets[source].add(target)
    comparable = 0
    agreed = 0
    for source, target in zip(ordered_sources, targets):
        candidates = bilingual_targets.get(source)
        if candidates and len(candidates) == 1:
            comparable += 1
            agreed += target in candidates
    if comparable < 3000 or agreed / comparable < 0.95:
        raise ValueError(f'auxiliary translation cross-check failed: {agreed}/{comparable} bilingual matches agree')
    mapping = {}
    provenance_by_source = {}
    for index, (source, target) in enumerate(zip(ordered_sources, targets), 1):
        candidates = bilingual_targets.get(source)
        if candidates and len(candidates) == 1 and (target in candidates):
            mapping[source] = next(iter(candidates))
            provenance_by_source[source] = '双语对照文件的精确源文/译文对'
        else:
            mapping[source] = target
            provenance_by_source[source] = f'配套纯译文同序第 {index} 段'
    if len(mapping) != len(ordered_sources):
        raise ValueError('auxiliary source rows are not unique')
    restored_name_placeholders = 0
    for index, (source, target) in enumerate(zip(ordered_sources, targets)):
        targets[index], restored = restore_auxiliary_name_placeholders(source, target)
        restored_name_placeholders += restored
    stats = {'source_paragraphs': len(ordered_sources), 'translated_paragraphs': len(targets), 'category_dictionary_paragraphs': categories['dictionary'], 'category_quiz_paragraphs': categories['quiz'], 'category_mythology_short_paragraphs': categories['mythology_short'], 'bilingual_pair_rows': len(bilingual_lines) // 2, 'bilingual_exact_unique_sources': len(bilingual_targets), 'bilingual_sources_with_conflicts': sum((len(values) > 1 for values in bilingual_targets.values())), 'bilingual_comparable_unique_source_rows': comparable, 'bilingual_agreeing_source_rows': agreed, 'bilingual_agreement_ratio': agreed / comparable if comparable else 0.0, 'target_rows_containing_japanese_kana': sum((bool(re.search('[ぁ-んァ-ヶ]', target)) for target in targets)), 'restored_dynamic_name_placeholders': restored_name_placeholders}
    return (mapping, provenance_by_source, stats)

def translate_auxiliary_assets(payload: bytes, translations: TranslationMap, auxiliary_map: dict[str, str], auxiliary_provenance: dict[str, str], counts: Counter, ledger: set[tuple[str, str, str, str]]) -> tuple[bytes, dict[tuple[str, int], bytes | str]]:
    import UnityPy
    env = UnityPy.load(payload)
    expected = {}
    auxiliary_indices = {source: index for index, source in enumerate(auxiliary_map, 1)}

    def translate_value(value, key, category, asset_name, path):
        if isinstance(value, dict):
            for child_key, child in value.items():
                value[child_key] = translate_value(child, child_key, category, asset_name, f'{path}.{child_key}')
            return value
        if isinstance(value, list):
            return [translate_value(child, key, category, asset_name, f'{path}[{index}]') for index, child in enumerate(value)]
        if not isinstance(value, str) or not value or (not contains_japanese_text(value)):
            return value
        direct_target, match_kind, provenance = translations.lookup(value)
        if direct_target is not None:
            direct_target, restored = restore_auxiliary_name_placeholders(value, direct_target)
            counts['auxiliary_dynamic_name_placeholders_restored'] += restored
            if direct_target != value:
                ledger.add((category, value, direct_target, f"SQLite人工译库 {match_kind}; artificialtrans rows {','.join(provenance)}"))
                counts[f'{category}_sqlite_fields'] += 1
            return direct_target
        normalized = value.replace('\r\n', '\n').replace('\r', '\n')
        parts = re.split('(\\n\\s*\\n)', normalized)
        output = []
        translated_any = False
        fully_translated = True
        for index, part in enumerate(parts):
            if index % 2 == 1 or not part:
                output.append(part)
                continue
            source = part.replace('\n', '').strip()
            if not source or not contains_japanese_text(source):
                output.append(part)
                continue
            paragraph_target, paragraph_kind, paragraph_provenance = translations.lookup(source)
            if paragraph_target is not None:
                target, restored = restore_auxiliary_name_placeholders(source, paragraph_target)
                counts['auxiliary_dynamic_name_placeholders_restored'] += restored
                translation_source = f"SQLite人工译库 {paragraph_kind}; artificialtrans rows {','.join(paragraph_provenance)}"
                counts[f'{category}_sqlite_paragraphs'] += 1
            else:
                target = auxiliary_map.get(source)
                if target is None:
                    output.append(part)
                    counts[f'{category}_unmatched_paragraphs'] += 1
                    fully_translated = False
                    continue
                source_index = auxiliary_indices[source]
                translation_source = auxiliary_provenance.get(source, f'配套纯译文同序第 {source_index} 段')
                counts[f'{category}_archive_paragraphs'] += 1
            output.append(target)
            translated_any = True
            if target != source:
                ledger.add((category, source, target, translation_source))
        if translated_any:
            counts[f'{category}_fields_changed'] += 1
        if not fully_translated:
            counts[f'{category}_fields_with_unmatched_paragraphs'] += 1
        return ''.join(output)
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        original = asset.m_Script
        raw = original.decode('utf-8') if isinstance(original, bytes) else original
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(data, dict):
            continue
        category = auxiliary_category(asset.m_Name, data)
        if category is None:
            continue
        changed = translate_value(data, '', category, asset.m_Name, '$')
        patched = json.dumps(changed, ensure_ascii=False, indent=4)
        patched_value = patched.encode('utf-8') if isinstance(original, bytes) else patched
        expected[obj.assets_file.name, obj.path_id] = patched_value
        if patched_value != original:
            asset.m_Script = patched_value
            asset.save()
            counts[f'{category}_assets_changed'] += 1
        counts[f'{category}_assets_scanned'] += 1
    bundle = next(iter(env.files.values())).save(packer='original')
    check = UnityPy.load(bundle)
    actual = {(obj.assets_file.name, obj.path_id): obj.read().m_Script for obj in check.objects if obj.type.name == 'TextAsset' and (obj.assets_file.name, obj.path_id) in expected}
    if actual != expected:
        raise AssertionError('auxiliary data TextAsset round-trip mismatch')
    for obj in check.objects:
        key = (obj.assets_file.name, obj.path_id)
        if obj.type.name != 'TextAsset' or key not in expected:
            continue
        raw = obj.read().m_Script
        text = raw.decode('utf-8') if isinstance(raw, bytes) else raw
        json.loads(text)
    return (bundle, expected)

def line_ending(line: str) -> str:
    if line.endswith('\r\n'):
        return '\r\n'
    if line.endswith('\n'):
        return '\n'
    if line.endswith('\r'):
        return '\r'
    return ''

def default_key(source: str) -> str:
    key = source
    for token, value in PLACEHOLDER_DEFAULTS:
        key = key.replace(token, value)
    return key

def restore_dynamic_names(source: str, target: str) -> str:
    tokens = re.findall('\\[(?:主人公氏名|主人公苗字|主人公愛称|主人公)\\]', source)
    if not tokens:
        return target
    if any((token not in {'[主人公]', '[主人公愛称]'} for token in tokens)):
        raise ValueError(f'unreviewed protagonist macro in source: {source!r}')
    positions = [match.start() for match in re.finditer('结衣', target)]
    if len(positions) != len(tokens):
        raise ValueError(f'protagonist name mapping mismatch: macros={tokens!r} target={target!r}')
    output = []
    cursor = 0
    for start, token in zip(positions, tokens):
        output.append(target[cursor:start])
        output.append(token)
        cursor = start + len('结衣')
    output.append(target[cursor:])
    return ''.join(output)

def translate_text(source: str, translations: TranslationMap, counts: Counter, unmatched: list, ledger: set[tuple[str, str, str, str]], category: str) -> str:
    target, match_kind, provenance = translations.lookup(default_key(source))
    counts['messages'] += 1
    counts[f'message_{match_kind}'] += 1
    if target is None:
        unmatched.append({'source': source, 'reason': match_kind})
        return source
    for token, value in PLACEHOLDER_DEFAULTS:
        restored = source.count(token)
        if restored:
            counts[f'dynamic_macro_{token[1:-1]}'] += restored
    target = restore_dynamic_names(source, target)
    ledger.add((category, source, target, f"SQLite人工译库 {match_kind}; artificialtrans rows {','.join(provenance)}"))
    if target == source:
        counts['message_unchanged'] += 1
    else:
        counts['message_changed'] += 1
    if any((char in target for char in '\r\n\x00')):
        raise ValueError(f'translated dialogue contains a line/control separator: {target!r}')
    return target

def translate_scenario(payload: bytes, translations: TranslationMap, counts: Counter, unmatched: list, ledger: set[tuple[str, str, str, str]]) -> tuple[bytes, dict[int, str]]:
    env = UnityPy.load(payload)
    expected = {}
    tag_line = re.compile('^\\s*\\[[^\\]]*\\]\\s*$')
    option_line = re.compile('^\\s*\\[seladd\\b([^\\]]*)\\]\\s*$')
    name_line = re.compile('^【([^】]{1,60})】$')
    command_line = re.compile('^@[A-Za-z_]')
    text_attribute = re.compile('(?<=text=")([^"]*)(?=")')
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        original = asset.m_Script
        text = original.decode('utf-8') if isinstance(original, bytes) else original
        output = []
        group = []
        comments = []
        group_start = 0

        def flush_group():
            nonlocal group_start
            if not group:
                return
            source = ''.join((item[0].strip() for item in group)).strip()
            if source:
                target = translate_text(source, translations, counts, unmatched, ledger, 'dialogue')
                ending = group[-1][1] or '\n'
                output.append(target + ending)
                if comments:
                    output.extend(comments)
            else:
                output.extend((item[0] + item[1] for item in group))
            group.clear()
            comments.clear()
            group_start = len(output)
        for raw_line in text.splitlines(keepends=True):
            ending = line_ending(raw_line)
            body = raw_line[:len(raw_line) - len(ending)] if ending else raw_line
            stripped = body.strip()
            if not stripped:
                flush_group()
                output.append(raw_line)
                group_start = len(output)
                continue
            if stripped.startswith(';//'):
                if group:
                    comments.append(raw_line)
                else:
                    output.append(raw_line)
                continue
            option = option_line.match(stripped)
            if option:
                flush_group()
                match = text_attribute.search(raw_line)
                if not match:
                    unmatched.append({'asset': asset.m_Name, 'source': raw_line, 'reason': 'option-without-text'})
                    counts['option_missing_text'] += 1
                    output.append(raw_line)
                    continue
                old = match.group(1)
                new = translate_text(old, translations, counts, unmatched, ledger, 'option')
                counts['options'] += 1
                if new != old:
                    output.append(raw_line[:match.start(1)] + new + raw_line[match.end(1):])
                else:
                    output.append(raw_line)
                continue
            name = name_line.match(stripped)
            if name:
                flush_group()
                source_name = name.group(1)
                target_name = source_name
                if source_name.endswith('/player？'):
                    target_name = NAME_TRANSLATIONS.get(source_name)
                    if target_name is None:
                        raise ValueError(f'unmapped dynamic protagonist name tag: {source_name!r}')
                    counts['dynamic_name_labels_preserved'] += 1
                elif source_name.endswith('/player'):
                    native_default = source_name[:-len('/player')]
                    translated_default = NAME_TRANSLATIONS.get(native_default)
                    if translated_default is None:
                        unmatched.append({'asset': asset.m_Name, 'source': source_name, 'reason': 'dynamic-name-label'})
                        counts['name_label_unmatched'] += 1
                        target_name = source_name
                    else:
                        target_name = translated_default + '/player'
                        counts['dynamic_name_labels_preserved'] += 1
                        counts['name_labels'] += 1
                else:
                    target_name = NAME_TRANSLATIONS.get(source_name)
                    if target_name is None:
                        unmatched.append({'asset': asset.m_Name, 'source': source_name, 'reason': 'name-label'})
                        counts['name_label_unmatched'] += 1
                        target_name = source_name
                    else:
                        counts['name_labels'] += 1
                if target_name != source_name:
                    ledger.add(('name_label', source_name, target_name, '剧情名札上下文补译；原生/player变量保留'))
                output.append(body.replace(source_name, target_name) + ending)
                continue
            if tag_line.match(stripped) or stripped.startswith('*') or command_line.match(stripped):
                flush_group()
                output.append(raw_line)
                continue
            group.append((body, ending))
        flush_group()
        patched = ''.join(output)
        if isinstance(original, bytes):
            patched_value = patched.encode('utf-8')
            expected[obj.assets_file.name, obj.path_id] = patched_value
        else:
            patched_value = patched
            expected[obj.assets_file.name, obj.path_id] = patched
        if patched_value != original:
            asset.m_Script = patched_value
            asset.save()
    bundle = next(iter(env.files.values())).save(packer='original')
    check = UnityPy.load(bundle)
    actual = {(obj.assets_file.name, obj.path_id): obj.read().m_Script for obj in check.objects if obj.type.name == 'TextAsset' and (obj.assets_file.name, obj.path_id) in expected}
    if actual != expected:
        raise AssertionError('scenario TextAsset round-trip mismatch')
    return (bundle, expected)

def translate_selecters(payload: bytes, counts: Counter, remaining: list, ledger: set[tuple[str, str, str, str]]) -> tuple[bytes, dict[int, str]]:
    env = UnityPy.load(payload)
    expected = {}
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        original = asset.m_Script
        text = original.decode('utf-8') if isinstance(original, bytes) else original
        if not asset.m_Name.endswith('Selecter'):
            expected[obj.assets_file.name, obj.path_id] = original
            continue
        output = []
        for line in text.splitlines(keepends=True):
            ending = line_ending(line)
            body = line[:len(line) - len(ending)] if ending else line
            if not body or body.startswith('//'):
                output.append(line)
                continue
            columns = body.split('\t')
            if len(columns) < 2 or columns[1] == '無':
                output.append(line)
                continue
            target = TITLE_TRANSLATIONS.get(columns[1])
            if target is None:
                remaining.append({'asset': asset.m_Name, 'source': columns[1], 'reason': 'selector-title'})
                counts['selector_title_unmatched'] += 1
                output.append(line)
                continue
            if target != columns[1]:
                ledger.add(('selector_title', columns[1], target, '选择器章节标题上下文补译；选择器索引与跳转参数保持原值'))
                columns[1] = target
                counts['selector_titles'] += 1
            output.append('\t'.join(columns) + ending)
        patched = ''.join(output)
        patched_value = patched.encode('utf-8') if isinstance(original, bytes) else patched
        expected[obj.assets_file.name, obj.path_id] = patched_value
        if patched_value != original:
            asset.m_Script = patched_value
            asset.save()
    bundle = next(iter(env.files.values())).save(packer='original')
    check = UnityPy.load(bundle)
    actual = {(obj.assets_file.name, obj.path_id): obj.read().m_Script for obj in check.objects if obj.type.name == 'TextAsset' and (obj.assets_file.name, obj.path_id) in expected}
    if actual != expected:
        raise AssertionError('data.unity3d TextAsset round-trip mismatch')
    return (bundle, expected)

def patch_font(payload: bytes, font_data: bytes, required_chars: set[str], counts: Counter) -> tuple[bytes, dict[tuple[str, int], bytes]]:
    env = UnityPy.load(payload)
    expected = {}
    fonts = [obj for obj in env.objects if obj.type.name == 'Font']
    if len(fonts) != 1:
        raise ValueError(f'expected one dynamic Unity Font, found {len(fonts)}')
    for obj in fonts:
        tree = obj.read_typetree()
        previous = bytes(tree.get('m_FontData') or b'')
        tree['m_FontData'] = font_data
        tree['m_FontNames'] = PATCH_FONT_NAMES.copy()
        obj.save_typetree(tree)
        counts['font_objects'] += 1
        counts['font_source_bytes'] += len(previous)
        expected[obj.assets_file.name, obj.path_id] = hashlib.sha256(font_data).hexdigest()
    bundle = next(iter(env.files.values())).save(packer='original')
    check = UnityPy.load(bundle)
    actual = {}
    for obj in check.objects:
        if obj.type.name == 'Font' and (obj.assets_file.name, obj.path_id) in expected:
            tree = obj.read_typetree()
            data = bytes(tree.get('m_FontData') or b'')
            actual[obj.assets_file.name, obj.path_id] = hashlib.sha256(data).hexdigest()
            if tree.get('m_FontNames') != PATCH_FONT_NAMES:
                raise AssertionError('repacked dynamic font names do not match the replacement font family')
            if not required_chars <= set(map(chr, cmap_for_font(data))):
                raise AssertionError('repacked dynamic font does not cover required characters')
    if actual != expected:
        raise AssertionError('dynamic font round-trip mismatch')
    return (bundle, expected)

def cmap_for_font(data: bytes) -> set[int]:
    with TTFont(io.BytesIO(data)) as font:
        return set(font.getBestCmap())

def texture_fingerprints(payload: bytes) -> dict[tuple[str, int], str]:
    env = UnityPy.load(payload)
    return {(obj.assets_file.name, obj.path_id): hashlib.sha256(obj.get_raw_data()).hexdigest() for obj in env.objects if obj.type.name == 'Texture2D'}

def subset_font(font_path: Path, required_chars: set[str]) -> bytes:
    font = TTFont(font_path)
    options = subset.Options()
    options.name_IDs = ['*']
    options.name_legacy = True
    options.name_languages = ['*']
    options.legacy_kern = True
    options.hinting = True
    options.notdef_glyph = True
    options.notdef_outline = True
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes={ord(char) for char in required_chars if ord(char) >= 32 and ord(char) != 173})
    subsetter.subset(font)
    buffer = io.BytesIO()
    font.save(buffer)
    font.close()
    return buffer.getvalue()

def _squared_distance_1d(values: list[float]) -> list[float]:
    finite = [index for index, value in enumerate(values) if value < 1e+19]
    if not finite:
        return [1e+20] * len(values)
    vertices = [0] * len(finite)
    boundaries = [0.0] * (len(finite) + 1)
    vertices[0] = finite[0]
    boundaries[0] = -math.inf
    boundaries[1] = math.inf
    active = 0
    for point in finite[1:]:
        intersection = (values[point] + point * point - values[vertices[active]] - vertices[active] * vertices[active]) / (2 * (point - vertices[active]))
        while intersection <= boundaries[active]:
            active -= 1
            intersection = (values[point] + point * point - values[vertices[active]] - vertices[active] * vertices[active]) / (2 * (point - vertices[active]))
        active += 1
        vertices[active] = point
        boundaries[active] = intersection
        boundaries[active + 1] = math.inf
    result = [0.0] * len(values)
    active = 0
    for point in range(len(values)):
        while boundaries[active + 1] < point:
            active += 1
        delta = point - vertices[active]
        result[point] = delta * delta + values[vertices[active]]
    return result

def _squared_distance_field(mask: Image.Image, feature_value: bool) -> list[list[float]]:
    import numpy as np
    pixels = np.asarray(mask, dtype=np.uint8)
    features = pixels >= 128 if feature_value else pixels < 128
    height, width = pixels.shape
    infinity = 1e+20
    field = [[0.0 if features[y, x] else infinity for x in range(width)] for y in range(height)]
    for x in range(width):
        distances = _squared_distance_1d([field[y][x] for y in range(height)])
        for y, distance in enumerate(distances):
            field[y][x] = distance
    for y in range(height):
        field[y] = _squared_distance_1d(field[y])
    return field

def _sdf_glyph_bitmap(font: ImageFont.FreeTypeFont, supersampled_font: ImageFont.FreeTypeFont, character: str, padding: int, supersample: int) -> tuple[Image.Image, tuple[int, int], tuple[int, int], float]:
    import numpy as np
    logical_mask, bearing = font.getmask2(character, mode='L', anchor='ls')
    width, height = logical_mask.size
    if width <= 0 or height <= 0:
        raise ValueError(f'target TMP glyph has no outline: U+{ord(character):04X}')
    glyph_mask, _ = supersampled_font.getmask2(character, mode='L', anchor='ls')
    supersampled_width, supersampled_height = glyph_mask.size
    if supersampled_width <= 0 or supersampled_height <= 0:
        raise ValueError(f'supersampled TMP glyph has no outline: U+{ord(character):04X}')
    supersampled_padding = padding * supersample
    mask = Image.new('L', (supersampled_width + supersampled_padding * 2, supersampled_height + supersampled_padding * 2), 0)
    mask.paste(Image.frombytes('L', (supersampled_width, supersampled_height), bytes(glyph_mask)), (supersampled_padding, supersampled_padding))
    features = np.asarray(mask, dtype=np.uint8) >= 128
    try:
        from scipy.ndimage import distance_transform_edt
        inside = distance_transform_edt(features)
        outside = distance_transform_edt(~features)
        sdf = np.clip(np.rint(128 + (inside - outside) * (127.0 / supersampled_padding)), 0, 255).astype(np.uint8)
        sdf_image = Image.fromarray(sdf)
    except ImportError:
        inside = _squared_distance_field(mask, True)
        outside = _squared_distance_field(mask, False)
        sdf_image = Image.new('L', mask.size)
        sdf_image.putdata((max(0, min(255, round(128 + (math.sqrt(inside[y][x]) - math.sqrt(outside[y][x])) * (127.0 / supersampled_padding)))) for y in range(mask.height) for x in range(mask.width)))
    sdf_image = sdf_image.resize((width + padding * 2, height + padding * 2), Image.Resampling.LANCZOS)
    logical_features = np.asarray(Image.frombytes('L', (width, height), bytes(logical_mask)), dtype=np.uint8) >= 128
    sdf_pixels = np.asarray(sdf_image, dtype=np.uint8)[padding:padding + height, padding:padding + width]
    if sdf_pixels.shape != logical_features.shape or sdf_pixels[logical_features].mean() <= sdf_pixels[~logical_features].mean():
        raise AssertionError(f'TMP SDF polarity is inverted for U+{ord(character):04X}')
    return (sdf_image, (width, height), bearing, font.getlength(character))

def patch_tmp_font_atlas(payload: bytes, font_path: Path, target_han_chars: set[str], template_nodes, counts: Counter, font_asset_key: tuple[str, int] | None=None, font_size_multiplier: float=1.2, supersample: int=4, glyph_metrics_overrides: dict[str, dict[str, float]] | None=None) -> tuple[bytes, dict[str, object]]:
    env = UnityPy.load(payload)
    font_assets = []
    mono_behaviours = [obj for obj in env.objects if obj.type.name == 'MonoBehaviour']
    if font_asset_key is not None:
        candidates = [obj for obj in mono_behaviours if (obj.assets_file.name, obj.path_id) == font_asset_key]
    else:
        preferred = [obj for obj in mono_behaviours if obj.assets_file.name == 'resources.assets']
        candidates = preferred + [obj for obj in mono_behaviours if obj.assets_file.name != 'resources.assets']
    for obj in candidates:
        try:
            tree = obj.read_typetree(nodes=template_nodes, check_read=False)
        except Exception:
            continue
        if 'm_CharacterTable' in tree and tree.get('m_Name', '').endswith(' SDF'):
            font_assets.append((obj, tree))
    if len(font_assets) != 1:
        raise ValueError(f'expected one TMP SDF font asset in data bundle, found {len(font_assets)}')
    font_obj, font_tree = font_assets[0]
    atlas_width = int(font_tree['m_AtlasWidth'])
    old_atlas_height = int(font_tree['m_AtlasHeight'])
    atlas_height = 8192
    padding = int(font_tree['m_AtlasPadding'])
    if atlas_width > 8192 or old_atlas_height >= atlas_height or padding <= 0 or (supersample < 2):
        raise ValueError('unsupported TMP SDF atlas dimensions or padding')
    texture_ref = font_tree['m_AtlasTextures'][int(font_tree['m_AtlasTextureIndex'])]
    texture_obj = next((obj for obj in env.objects if obj.assets_file.name == font_obj.assets_file.name and obj.path_id == texture_ref['m_PathID'] and (obj.type.name == 'Texture2D')), None)
    if texture_obj is None:
        raise ValueError('TMP SDF font atlas texture reference is unresolved')
    character_rows = font_tree['m_CharacterTable']
    characters = {row['m_Unicode']: row for row in character_rows}
    existing_characters = set(characters)
    existing_glyphs = {row['m_Index']: row for row in font_tree['m_GlyphTable']}
    next_glyph_index = max(existing_glyphs, default=0) + 1
    chars = sorted(target_han_chars)
    if not chars:
        raise ValueError('no translated Han glyphs selected for the TMP body font')
    print(f'Generating {len(chars)} supersampled TMP SDF glyphs', flush=True)
    face_info = font_tree['m_FaceInfo']
    original_point_size = int(round(face_info['m_PointSize']))
    target_point_size = max(1, int(round(original_point_size * font_size_multiplier)))
    raster_scale = target_point_size / original_point_size
    metric_correction = font_size_multiplier / raster_scale
    face_font = ImageFont.truetype(str(font_path), target_point_size)
    supersampled_font = ImageFont.truetype(str(font_path), target_point_size * supersample)
    for glyph in font_tree['m_GlyphTable']:
        metrics = glyph['m_Metrics']
        for field in ('m_Width', 'm_Height', 'm_HorizontalBearingX', 'm_HorizontalBearingY', 'm_HorizontalAdvance'):
            metrics[field] *= font_size_multiplier
    for field in ('m_LineHeight', 'm_AscentLine', 'm_CapLine', 'm_MeanLine', 'm_DescentLine', 'm_SuperscriptOffset', 'm_SubscriptOffset', 'm_UnderlineOffset', 'm_UnderlineThickness', 'm_StrikethroughOffset', 'm_StrikethroughThickness', 'm_TabWidth'):
        if field in face_info:
            face_info[field] *= font_size_multiplier
    placements = []
    x = 0
    y = old_atlas_height
    row_height = 0
    used_rects = []
    for character in chars:
        glyph_mask, metrics_size, bearing, advance = _sdf_glyph_bitmap(face_font, supersampled_font, character, padding, supersample)
        cell_width, cell_height = glyph_mask.size
        if cell_width > atlas_width:
            raise ValueError(f'TMP SDF glyph exceeds atlas width: U+{ord(character):04X}')
        if x + cell_width > atlas_width:
            x = 0
            y += row_height
            row_height = 0
        if y + cell_height > atlas_height:
            raise ValueError(f'translated Han glyphs exceed the {atlas_width}x{atlas_height} TMP atlas')
        placements.append((character, glyph_mask, metrics_size, bearing, advance, x, y))
        used_rects.append({'m_X': x, 'm_Y': y, 'm_Width': cell_width, 'm_Height': cell_height})
        x += cell_width
        row_height = max(row_height, cell_height)
    print(f'Packed {len(placements)} TMP SDF glyphs; atlas extent {x}x{y + row_height}', flush=True)
    final_y = y + row_height
    source_texture = texture_obj.read()
    source_image = source_texture.image.convert('RGBA')
    if source_image.size != (atlas_width, old_atlas_height):
        raise ValueError('TMP SDF atlas texture dimensions do not match its font asset')
    alpha = Image.new('L', (atlas_width, atlas_height), 0)
    alpha.paste(source_image.getchannel('A'), (0, atlas_height - old_atlas_height))
    expected_characters = {}
    for character, glyph_mask, metrics_size, bearing, advance, glyph_x, glyph_y in placements:
        rect_width, rect_height = glyph_mask.size
        image_y = atlas_height - glyph_y - rect_height
        alpha.paste(glyph_mask, (glyph_x, image_y))
        glyph_index = next_glyph_index
        next_glyph_index += 1
        glyph_width, glyph_height = metrics_size
        glyph = {'m_Index': glyph_index, 'm_Metrics': {'m_Width': float(glyph_width * metric_correction), 'm_Height': float(glyph_height * metric_correction), 'm_HorizontalBearingX': float(bearing[0] * metric_correction), 'm_HorizontalBearingY': float(-bearing[1] * metric_correction), 'm_HorizontalAdvance': float(advance * metric_correction)}, 'm_GlyphRect': {'m_X': glyph_x + padding, 'm_Y': glyph_y + padding, 'm_Width': glyph_width, 'm_Height': glyph_height}, 'm_Scale': 1.0, 'm_AtlasIndex': 0}
        if glyph_metrics_overrides is not None and character in glyph_metrics_overrides:
            glyph['m_Metrics'] = glyph_metrics_overrides[character].copy()
        existing_glyphs[glyph_index] = glyph
        font_tree['m_GlyphTable'].append(glyph)
        character_row = characters.get(ord(character))
        if character_row is None:
            character_row = {'m_ElementType': 1, 'm_Unicode': ord(character), 'm_GlyphIndex': glyph_index, 'm_Scale': 1.0}
            character_rows.append(character_row)
            characters[ord(character)] = character_row
        else:
            character_row['m_GlyphIndex'] = glyph_index
        expected_characters[character] = glyph_index
    font_tree['m_AtlasHeight'] = atlas_height
    font_tree['m_UsedGlyphRects'].extend(used_rects)
    if final_y < atlas_height:
        font_tree['m_FreeGlyphRects'].append({'m_X': 0, 'm_Y': final_y, 'm_Width': atlas_width, 'm_Height': atlas_height - final_y})
    font_obj.save_typetree(font_tree, nodes=template_nodes)
    rgba = Image.merge('RGBA', (Image.new('L', alpha.size, 0), Image.new('L', alpha.size, 0), Image.new('L', alpha.size, 0), alpha))
    source_texture.set_image(rgba, target_format=source_texture.m_TextureFormat, mipmap_count=1)
    texture_obj.save_typetree(source_texture)
    print('Encoded expanded TMP SDF atlas', flush=True)
    material_ref = font_tree['material']
    material_obj = next((obj for obj in env.objects if obj.assets_file.name == font_obj.assets_file.name and obj.path_id == material_ref['m_PathID'] and (obj.type.name == 'Material')), None)
    if material_obj is None:
        raise ValueError('TMP SDF font material reference is unresolved')
    material_tree = material_obj.read_typetree()
    material_floats = material_tree['m_SavedProperties']['m_Floats']
    for index, (name, value) in enumerate(material_floats):
        if name == '_TextureHeight':
            material_floats[index] = (name, float(atlas_height))
            break
    else:
        raise ValueError('TMP SDF material has no _TextureHeight property')
    material_obj.save_typetree(material_tree)
    bundle = next(iter(env.files.values())).save(packer='original')
    print('Serialized expanded TMP SDF bundle', flush=True)
    check = UnityPy.load(bundle)
    check_font = next((obj for obj in check.objects if obj.type.name == 'MonoBehaviour' and obj.assets_file.name == font_obj.assets_file.name and (obj.path_id == font_obj.path_id)), None)
    if check_font is None:
        raise AssertionError('repacked TMP SDF font asset missing')
    checked_tree = check_font.read_typetree(nodes=template_nodes, check_read=False)
    checked_characters = {row['m_Unicode']: row for row in checked_tree['m_CharacterTable']}
    if checked_tree['m_AtlasHeight'] != atlas_height or not all((checked_characters.get(ord(character), {}).get('m_GlyphIndex') == glyph_index for character, glyph_index in expected_characters.items())):
        raise AssertionError('repacked TMP SDF character table mismatch')
    check_texture = next((obj for obj in check.objects if obj.type.name == 'Texture2D' and obj.assets_file.name == font_obj.assets_file.name and (obj.path_id == texture_obj.path_id)))
    if (check_texture.read().m_Width, check_texture.read().m_Height) != (atlas_width, atlas_height):
        raise AssertionError('repacked TMP SDF atlas dimensions mismatch')
    counts['tmp_font_assets'] += 1
    counts['tmp_font_glyphs_added'] += len(chars)
    counts['tmp_font_characters_replaced'] += sum((ord(character) in existing_characters for character in chars))
    counts['tmp_font_size_multiplier'] = font_size_multiplier
    counts['tmp_font_supersample_factor'] = supersample
    counts['tmp_font_raster_point_size'] = target_point_size
    counts['tmp_font_atlas_width'] = atlas_width
    counts['tmp_font_atlas_height'] = atlas_height
    return (bundle, {'asset_file': font_obj.assets_file.name, 'font_path_id': font_obj.path_id, 'texture_path_id': texture_obj.path_id, 'width': atlas_width, 'height': atlas_height, 'characters': expected_characters})

def translate_scene_strings(payload: bytes, counts: Counter, remaining: list, ledger: set[tuple[str, str, str, str]]) -> tuple[bytes, dict[int, dict]]:
    env = UnityPy.load(payload)
    expected = {}
    translatable_fields = {'m_Text', 'm_text', 'text', 'pageTitle'}
    default_name_fields = {'initname': '结衣', 'initnickname': '结衣', 'playerdefaultname': '琴乃'}

    def visit(value, key=''):
        if isinstance(value, dict):
            for child_key, child in value.items():
                value[child_key] = visit(child, child_key)
            return value
        if isinstance(value, list):
            return [visit(child, key) for child in value]
        if not isinstance(value, str):
            return value
        if key in default_name_fields and value:
            counts[f'default_{key}'] += 1
            if default_name_fields[key] != value:
                ledger.add(('default_name', value, default_name_fields[key], f'Unity场景默认姓名字段 {key}；主人公默认身份值补译'))
            return default_name_fields[key]
        if key in translatable_fields and value:
            target = UI_TRANSLATIONS.get(value) or TITLE_TRANSLATIONS.get(value)
            if target is not None:
                if target != value:
                    provenance = '上下文补译：章节/界面短标签' if value in TITLE_TRANSLATIONS else '上下文补译：Unity场景静态UI字段'
                    ledger.add(('scene_ui', value, target, provenance))
                counts['ui_strings'] += 1
                if target != value:
                    counts['ui_strings_changed'] += 1
                return target
            if re.search('[ぁ-んァ-ヶ一-龯]', value) and (not re.fullmatch('[あ-んァ-ンー\\s]+', value)):
                if len(value) == 1:
                    counts['scene_ui_input_glyphs_preserved'] += 1
                else:
                    remaining.append({'field': key, 'source': value, 'reason': 'scene-ui'})
                    counts['scene_ui_unmatched'] += 1
        return value
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            counts['unreadable_mono_behaviours'] += 1
            continue
        original = copy.deepcopy(tree)
        patched = visit(tree)
        expected[obj.assets_file.name, obj.path_id] = patched
        if patched != original:
            obj.save_typetree(patched)
    bundle = next(iter(env.files.values())).save(packer='original')
    check = UnityPy.load(bundle)
    actual = {(obj.assets_file.name, obj.path_id): obj.read_typetree() for obj in check.objects if obj.type.name == 'MonoBehaviour' and (obj.assets_file.name, obj.path_id) in expected}
    if actual != expected:
        raise AssertionError('scene MonoBehaviour round-trip mismatch')
    return (bundle, expected)

def asset_text_report(payload: bytes, translate_expected: dict[int, str] | None=None) -> tuple[list[str], set[str]]:
    env = UnityPy.load(payload)
    japanese = []
    characters = set()
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        value = asset.m_Script
        text = value.decode('utf-8', 'replace') if isinstance(value, bytes) else value
        if not isinstance(text, str):
            continue
        characters.update(text)
        if re.search('[ぁ-んァ-ヶ一-龯]', text):
            japanese.append(asset.m_Name)
    return (japanese, characters)

def gather_runtime_strings(payload: bytes) -> set[str]:
    env = UnityPy.load(payload)
    result = set()

    def visit(value, key=''):
        if isinstance(value, str):
            if key != 'characterSequence':
                result.update(value)
        elif isinstance(value, dict):
            for child_key, child in value.items():
                visit(child, child_key)
        elif isinstance(value, (list, tuple)):
            for child in value:
                visit(child, key)
    for obj in env.objects:
        if obj.type.name == 'TextAsset':
            content = obj.read().m_Script
            if isinstance(content, bytes):
                result.update(content.decode('utf-8', 'replace'))
            elif isinstance(content, str):
                result.update(content)
        elif obj.type.name == 'MonoBehaviour':
            try:
                visit(obj.read_typetree())
            except Exception:
                continue
    result = {char for char in result if ord(char) >= 32 and char != '\xad'}
    return result

def untranslated_asset_inventory(payload: bytes) -> list[dict]:
    env = UnityPy.load(payload)
    result = []
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        value = asset.m_Script
        text = value.decode('utf-8', 'replace') if isinstance(value, bytes) else value
        if not isinstance(text, str) or not re.search('[ぁ-んァ-ヶ一-龯]', text):
            continue
        if asset.m_Name.endswith('Selecter') or asset.m_Name.endswith('.atlas') or asset.m_Name.startswith('UI_'):
            continue
        result.append({'name': asset.m_Name, 'japanese_chars': sum((bool(re.search('[ぁ-んァ-ヶ一-龯]', char)) for char in text)), 'text_bytes': len(text.encode('utf-8'))})
    return sorted(result, key=lambda item: item['name'])

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--nsp', type=Path, default=DEFAULT_NSP)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--font', type=Path, default=DEFAULT_FONT)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--work', type=Path, default=DEFAULT_WORK)
    parser.add_argument('--aux-bilingual', type=Path, default=DEFAULT_AUX_BILINGUAL)
    parser.add_argument('--aux-target', type=Path, default=DEFAULT_AUX_TARGET)
    args = parser.parse_args()
    if not args.nsp.is_file() or not args.db.is_file() or (not args.font.is_file()):
        raise FileNotFoundError('the source NSP, SQLite archive, and WenKai font are all required')
    args.work.mkdir(parents=True, exist_ok=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(EXTRACTOR_SCRIPTS))
    import nsp_nca_romfs
    translations = TranslationMap(args.db)
    nsp, program, header, romfs = nsp_nca_romfs.open_romfs(str(args.nsp), nsp_nca_romfs.load_keys(str(ROOT / 'tools' / _ptp_config.value('credentials_f9496f048b'))))
    try:
        records = [entry for entry in romfs.entries() if entry[0] == 'file']
        source_map = {path: romfs.file_bytes(offset, size) for _, path, offset, size in records if path in RESOURCE_PATHS}
        absent = sorted(set(RESOURCE_PATHS) - set(source_map))
        if absent:
            raise FileNotFoundError(f'required RomFS files missing: {absent!r}')
    finally:
        nsp.f.close()
    auxiliary_translations, auxiliary_provenance, auxiliary_stats = load_auxiliary_translations(source_map['//Data/data.unity3d'], translations, args.aux_bilingual, args.aux_target)
    scene_template = UnityPy.load(source_map['//Data/StreamingAssets/scene/scene'])
    tmp_font_templates = [obj for obj in scene_template.objects if obj.type.name == 'MonoBehaviour' and 'm_CharacterTable' in obj.read_typetree() and obj.read_typetree().get('m_Name', '').endswith(' SDF')]
    if len(tmp_font_templates) != 1:
        raise ValueError(f'expected one source TMP SDF schema, found {len(tmp_font_templates)}')
    tmp_font_template_nodes = tmp_font_templates[0].serialized_type.nodes
    original_font_data = args.font.read_bytes()
    with TTFont(io.BytesIO(original_font_data)) as font:
        wenkai_cmap = set(font.getBestCmap())
    required_chars = set(translations.target_chars) | set(''.join(auxiliary_translations.values())) | set('结衣琴乃') | set(''.join(UI_TRANSLATIONS.values())) | set(''.join(TITLE_TRANSLATIONS.values())) | set(''.join(NAME_TRANSLATIONS.values()))
    for bundle_path in RESOURCE_PATHS:
        required_chars.update(gather_runtime_strings(source_map[bundle_path]))
    original_runtime_font_chars = set()
    for bundle_path in RESOURCE_PATHS[2:]:
        bundle_env = UnityPy.load(source_map[bundle_path])
        for obj in bundle_env.objects:
            if obj.type.name == 'Font':
                original_font = bytes(obj.read_typetree().get('m_FontData') or b'')
                original_runtime_font_chars.update((chr(code) for code in cmap_for_font(original_font) if code >= 32 and code != 173))
    required_chars.update(original_runtime_font_chars)
    required_chars = {char for char in required_chars if ord(char) >= 32 and char != '\xad'}
    tmp_translation_chars = set(translations.target_chars) | set(''.join(auxiliary_translations.values()))
    template_tree = tmp_font_templates[0].read_typetree()
    tmp_target_chars = {char for char in tmp_translation_chars if ord(char) >= 32 and ord(char) != 173}
    tmp_target_font = ImageFont.truetype(str(args.font), int(round(template_tree['m_FaceInfo']['m_PointSize'])))
    tmp_target_chars = {character for character in tmp_target_chars if all(tmp_target_font.getmask2(character, mode='L', anchor='ls')[0].size)}
    missing_font_chars = sorted((char for char in required_chars if ord(char) >= 32 and ord(char) not in wenkai_cmap))
    if missing_font_chars:
        raise ValueError('霞鹜文楷 lacks required source/runtime glyphs: ' + ''.join(missing_font_chars[:80]))
    font_data = subset_font(args.font, required_chars)
    subset_cmap = cmap_for_font(font_data)
    missing_subset_chars = sorted((char for char in required_chars if ord(char) >= 32 and ord(char) != 173 and (ord(char) not in subset_cmap)))
    if missing_subset_chars:
        raise AssertionError('subset 霞鹜文楷 dropped required characters: ' + ''.join(missing_subset_chars[:80]))
    counts = Counter()
    counts['auxiliary_dynamic_name_placeholders_restored'] = auxiliary_stats['restored_dynamic_name_placeholders']
    unmatched = []
    translation_ledger = set()
    payloads = {}
    expected_scenarios = {}
    expected_ui_payloads = {}
    for resource_path in RESOURCE_PATHS[:2]:
        blob, expected = translate_scenario(source_map[resource_path], translations, counts, unmatched, translation_ledger)
        payloads[resource_path] = blob
        expected_scenarios[resource_path] = expected
    data_bundle, expected_data_strings = translate_selecters(source_map['//Data/data.unity3d'], counts, unmatched, translation_ledger)
    data_bundle, expected_auxiliary_strings = translate_auxiliary_assets(data_bundle, translations, auxiliary_translations, auxiliary_provenance, counts, translation_ledger)
    expected_data_strings.update(expected_auxiliary_strings)
    payloads['//Data/data.unity3d'] = data_bundle
    data_bundle, expected_ui = translate_scene_strings(data_bundle, counts, unmatched, translation_ledger)
    expected_ui_payloads['//Data/data.unity3d'] = expected_ui
    payloads['//Data/data.unity3d'] = data_bundle
    for resource_path in RESOURCE_PATHS[3:]:
        blob, expected = translate_scene_strings(source_map[resource_path], counts, unmatched, translation_ledger)
        expected_ui_payloads[resource_path] = expected
        blob, fonts = patch_font(blob, font_data, required_chars, counts)
        payloads[resource_path] = blob
    font_blob, font_expected = patch_font(payloads['//Data/data.unity3d'], font_data, required_chars, counts)
    font_blob, tmp_font_expected = patch_tmp_font_atlas(font_blob, args.font, tmp_target_chars, tmp_font_template_nodes, counts)
    payloads['//Data/data.unity3d'] = font_blob
    if counts['messages'] != 73047 or counts['options'] != 1314:
        raise AssertionError(f'unexpected text/option coverage: {dict(counts)}')
    if counts['message_missing'] or counts['message_ambiguous']:
        raise AssertionError('unmatched or ambiguous scenario source remains')
    if counts['selector_title_unmatched']:
        raise AssertionError('selector titles remain untranslated')
    if counts['name_label_unmatched']:
        raise AssertionError('name labels remain untranslated')
    romfs_paths = {path: path.lstrip('/') for path in RESOURCE_PATHS}
    payload_hashes = {path: hashlib.sha256(blob).hexdigest() for path, blob in payloads.items()}
    texture_checks = {}
    changed_texture_keys = {}
    for resource_path in RESOURCE_PATHS[2:]:
        original_textures = texture_fingerprints(source_map[resource_path])
        patched_textures = texture_fingerprints(payloads[resource_path])
        if original_textures != patched_textures:
            changed = {key for key in original_textures if original_textures[key] != patched_textures.get(key)}
            expected_font_atlas = {(tmp_font_expected['asset_file'], tmp_font_expected['texture_path_id'])}
            if resource_path != '//Data/data.unity3d' or changed != expected_font_atlas:
                raise AssertionError(f'non-font image/texture content changed in {resource_path}: {sorted(changed)[:8]!r}')
            changed_texture_keys[resource_path] = changed
        texture_checks[resource_path] = len(original_textures)
    ordered_ledger = sorted(translation_ledger)
    ledger_text = '\n'.join((json.dumps({'category': category, 'source': source, 'target': target, 'provenance': provenance}, ensure_ascii=False) for category, source, target, provenance in ordered_ledger)) + '\n'
    report = _ptp_config.value('text_mapping_ef7d1d0b85')
    report_path = args.work / 'patch_report.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (args.work / 'translation_license.txt').write_text(translations.license_text, encoding='utf-8')
    (args.work / 'translation_ledger.jsonl').write_text(ledger_text, encoding='utf-8')
    with zipfile.ZipFile(args.output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for resource_path, blob in payloads.items():
            archive.writestr(f'atmosphere/contents/{TITLE_ID}/romfs/{romfs_paths[resource_path]}', blob)
        archive.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        archive.writestr('翻译来源.jsonl', ledger_text)
        archive.writestr('安装说明.txt', f"《神々の悪戯 Unite Edition》简体中文文本补丁 v{PATCH_VERSION}\n适用标题 ID：{TITLE_ID}{_ptp_config.value('text_data_36530dbbd5')}")
        archive.writestr('SQLite译库许可.txt', translations.license_text)
        archive.writestr('霞鹜文楷_OFL.txt', (ROOT / '_shared' / 'fonts' / 'OFL.txt').read_bytes())
        archive.writestr('SHA256SUMS.txt', ''.join((f'{hashlib.sha256(blob).hexdigest()}  atmosphere/contents/{TITLE_ID}/romfs/{romfs_paths[path]}\n' for path, blob in payloads.items())))
    with zipfile.ZipFile(args.output) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise AssertionError(f'package ZIP CRC failure: {corrupt}')
        for resource_path, expected in expected_scenarios.items():
            member = f'atmosphere/contents/{TITLE_ID}/romfs/{romfs_paths[resource_path]}'
            readback = UnityPy.load(archive.read(member))
            actual = {(obj.assets_file.name, obj.path_id): obj.read().m_Script for obj in readback.objects if obj.type.name == 'TextAsset' and (obj.assets_file.name, obj.path_id) in expected}
            if actual != expected:
                raise AssertionError(f'final ZIP scenario verification failed: {resource_path}')
        for resource_path, expected in expected_ui_payloads.items():
            member = f'atmosphere/contents/{TITLE_ID}/romfs/{romfs_paths[resource_path]}'
            readback = UnityPy.load(archive.read(member))
            actual = {(obj.assets_file.name, obj.path_id): obj.read_typetree() for obj in readback.objects if obj.type.name == 'MonoBehaviour' and (obj.assets_file.name, obj.path_id) in expected}
            if actual != expected:
                raise AssertionError(f'final ZIP scene/UI verification failed: {resource_path}')
        data_member = f"atmosphere/contents/{TITLE_ID}/romfs/{romfs_paths['//Data/data.unity3d']}"
        data_readback = UnityPy.load(archive.read(data_member))
        actual_data_strings = {(obj.assets_file.name, obj.path_id): obj.read().m_Script for obj in data_readback.objects if obj.type.name == 'TextAsset' and (obj.assets_file.name, obj.path_id) in expected_data_strings}
        if actual_data_strings != expected_data_strings:
            raise AssertionError('final ZIP selector TextAsset verification failed')
        final_tmp_fonts = []
        for obj in data_readback.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            try:
                tree = obj.read_typetree(nodes=tmp_font_template_nodes, check_read=False)
            except Exception:
                continue
            if 'm_CharacterTable' in tree and tree.get('m_Name', '').endswith(' SDF'):
                final_tmp_fonts.append((obj, tree))
        if len(final_tmp_fonts) != 1:
            raise AssertionError(f'final ZIP TMP SDF font count mismatch: {len(final_tmp_fonts)}')
        tmp_font_obj, tmp_font_tree = final_tmp_fonts[0]
        tmp_characters = {row['m_Unicode']: row for row in tmp_font_tree['m_CharacterTable']}
        tmp_glyphs = {row['m_Index']: row for row in tmp_font_tree['m_GlyphTable']}
        for character, glyph_index in tmp_font_expected['characters'].items():
            if tmp_characters.get(ord(character), {}).get('m_GlyphIndex') != glyph_index:
                raise AssertionError(f'final ZIP TMP character mapping mismatch: U+{ord(character):04X}')
            glyph_rect = tmp_glyphs[glyph_index]['m_GlyphRect']
            if glyph_rect['m_X'] + glyph_rect['m_Width'] > tmp_font_expected['width']:
                raise AssertionError(f'final ZIP TMP glyph exceeds atlas width: U+{ord(character):04X}')
            if glyph_rect['m_Y'] + glyph_rect['m_Height'] > tmp_font_expected['height']:
                raise AssertionError(f'final ZIP TMP glyph exceeds atlas height: U+{ord(character):04X}')
        tmp_texture = next((obj for obj in data_readback.objects if obj.type.name == 'Texture2D' and obj.assets_file.name == tmp_font_expected['asset_file'] and (obj.path_id == tmp_font_expected['texture_path_id'])))
        if (tmp_texture.read().m_Width, tmp_texture.read().m_Height) != (tmp_font_expected['width'], tmp_font_expected['height']):
            raise AssertionError('final ZIP TMP SDF atlas dimensions mismatch')
        for resource_path in RESOURCE_PATHS[2:]:
            member = f'atmosphere/contents/{TITLE_ID}/romfs/{romfs_paths[resource_path]}'
            readback = UnityPy.load(archive.read(member))
            font_objects = [obj for obj in readback.objects if obj.type.name == 'Font']
            if len(font_objects) != 1:
                raise AssertionError(f'final ZIP has unexpected Font object count: {resource_path}')
            check_font = bytes(font_objects[0].read_typetree().get('m_FontData') or b'')
            if hashlib.sha256(check_font).digest() != hashlib.sha256(font_data).digest():
                raise AssertionError(f'final ZIP font mismatch: {resource_path}')
            check_font_names = font_objects[0].read_typetree().get('m_FontNames')
            if check_font_names != PATCH_FONT_NAMES:
                raise AssertionError(f'final ZIP font-name mismatch: {resource_path}')
    print(json.dumps({'output': str(args.output), 'bytes': args.output.stat().st_size, 'counts': dict(counts), 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
