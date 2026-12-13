from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_ba5afa8e1d'))
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
ASSETS = AUDIT / 'font_candidates' / 'user_selected_20261203'
SHARED = Path(_ptp_config.value('input_163501517f'))
DB = WORK / 'translations' / '雅恋～MIYAKO～ あわゆきのうたげ.sqlite'
OUTPUT = AUDIT / 'user_selected_font_full_coverage_20261203_r3.json'
FONT_ASSETS = WORK / 'plain' / 'font_psb'
FONT_RESOURCES = [f'textfont{font_index}_{size}_{variant}' for font_index in range(6) for size in (8, 16, 24) for variant in (0, 1)]
FACE_FILES = {'font_0_hei_400': ASSETS / 'LXGW975HeiSC-400W.ttf', 'font_1_wenkai_light': SHARED / 'LXGWWenKai-Light.ttf', 'font_2_yuan_400': ASSETS / 'LXGW975YuanSC-400W.ttf', 'font_3_hei_400': ASSETS / 'LXGW975HeiSC-400W.ttf', 'font_4_hei_400': ASSETS / 'LXGW975HeiSC-400W.ttf', 'font_5_yuan_400': ASSETS / 'LXGW975YuanSC-400W.ttf'}
PROPOSAL_FILES = ('aux_translation_proposals.json', 'scene_title_translation_proposals.json', 'replay_translation_proposals.json', 'system_prompt_translation_proposals.json')

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def add_text(char_sources: dict[str, set[str]], text: object, source: str) -> None:
    if not isinstance(text, str):
        return
    for char in text:
        if char in '\r\n\t' or ord(char) < 32:
            continue
        char_sources[char].add(source)

def main() -> None:
    char_sources: dict[str, set[str]] = defaultdict(set)
    corpus_counts: Counter[str] = Counter()
    proposal_surface_counts: Counter[str] = Counter()
    proposal_item_counts: Counter[str] = Counter()
    db_uri = f'file:{DB.as_posix()}?mode=ro'
    with sqlite3.connect(db_uri, uri=True) as connection:
        for row_id, source, machine_trans in connection.execute('SELECT id, source, machineTrans FROM artificialtrans ORDER BY id'):
            try:
                translations = json.loads(machine_trans or '{}')
            except json.JSONDecodeError:
                corpus_counts['database_invalid_json'] += 1
                continue
            target = translations.get('rengong')
            if isinstance(target, str) and target:
                corpus_counts['database_translation_rows'] += 1
                add_text(char_sources, target, f'sqlite:artificialtrans.id={row_id}')
    for filename in PROPOSAL_FILES:
        path = AUDIT / filename
        document = json.loads(path.read_text(encoding='utf-8'))
        items = document.get('items', [])
        if not isinstance(items, list):
            raise TypeError(f'Expected an items list in {path}')
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            surface = str(item.get('surface') or filename.removesuffix('.json'))
            target = item.get('target')
            if isinstance(target, str) and target:
                proposal_surface_counts[surface] += 1
                proposal_item_counts[filename] += 1
                add_text(char_sources, target, f'{filename}:items[{index}]')
    required = set(char_sources)
    resource_mappings = {}
    for resource_name in FONT_RESOURCES:
        path = FONT_ASSETS / f'{resource_name}.json'
        if not path.is_file():
            raise FileNotFoundError(path)
        tree = json.loads(path.read_text(encoding='utf-8-sig'))
        resource_mappings[resource_name] = set(tree['code'])
    missing_by_face: dict[str, list[str]] = {}
    face_reports = []
    for face_name, font_path in FACE_FILES.items():
        if not font_path.is_file():
            raise FileNotFoundError(font_path)
        font = TTFont(font_path, lazy=True)
        try:
            cmap = font.getBestCmap() or {}
            available = {chr(codepoint) for codepoint, glyph_name in cmap.items() if glyph_name != '.notdef'}
            missing = sorted(required - available, key=ord)
            missing_by_face[face_name] = missing
            font_slot = int(face_name.split('_', 2)[1])
            native_mapping = resource_mappings[f'textfont{font_slot}_16_0']
            unmapped_native_glyphs = sorted(native_mapping - available, key=ord)
            face_reports.append({'face': face_name, 'file': str(font_path), 'sha256': sha256(font_path), 'cmap_codepoint_count': len(cmap), 'missing_count': len(missing), 'missing': missing, 'missing_codepoints': [f'U+{ord(char):04X}' for char in missing], 'reference_resource': f'textfont{font_slot}_16_0', 'unmapped_native_glyph_count': len(unmapped_native_glyphs), 'unmapped_native_glyph_sample': unmapped_native_glyphs[:80]})
        finally:
            font.close()
    resource_reports = []
    for resource_name, mapping in resource_mappings.items():
        missing = sorted(required - mapping, key=ord)
        resource_reports.append({'resource': resource_name, 'native_mapping_count': len(mapping), 'required_mapping_missing_count': len(missing), 'required_mapping_missing_sample': missing[:80], 'required_mapping_complete': not missing})
    cmap_complete = all((not missing for missing in missing_by_face.values()))
    native_mapping_complete = all((not required - mapping for mapping in resource_mappings.values()))
    report = {'status': 'MISSING_GLYPHS' if not cmap_complete else 'PASS' if native_mapping_complete else 'MAPPING_EXTENSION_REQUIRED', 'font_cmap_status': 'PASS' if cmap_complete else 'MISSING_GLYPHS', 'native_lookup_mapping_status': 'PASS' if native_mapping_complete else 'INCOMPLETE', 'read_only_inputs': [str(DB), *[str(AUDIT / name) for name in PROPOSAL_FILES]], 'font_mapping': {name: str(path) for name, path in FACE_FILES.items()}, 'corpus_counts': dict(corpus_counts), 'proposal_items_with_targets': dict(proposal_item_counts), 'proposal_surface_counts': dict(proposal_surface_counts), 'unique_required_character_count': len(required), 'required_characters': ''.join(sorted(required, key=ord)), 'checked_native_font_resources': len(resource_mappings), 'native_mapping_resource_reports': resource_reports, 'faces': face_reports, 'limitations': ['This audits cmap coverage for database translations and existing visible-surface proposals, plus the code maps in all 36 extracted PSP font resources.', 'MAPPING_EXTENSION_REQUIRED means the selected desktop font has the needed glyphs but the corresponding PSP font code map does not yet index them.', 'It does not prove raster quality, texture-page capacity, rewritten archive integrity, or runtime display.', 'Translated dynamic user-entered names are outside the finite corpus and require a documented policy.']}
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': report['status'], 'font_cmap_status': report['font_cmap_status'], 'native_lookup_mapping_status': report['native_lookup_mapping_status'], 'database_translation_rows': corpus_counts['database_translation_rows'], 'unique_required_character_count': len(required), 'checked_native_font_resources': len(resource_mappings), 'mapping_missing_counts_by_size': {size: {'resources': sum((item['resource'].split('_')[1] == str(size) for item in resource_reports)), 'max_missing': max((item['required_mapping_missing_count'] for item in resource_reports if item['resource'].split('_')[1] == str(size)))} for size in (8, 16, 24)}, 'proposal_surface_counts': dict(proposal_surface_counts), 'faces': [{'face': item['face'], 'missing_count': item['missing_count'], 'missing': item['missing']} for item in face_reports], 'output': str(OUTPUT)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
