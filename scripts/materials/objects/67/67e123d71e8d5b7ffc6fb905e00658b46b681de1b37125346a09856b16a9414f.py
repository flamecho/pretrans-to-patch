from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
import re
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any
import UnityPy
WORK = Path(_ptp_config.value('input_80a637ddbb'))
AUDIT = WORK / 'audit'
BASELINE_ZIP = Path(_ptp_config.value('input_2274f82fac'))
BASELINE_DIR = WORK / 'baseline-patch'
OUTPUT_DIR = Path(_ptp_config.value('input_b0ea157af6'))
OUTPUT_ZIP = OUTPUT_DIR / '[NS-JP]Le Mirage Mystique_v1.0.3_简体中文补丁_霞鹜文楷_20261204.zip'
BUILD_DIR = WORK / '_build_candidate_v103_20261204_final'
READBACK_DIR = WORK / '_readback_v103_20261204'
BASELINE_FONT_DIR = WORK / '_baseline_v102_font'
REPORT_DIR = Path(_ptp_config.value('input_ba18b5bd71'))
TITLE_ID = '0100E81024F40000'
ROMFS = f'atmosphere/contents/{TITLE_ID}/romfs'
BASE_REL = f'{ROMFS}/Data'
FONT_REL = f'{BASE_REL}/StreamingAssets/font/font_jp'
SCENARIO_REL = f'{BASE_REL}/StreamingAssets/scenario'
RESOURCES_REL = f'{BASE_REL}/resources.assets'
SHA_EXPECTED = 'a4f43dca9cd636479a51a3522226fc0dee904ceac379514c182f08d964b254c7'
WRAP_PATH = AUDIT / 'story_wrap_overrides_20261204.json'
UI_PATH = AUDIT / 'ui_translation_overrides_20261204.json'
AOC_SOURCE_PATH = AUDIT / 'aoc_translation_sources_20261204.json'
AOC_OVERLAY_PATH = AUDIT / 'aoc_translation_overlay_qa_20261204.json'
AOC_QA_PATH = AUDIT / 'aoc_translation_overlay_qa_20261204_report.json'
STORY_PROBE_PATH = AUDIT / 'story_runtime_text_probe.json'
FONT_PATH = BASELINE_FONT_DIR / 'font_jp'
NAME_TOKEN_RE = re.compile('\\[主人公\\]')
DIC_TOKEN_RE = re.compile('\\[dic no=[^\\]]+\\]')

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def decode_script(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode('utf-8-sig')
    return str(value).lstrip('\ufeff')

def retain_json_format(data: Any, original: str) -> str:
    had_bom = original.startswith('\ufeff')
    newline = '\r\n' if '\r\n' in original else '\n'
    text = json.dumps(data, ensure_ascii=False, indent=2).replace('\n', newline)
    return ('\ufeff' if had_bom else '') + text

def unique_text_asset(env, name: str):
    items = [obj for obj in env.objects if obj.type.name == 'TextAsset' and obj.peek_name() == name]
    if len(items) != 1:
        raise ValueError(f'expected one TextAsset named {name!r}, got {len(items)}')
    return items[0]

def read_text_asset(obj) -> str:
    return decode_script(obj.read_typetree()['m_Script'])

def save_text_asset(env, obj, text: str) -> None:
    tree = obj.read_typetree()
    old_value = tree['m_Script']
    tree['m_Script'] = text.encode('utf-8') if isinstance(old_value, (bytes, bytearray)) else text
    obj.save_typetree(tree)

def update_json_asset(env, obj, mutator) -> dict:
    tree = obj.read_typetree()
    old_value = tree['m_Script']
    original = decode_script(old_value)
    data = json.loads(original)
    details = mutator(data)
    updated = retain_json_format(data, original)
    tree['m_Script'] = updated.encode('utf-8') if isinstance(old_value, (bytes, bytearray)) else updated
    obj.save_typetree(tree)
    return details

def split_physical_lines(script: str) -> tuple[list[str], list[str]]:
    parts = script.splitlines(keepends=True)
    lines: list[str] = []
    endings: list[str] = []
    for part in parts:
        if part.endswith('\r\n'):
            lines.append(part[:-2])
            endings.append('\r\n')
        elif part.endswith('\n') or part.endswith('\r'):
            lines.append(part[:-1])
            endings.append(part[-1:])
        else:
            lines.append(part)
            endings.append('')
    return (lines, endings)

def mainline_edit(output_path: Path, wrap_rows: list[dict]) -> dict:
    source_path = BASELINE_DIR / SCENARIO_REL.replace('/', '\\') / 'scenario01'
    env = UnityPy.load(str(source_path))
    obj = unique_text_asset(env, 'ScenarioData')
    details: dict[str, Any] = {'updated': 0, 'records': []}

    def apply(data):
        targets = {int(target['scenarioID']): target for target in data['target']}
        for record in wrap_rows:
            sid = int(record['scenarioID'])
            idx = int(record['text_index'])
            target = targets[sid]
            before = target['text'][idx]
            if before != record['before']:
                raise ValueError(f'mainline source assertion failed at {sid}/{idx}: {before!r}')
            after = record['after']
            if after.count('\n') != int(record['source_breaks']):
                raise ValueError(f'mainline wrap count mismatch at {sid}/{idx}')
            if Counter(NAME_TOKEN_RE.findall(before)) != Counter(NAME_TOKEN_RE.findall(after)):
                raise ValueError(f'mainline protagonist token changed at {sid}/{idx}')
            if Counter(DIC_TOKEN_RE.findall(before)) != Counter(DIC_TOKEN_RE.findall(after)):
                raise ValueError(f'mainline dictionary token changed at {sid}/{idx}')
            target['text'][idx] = after
            details['records'].append({'scenarioID': sid, 'text_index': idx, 'before': before, 'after': after, 'breaks': after.count('\n')})
        details['updated'] = len(details['records'])
        return details
    update_json_asset(env, obj, apply)
    env.save(pack='original', out_path=str(output_path.parent))
    if not output_path.is_file():
        raise FileNotFoundError(output_path)
    return {**details, 'source_sha256': sha256(source_path.read_bytes()), 'output_sha256': sha256(output_path.read_bytes()), 'output_path': str(output_path)}

def aoc_edit(output_root: Path, sources: dict, overlay: dict) -> dict:
    source_root = WORK / 'source-libHac-extract' / TITLE_ID / 'romfs' / 'Data' / 'StreamingAssets' / 'scenario'
    results = {'bundles': {}, 'visible_rows': 0, 'speaker_values_changed': 0, 'physical_lines_changed': 0}
    for bundle in sources['bundles']:
        bundle_name = bundle['name']
        source_bundle = source_root / bundle_name
        if sha256(source_bundle.read_bytes()) != bundle['source_sha256']:
            raise ValueError(f'AOC source bundle hash changed: {bundle_name}')
        env = UnityPy.load(str(source_bundle))
        asset_objects = {obj.peek_name(): obj for obj in env.objects if obj.type.name == 'TextAsset'}
        if len(asset_objects) != 8:
            raise ValueError(f'unexpected TextAsset count in {bundle_name}: {len(asset_objects)}')
        data_obj = asset_objects['ScenarioData']
        data_tree = data_obj.read_typetree()
        data_raw = decode_script(data_tree['m_Script'])
        data = json.loads(data_raw)
        scenariolist = json.loads(decode_script(asset_objects['scenariolist'].read_typetree()['m_Script']))
        script_names = {int(value): key for key, value in zip(scenariolist['keys'], scenariolist['values'])}
        source_scenarios = {int(sc['scenario_id']): sc for sc in bundle['scenarios']}
        targets = {int(target['scenarioID']): target for target in data['target']}
        if set(source_scenarios) != set(targets):
            raise ValueError(f'AOC scenario selector set changed in {bundle_name}')
        translated_by_asset: dict[str, str] = {}
        for sid, source_scenario in source_scenarios.items():
            target = targets[sid]
            script_name = source_scenario['script_asset']
            if script_names.get(sid) != script_name:
                raise ValueError(f'AOC file/scenario mapping changed: {bundle_name}/{sid}')
            script_obj = asset_objects[script_name]
            script_text = decode_script(script_obj.read_typetree()['m_Script'])
            if sha256(script_text.encode('utf-8')) != source_scenario['source_script_sha256']:
                raise ValueError(f'AOC script hash changed: {bundle_name}/{script_name}')
            lines, endings = split_physical_lines(script_text)
            if lines != target['scriptText_Line']:
                raise ValueError(f'AOC scriptText_Line does not mirror source TextAsset: {bundle_name}/{script_name}')
            row_translations = overlay['entries'].get(str(sid), {})
            expected_rows = source_scenario['source_rows']
            expected_visible = {str(row['index']): row for row in expected_rows if row['visible'] and row['source_text']}
            if set(row_translations) != set(expected_visible):
                raise ValueError(f'AOC translation selector mismatch for {sid}')
            touched_lines: set[int] = set()
            for row in expected_rows:
                idx = int(row['index'])
                source_text = row['source_text']
                source_name = row['source_talk_name']
                start = int(row['line_start'])
                if target['text'][idx] != source_text:
                    raise ValueError(f'AOC data source assertion failed at {sid}/{idx}')
                if row['visible'] and source_text:
                    translation = row_translations[str(idx)]
                    if translation.count('\n') != source_text.count('\n'):
                        raise ValueError(f'AOC line-count mismatch at {sid}/{idx}')
                    if Counter(NAME_TOKEN_RE.findall(translation)) != Counter(NAME_TOKEN_RE.findall(source_text)):
                        raise ValueError(f'AOC protagonist token changed at {sid}/{idx}')
                    new_lines = translation.split('\n')
                    name_offset = 1 if source_name else 0
                    old_visible_lines = row['source_visible_lines']
                    positions = list(range(start + name_offset, start + name_offset + len(old_visible_lines)))
                    if [lines[pos] for pos in positions] != old_visible_lines:
                        raise ValueError(f'AOC script text source assertion failed at {sid}/{idx}')
                    if len(new_lines) != len(positions):
                        raise ValueError(f'AOC physical lines mismatch at {sid}/{idx}')
                    for pos, replacement in zip(positions, new_lines):
                        lines[pos] = replacement
                        touched_lines.add(pos)
                    target['text'][idx] = translation
                    results['visible_rows'] += 1
                if source_name and source_name in overlay['speaker_names']:
                    new_name = overlay['speaker_names'][source_name]
                    if idx >= len(target['talkName']):
                        raise ValueError(f'AOC speaker index missing at {sid}/{idx}')
                    if target['talkName'][idx] != source_name:
                        raise ValueError(f'AOC speaker source assertion failed at {sid}/{idx}')
                    if new_name != source_name:
                        if lines[start] != source_name:
                            raise ValueError(f'AOC script speaker source assertion failed at {sid}/{idx}')
                        lines[start] = new_name
                        touched_lines.add(start)
                        target['talkName'][idx] = new_name
                        results['speaker_values_changed'] += 1
            target['scriptText_Line'] = lines
            target['scriptText'] = ''.join((line + ending for line, ending in zip(lines, endings)))
            translated_by_asset[script_name] = target['scriptText']
            results['physical_lines_changed'] += len(touched_lines)
        for script_name, translated_script in translated_by_asset.items():
            script_obj = asset_objects[script_name]
            tree = script_obj.read_typetree()
            old = tree['m_Script']
            tree['m_Script'] = translated_script.encode('utf-8') if isinstance(old, (bytes, bytearray)) else translated_script
            script_obj.save_typetree(tree)
        updated_data_text = retain_json_format(data, data_raw)
        data_tree['m_Script'] = updated_data_text.encode('utf-8') if isinstance(data_tree['m_Script'], (bytes, bytearray)) else updated_data_text
        data_obj.save_typetree(data_tree)
        output_dir = output_root / bundle_name
        output_dir.mkdir(parents=True, exist_ok=True)
        env.save(pack='original', out_path=str(output_dir))
        output_bundle = output_dir / bundle_name
        if not output_bundle.is_file():
            raise FileNotFoundError(output_bundle)
        results['bundles'][bundle_name] = {'source_sha256': bundle['source_sha256'], 'output_sha256': sha256(output_bundle.read_bytes()), 'output_path': str(output_bundle), 'script_asset_count': len(translated_by_asset)}
    if results['visible_rows'] != 909:
        raise ValueError(f"expected 909 visible AOC records, got {results['visible_rows']}")
    return results

def resources_edit(output_path: Path, ui: dict) -> dict:
    source_path = BASELINE_DIR / RESOURCES_REL.replace('/', '\\')
    env = UnityPy.load(str(source_path))
    expected_bgm = {'bgm_01': 'Le Mirage Mystique', 'bgm_02': 'Sunny Parade', 'bgm_03': 'Sunset Promenade', 'bgm_04': 'Midnight Mirage', 'bgm_05': 'Gilded Afternoon', 'bgm_06': 'Elegant Lounge', 'bgm_07': 'Frozen Grace', 'bgm_08': 'Undercover Noir', 'bgm_09': 'Crescent Whisper', 'bgm_10': 'Clumsy Steps', 'bgm_11': 'Joyful Excursion', 'bgm_12': 'Soft Sea Breeze', 'bgm_13': 'Cold Table', 'bgm_14': 'Quiet Deduction', 'bgm_15': 'Lurking Doubt', 'bgm_16': 'Beautiful Nightmare', 'bgm_17': 'Silent Goodbye', 'bgm_18': 'Flash Encounter', 'bgm_19': 'Crimson Conflict', 'bgm_20': 'The Checkmate', 'bgm_21': 'Coastal Walk', 'bgm_22': 'Trembling Lips', 'bgm_23': 'Abyss', 'bgm_24': 'Lost in Waves', 'bgm_25': 'Beyond the Mirage'}
    expected_song = _ptp_config.value('expected_song_4ef9f01b5e')
    expected_opening = _ptp_config.value('expected_opening_af7bb5de18')
    for asset_name in ('bgmlist', 'songlist', '_opening'):
        obj = unique_text_asset(env, asset_name)
        original = read_text_asset(obj)
        data = json.loads(original)
        if asset_name == 'bgmlist':
            entries = {row['file']: row for row in data['list']}
            if set(entries) != set(ui['bgmlist']) or len(entries) != 25:
                raise ValueError('bgmlist source selector set changed')
            for file_name, title in expected_bgm.items():
                if entries[file_name]['title'] != title:
                    raise ValueError(f'bgmlist source assertion failed at {file_name}')
            for file_name, title in ui['bgmlist'].items():
                entries[file_name]['title'] = title
        elif asset_name == 'songlist':
            entries = {row['file']: row for row in data['list']}
            if set(entries) != set(ui['songlist']) or len(entries) != 9:
                raise ValueError('songlist source selector set changed')
            for file_name, title in expected_song.items():
                if entries[file_name]['title'] != title:
                    raise ValueError(f'songlist source assertion failed at {file_name}')
            for file_name, title in ui['songlist'].items():
                entries[file_name]['title'] = title
        else:
            word_slots = [word for subtitle in data['subtitles'] for word in subtitle.get('words', [])]
            if len(word_slots) != 12 or [word.get('text', '') for word in word_slots] != expected_opening:
                raise ValueError('_opening lyric source assertion failed')
            if len(ui['opening']) != 12:
                raise ValueError('_opening target lyric count changed')
            for word, translated in zip(word_slots, ui['opening']):
                word['text'] = translated
        save_text_asset(env, obj, retain_json_format(data, original))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    env.save(pack='original', out_path=str(output_path.parent))
    if not output_path.is_file():
        raise FileNotFoundError(output_path)
    return {'source_sha256': sha256(source_path.read_bytes()), 'output_sha256': sha256(output_path.read_bytes()), 'output_path': str(output_path), 'bgmlist_titles': 25, 'songlist_titles': 9, 'opening_word_segments': 12}

def font_coverage(font_file: Path, wrap_rows: list[dict], overlay: dict, ui: dict) -> dict:
    env = UnityPy.load(str(font_file))
    faces = [obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and (obj.peek_name() or '').endswith(' SDF')]
    main = next((obj for obj in faces if obj.peek_name() == 'FOT-TsukuBMinPr6-D SDF')).read_typetree()
    mapped = {int(entry['m_Unicode']) for entry in main['m_CharacterTable']}
    required: set[int] = set()
    for row in wrap_rows:
        required.update(map(ord, row['after']))
    for scenario in overlay['entries'].values():
        for translation in scenario.values():
            required.update(map(ord, translation))
    for value in overlay['speaker_names'].values():
        required.update(map(ord, value))
    for group in ('bgmlist', 'songlist'):
        for value in ui[group].values():
            required.update(map(ord, value))
    for value in ui['opening']:
        required.update(map(ord, value))
    controls = {9, 10, 13, 27}
    missing = sorted((cp for cp in required - controls if cp not in mapped))
    if missing:
        raise ValueError('replacement font lacks translated glyphs: ' + ' '.join((f'U+{cp:04X}' for cp in missing)))
    return {'font_sha256': sha256(font_file.read_bytes()), 'face_count': len(faces), 'character_count': len(mapped), 'required_distinct_characters': len(required - controls), 'missing_count': 0, 'blank_control_codepoints_ignored': sorted((f'U+{cp:04X}' for cp in controls & required))}

def manifest_bytes(payloads: dict[str, bytes]) -> bytes:
    runtime_paths = sorted((path for path in payloads if path.startswith('atmosphere/contents/')))
    return ''.join((f'{sha256(payloads[path])}  {path}\n' for path in runtime_paths)).encode('utf-8')

def ensure_baseline_font() -> None:
    with zipfile.ZipFile(BASELINE_ZIP, 'r') as archive:
        payload = archive.read(FONT_REL)
    if FONT_PATH.exists():
        if FONT_PATH.read_bytes() != payload:
            raise ValueError('cached v1.0.2 font differs from the baseline ZIP')
        return
    BASELINE_FONT_DIR.mkdir(parents=True, exist_ok=False)
    FONT_PATH.write_bytes(payload)

def main() -> None:
    if not BASELINE_ZIP.is_file():
        raise FileNotFoundError(BASELINE_ZIP)
    if sha256(BASELINE_ZIP.read_bytes()) != SHA_EXPECTED:
        raise ValueError('v1.0.2 baseline ZIP hash changed')
    if OUTPUT_ZIP.exists():
        raise FileExistsError(f'refusing to overwrite release: {OUTPUT_ZIP}')
    if BUILD_DIR.exists() or READBACK_DIR.exists():
        raise FileExistsError('candidate or readback directory already exists')
    wrap_rows = json.loads(WRAP_PATH.read_text(encoding='utf-8-sig'))
    ui = json.loads(UI_PATH.read_text(encoding='utf-8-sig'))
    sources = json.loads(AOC_SOURCE_PATH.read_text(encoding='utf-8-sig'))
    overlay = json.loads(AOC_OVERLAY_PATH.read_text(encoding='utf-8-sig'))
    qa = json.loads(AOC_QA_PATH.read_text(encoding='utf-8-sig'))
    ensure_baseline_font()
    if any((qa[key] for key in ('missing_count', 'extra_selector_count', 'newline_mismatch_count', 'dynamic_macro_mismatch_count', 'unknown_placeholder_count'))):
        raise ValueError('AOC translation QA no longer passes')
    font_audit = font_coverage(FONT_PATH, wrap_rows, overlay, ui)
    BUILD_DIR.mkdir(exist_ok=True)
    mainline_dir = BUILD_DIR / 'scenario01'
    mainline_dir.mkdir(exist_ok=True)
    mainline_result = mainline_edit(mainline_dir / 'scenario01', wrap_rows)
    aoc_root = BUILD_DIR / 'aoc'
    aoc_root.mkdir()
    aoc_result = aoc_edit(aoc_root, sources, overlay)
    resources_path = BUILD_DIR / 'resources' / 'resources.assets'
    resources_result = resources_edit(resources_path, ui)
    replacements: dict[str, bytes] = {f'{SCENARIO_REL}/scenario01': (mainline_dir / 'scenario01').read_bytes(), f'{SCENARIO_REL}/scenario_aoc01': (aoc_root / 'scenario_aoc01' / 'scenario_aoc01').read_bytes(), f'{SCENARIO_REL}/scenario_aoc02': (aoc_root / 'scenario_aoc02' / 'scenario_aoc02').read_bytes(), RESOURCES_REL: resources_path.read_bytes(), FONT_REL: FONT_PATH.read_bytes()}
    with zipfile.ZipFile(BASELINE_ZIP, 'r') as source:
        if source.testzip() is not None:
            raise ValueError('baseline ZIP CRC test failed')
        base_names = [info.filename for info in source.infolist()]
        if len(base_names) != len(set(base_names)):
            raise ValueError('baseline ZIP contains duplicate names')
        for name in (RESOURCES_REL, f'{SCENARIO_REL}/scenario01'):
            archived = source.read(name)
            extracted = (BASELINE_DIR / name.replace('/', '\\')).read_bytes()
            if archived != extracted:
                raise ValueError(f'baseline extracted payload differs from ZIP: {name}')
        if source.read(FONT_REL) != FONT_PATH.read_bytes():
            raise ValueError('extracted v1.0.2 font differs from the baseline ZIP')
        unchanged_runtime = {f'{BASE_REL}/Managed/Metadata/global-metadata.dat': source.read(f'{BASE_REL}/Managed/Metadata/global-metadata.dat'), f'{BASE_REL}/StreamingAssets/scene/scene_jp': source.read(f'{BASE_REL}/StreamingAssets/scene/scene_jp')}
        replacements['SHA256SUMS.txt'] = manifest_bytes(replacements | unchanged_runtime)
        with zipfile.ZipFile(OUTPUT_ZIP, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
            output.comment = source.comment
            for info in source.infolist():
                if info.is_dir():
                    directory_info = zipfile.ZipInfo(info.filename, info.date_time)
                    directory_info.compress_type = zipfile.ZIP_STORED
                    directory_info.external_attr = info.external_attr
                    directory_info.create_system = info.create_system
                    output.writestr(directory_info, b'')
                    continue
                payload = replacements.get(info.filename, source.read(info.filename))
                new_info = zipfile.ZipInfo(info.filename, info.date_time)
                new_info.compress_type = info.compress_type
                new_info.external_attr = info.external_attr
                new_info.create_system = info.create_system
                new_info.flag_bits = info.flag_bits
                new_info.extra = info.extra
                new_info.comment = info.comment
                output.writestr(new_info, payload, compress_type=info.compress_type, compresslevel=9)
            for name, payload in replacements.items():
                if name in base_names:
                    continue
                new_info = zipfile.ZipInfo(name, (2026, 12, 4, 0, 0, 0))
                new_info.compress_type = zipfile.ZIP_DEFLATED
                new_info.create_system = 3
                new_info.external_attr = 33188 << 16
                output.writestr(new_info, payload, compresslevel=9)
            readme = _ptp_config.value('text_data_c0bf77804f')
            readme_info = zipfile.ZipInfo('README_简体中文补丁.md', (2026, 12, 4, 0, 0, 0))
            readme_info.compress_type = zipfile.ZIP_DEFLATED
            readme_info.create_system = 3
            readme_info.external_attr = 33188 << 16
            output.writestr(readme_info, readme.encode('utf-8'), compresslevel=9)
            docs = _ptp_config.value('text_data_5c17994016')
            docs_info = zipfile.ZipInfo('docs/补译与排版说明.md', (2026, 12, 4, 0, 0, 0))
            docs_info.compress_type = zipfile.ZIP_DEFLATED
            docs_info.create_system = 3
            docs_info.external_attr = 33188 << 16
            output.writestr(docs_info, docs.encode('utf-8'), compresslevel=9)
    READBACK_DIR.mkdir()
    with zipfile.ZipFile(OUTPUT_ZIP, 'r') as archive:
        if archive.testzip() is not None:
            raise ValueError('candidate ZIP CRC test failed')
        names = [info.filename for info in archive.infolist()]
        if len(names) != len(set(names)):
            raise ValueError('candidate ZIP contains duplicate paths')
        for name in replacements:
            target_path = READBACK_DIR / name.replace('/', '\\')
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(archive.read(name))
        manifest_text = archive.read('SHA256SUMS.txt').decode('utf-8')
        manifest_rows = [line.split('  ', 1) for line in manifest_text.splitlines() if line.strip()]
        manifest_map = {name: digest for digest, name in manifest_rows}
        for name, digest in manifest_map.items():
            if sha256(archive.read(name)) != digest:
                raise ValueError(f'manifest hash mismatch: {name}')
        if len(manifest_map) != 7:
            raise ValueError(f'unexpected runtime manifest count: {len(manifest_map)}')
        for name in names:
            if name.startswith('atmosphere/') and (not name.endswith('/')):
                if name not in manifest_map:
                    raise ValueError(f'runtime member omitted from manifest: {name}')
        with zipfile.ZipFile(BASELINE_ZIP, 'r') as old:
            replacement_names = set(replacements)
            for name in old.namelist():
                if name not in replacement_names and old.read(name) != archive.read(name):
                    raise ValueError(f'untouched base member differs: {name}')
            additions = sorted(set(names) - set(old.namelist()))
            expected_additions = sorted([f'{SCENARIO_REL}/scenario_aoc01', f'{SCENARIO_REL}/scenario_aoc02', 'README_简体中文补丁.md', 'docs/补译与排版说明.md'])
            if additions != expected_additions:
                raise ValueError(f'unexpected package additions: {additions}')
    packaged_main = READBACK_DIR / f'{SCENARIO_REL}/scenario01'.replace('/', '\\')
    env = UnityPy.load(str(packaged_main))
    scenario_data = json.loads(decode_script(unique_text_asset(env, 'ScenarioData').read_typetree()['m_Script']))
    target_map = {int(target['scenarioID']): target for target in scenario_data['target']}
    for row in wrap_rows:
        value = target_map[int(row['scenarioID'])]['text'][int(row['text_index'])]
        if value != row['after'] or value.count('\n') != int(row['source_breaks']):
            raise ValueError(f"packaged mainline record mismatch at {row['scenarioID']}/{row['text_index']}")
    aoc_verified = 0
    speaker_verified = 0
    for bundle in sources['bundles']:
        packaged_bundle = READBACK_DIR / f"{SCENARIO_REL}/{bundle['name']}".replace('/', '\\')
        env = UnityPy.load(str(packaged_bundle))
        text_assets = {obj.peek_name(): obj for obj in env.objects if obj.type.name == 'TextAsset'}
        data = json.loads(decode_script(text_assets['ScenarioData'].read_typetree()['m_Script']))
        targets = {int(target['scenarioID']): target for target in data['target']}
        for scenario in bundle['scenarios']:
            sid = int(scenario['scenario_id'])
            target = targets[sid]
            script = decode_script(text_assets[scenario['script_asset']].read_typetree()['m_Script'])
            if script.splitlines() != target['scriptText_Line']:
                raise ValueError(f'packaged AOC script line mirror mismatch: {sid}')
            if script != target['scriptText']:
                raise ValueError(f'packaged AOC script mirror mismatch: {sid}')
            for row in scenario['source_rows']:
                if not row['visible'] or not row['source_text']:
                    continue
                idx = int(row['index'])
                value = target['text'][idx]
                if value != overlay['entries'][str(sid)][str(idx)]:
                    raise ValueError(f'packaged AOC text mismatch at {sid}/{idx}')
                if value.count('\n') != row['source_text'].count('\n'):
                    raise ValueError(f'packaged AOC line count mismatch at {sid}/{idx}')
                aoc_verified += 1
                source_name = row['source_talk_name']
                if source_name and source_name in overlay['speaker_names']:
                    if target['talkName'][idx] != overlay['speaker_names'][source_name]:
                        raise ValueError(f'packaged AOC speaker mismatch at {sid}/{idx}')
                    speaker_verified += 1
    packaged_resources = READBACK_DIR / RESOURCES_REL.replace('/', '\\')
    env = UnityPy.load(str(packaged_resources))
    bgm_data = json.loads(read_text_asset(unique_text_asset(env, 'bgmlist')))
    song_data = json.loads(read_text_asset(unique_text_asset(env, 'songlist')))
    opening = json.loads(read_text_asset(unique_text_asset(env, '_opening')))
    if {row['file']: row['title'] for row in bgm_data['list']} != ui['bgmlist']:
        raise ValueError('packaged bgmlist translations did not round trip')
    if {row['file']: row['title'] for row in song_data['list']} != ui['songlist']:
        raise ValueError('packaged songlist translations did not round trip')
    opening_texts = [word['text'] for subtitle in opening['subtitles'] for word in subtitle.get('words', [])]
    if opening_texts != ui['opening']:
        raise ValueError('packaged _opening subtitles did not round trip')
    packaged_font = READBACK_DIR / FONT_REL.replace('/', '\\')
    final_font_audit = font_coverage(packaged_font, wrap_rows, overlay, ui)
    artifact_sha = sha256(OUTPUT_ZIP.read_bytes())
    artifact_size = OUTPUT_ZIP.stat().st_size
    report = _ptp_config.value('text_mapping_461f6e2622')
    report_path = REPORT_DIR / '最终静态验收_v1.0.3_20261204.json'
    if report_path.exists():
        raise FileExistsError(report_path)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
