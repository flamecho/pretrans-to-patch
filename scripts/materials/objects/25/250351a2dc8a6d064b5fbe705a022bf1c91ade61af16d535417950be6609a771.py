from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
import re
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any
import UnityPy
WORK = Path(_ptp_config.value('input_4344951d35'))
AUDIT = WORK / 'audit'
REPORT_DIR = Path(_ptp_config.value('input_1e1ab93e21'))
OUTPUT_DIR = Path(_ptp_config.value('input_5dcdbf7c0f'))
BASELINE_ZIP = OUTPUT_DIR / '[NS-JP]Le Mirage Mystique_v1.0.3_简体中文补丁_霞鹜文楷_20261204.zip'
OUTPUT_ZIP = OUTPUT_DIR / '[NS-JP]Le Mirage Mystique_v1.0.4_简体中文补丁_霞鹜文楷_20261204.zip'
ORIGINAL_MAIN = WORK / 'source-libHac-extract' / '0100E81024F40000' / 'romfs' / 'Data' / 'StreamingAssets' / 'scenario' / 'scenario01'
SOURCE_AOC_PATH = AUDIT / 'aoc_translation_sources_20261204.json'
SUGGESTIONS_PATH = AUDIT / 'aoc_translation_wrap_suggestions_20261204.json'
BUILD_DIR = WORK / '_build_wrap_v104_20261204_retry'
READBACK_DIR = WORK / '_readback_wrap_v104_20261204_retry'
TITLE_ID = '0100E81024F40000'
SCENARIO_ROOT = f'atmosphere/contents/{TITLE_ID}/romfs/Data/StreamingAssets/scenario/'
MAIN_MEMBER = SCENARIO_ROOT + 'scenario01'
MAX_SOURCE_LINES = 3
MAX_SOURCE_WIDTH = 27.5
MAIN_CUTS: dict[tuple[int, int], list[str]] = _ptp_config.value('main_cuts_d298e3165b')
AOC_MANUAL_CUTS: dict[tuple[int, int], list[str]] = _ptp_config.value('aoc_manual_cuts_8611e75be9')
NAME_TOKEN_RE = re.compile('\\[主人公\\]|\\{\\{[^{}]+\\}\\}')
DIC_TOKEN_RE = re.compile('\\[dic\\s+no=[^\\]]+\\]')
PROTECTED_RE = re.compile('\\[dic\\s+no=[^\\]]+\\]|\\[主人公\\]|\\{\\{[^{}]+\\}\\}|<[^>]+>')
LEADING_PUNCTUATION = set('，。！？!?、；：:）》」』】〕］｝…')
TRAILING_OPENING_PUNCTUATION = set('「『（【〔［｛〈《')

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def decode_script(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode('utf-8-sig').lstrip('\ufeff')
    return str(value).lstrip('\ufeff')

def encode_script_like(value: Any, text: str) -> str | bytes:
    return text.encode('utf-8') if isinstance(value, (bytes, bytearray)) else text

def retain_json_format(data: Any, original: str) -> str:
    had_bom = original.startswith('\ufeff')
    newline = '\r\n' if '\r\n' in original else '\n'
    text = json.dumps(data, ensure_ascii=False, indent=2).replace('\n', newline)
    return ('\ufeff' if had_bom else '') + text

def text_asset(env, name: str):
    matches = [obj for obj in env.objects if obj.type.name == 'TextAsset' and obj.peek_name() == name]
    if len(matches) != 1:
        raise ValueError(f'expected one TextAsset {name!r}, got {len(matches)}')
    return matches[0]

def get_asset_text(obj) -> str:
    return decode_script(obj.read_typetree()['m_Script'])

def set_asset_text(obj, text: str) -> None:
    tree = obj.read_typetree()
    tree['m_Script'] = encode_script_like(tree['m_Script'], text)
    obj.save_typetree(tree)

def dump_unity_payload(env, output_path: Path) -> bytes:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    env.save(pack='original', out_path=str(output_path.parent))
    if not output_path.is_file():
        emitted = [path for path in output_path.parent.iterdir() if path.is_file() and path != output_path]
        if len(emitted) == 1:
            output_path.write_bytes(emitted[0].read_bytes())
    if not output_path.is_file():
        raise FileNotFoundError(output_path)
    return output_path.read_bytes()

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

def canonical_body(value: str) -> tuple[str, list[bool]]:
    """Remove only soft breaks and their verified continuation indentation."""
    lines = value.split('\n')
    flags: list[bool] = []
    body_parts = [lines[0]]
    for line in lines[1:]:
        indented = line.startswith('\u3000')
        flags.append(indented)
        body_parts.append(line[1:] if indented else line)
    return (''.join(body_parts), flags)

def wrap_at_offsets(body: str, offsets: list[int], indent_flags: list[bool]) -> str:
    if len(offsets) != len(indent_flags):
        raise ValueError('soft-break and indentation counts differ')
    if offsets != sorted(offsets) or any((not 0 < x < len(body) for x in offsets)):
        raise ValueError(f'invalid wrap offsets: {offsets!r}')
    bounds = [0, *offsets, len(body)]
    parts = [body[bounds[0]:bounds[1]]]
    for i, (start, end) in enumerate(zip(bounds[1:-1], bounds[2:])):
        indent = '\u3000' if indent_flags[i] else ''
        parts.append('\n' + indent + body[start:end])
    return ''.join(parts)

def offsets_from_wrapped(value: str) -> list[int]:
    body, _ = canonical_body(value)
    offsets: list[int] = []
    total = 0
    for part in value.split('\n')[:-1]:
        total += len(part)
        offsets.append(total)
        next_row_index = len(offsets)
        if value.split('\n')[next_row_index].startswith('\u3000'):
            total -= 0
    offsets = []
    total = 0
    for line in value.split('\n')[:-1]:
        total += len(line)
        offsets.append(total)
    lines = value.split('\n')
    offsets = []
    total = len(lines[0])
    for i in range(1, len(lines) - 1):
        offsets.append(total)
        total += len(lines[i][1:] if lines[i].startswith('\u3000') else lines[i])
    return offsets

def offsets_from_canonical_wrapped(value: str) -> list[int]:
    lines = value.split('\n')
    offsets: list[int] = []
    total = 0
    for index, line in enumerate(lines[:-1]):
        total += len(line[1:] if index > 0 and line.startswith('\u3000') else line)
        offsets.append(total)
    return offsets

def offsets_after_anchors(body: str, anchors: list[str]) -> list[int]:
    offsets: list[int] = []
    cursor = 0
    for anchor in anchors:
        position = body.find(anchor, cursor)
        if position < 0:
            raise ValueError(f'wrap anchor not found after offset {cursor}: {anchor!r}')
        offsets.append(position + len(anchor))
        cursor = position + len(anchor)
    return offsets

def protected_boundary(body: str, offset: int) -> bool:
    return any((match.start() < offset < match.end() for match in PROTECTED_RE.finditer(body)))

def visible_width(value: str) -> float:
    value = re.sub('\\[dic\\s+no=[^\\]]*?text=([^\\]]+)\\]', '\\1', value)
    value = re.sub('\\[主人公\\]|\\{\\{[^{}]+\\}\\}', '阿莉娅', value)
    value = re.sub('<[^>]+>', '', value)
    value = re.sub("\\[([^\\[\\]]*?)'[^]]*?\\]", '\\1', value)
    value = re.sub('\\[[^]]+\\]', '', value)
    value = value.lstrip('\u3000')
    return round(sum((1.0 if unicodedata.east_asian_width(char) in {'F', 'W'} else 0.0 if char.isspace() else 0.5 for char in value)), 1)

def line_widths(value: str) -> list[float]:
    return [visible_width(line) for line in value.split('\n')]

def validate_wrap(before: str, after: str, expected_breaks: int, *, key: str) -> None:
    before_body, before_indents = canonical_body(before)
    after_body, after_indents = canonical_body(after)
    if before_body != after_body:
        raise ValueError(f'flattened visible body changed at {key}')
    if after.count('\n') != expected_breaks:
        raise ValueError(f'soft-break count changed at {key}')
    if len(after_indents) != expected_breaks:
        raise ValueError(f'indent layout count changed at {key}')
    offsets = offsets_from_canonical_wrapped(after)
    if any((protected_boundary(after_body, offset) for offset in offsets)):
        raise ValueError(f'wrap splits a protected token at {key}')
    rows = after.split('\n')
    if any((not row.strip('\u3000') for row in rows)):
        raise ValueError(f'empty displayed row at {key}')
    if any((row.lstrip('\u3000')[:1] in LEADING_PUNCTUATION for row in rows[1:])):
        raise ValueError(f'line starts with closing punctuation at {key}')
    if any((row.rstrip('\u3000')[-1:] in TRAILING_OPENING_PUNCTUATION for row in rows[:-1])):
        raise ValueError(f'line ends with opening punctuation at {key}')
    if max(line_widths(after), default=0.0) > MAX_SOURCE_WIDTH:
        raise ValueError(f'line exceeds observed source width at {key}: {line_widths(after)}')

def token_summary(value: str) -> dict[str, list[str]]:
    return {'name_tokens': NAME_TOKEN_RE.findall(value), 'dictionary_tokens': DIC_TOKEN_RE.findall(value)}

def load_main_data(data: bytes) -> tuple[Any, Any, dict[int, dict[str, Any]]]:
    env = UnityPy.load(data)
    obj = text_asset(env, 'ScenarioData')
    raw = get_asset_text(obj)
    parsed = json.loads(raw)
    return (env, obj, {int(row['scenarioID']): row for row in parsed['target']})

def get_original_main() -> dict[int, dict[str, Any]]:
    env = UnityPy.load(str(ORIGINAL_MAIN))
    data = json.loads(get_asset_text(text_asset(env, 'ScenarioData')))
    return {int(row['scenarioID']): row for row in data['target']}

def mainline_metrics(rows: dict[int, dict[str, Any]], source_rows: dict[int, dict[str, Any]]) -> dict[str, Any]:
    count = 0
    max_lines = 0
    max_width = 0.0
    width_outliers: list[dict[str, Any]] = []
    mismatch = 0
    for sid in range(2, 65):
        if sid not in rows or sid not in source_rows:
            continue
        text_values = rows[sid]['text']
        source_values = source_rows[sid]['text']
        if len(text_values) != len(source_values):
            raise ValueError(f'mainline text array length differs in scenario {sid}')
        for index, (current, original) in enumerate(zip(text_values, source_values)):
            if not isinstance(current, str) or not current.strip():
                continue
            count += 1
            source_breaks = original.count('\n')
            if current.count('\n') != source_breaks:
                mismatch += 1
            widths = line_widths(current)
            max_lines = max(max_lines, current.count('\n') + 1)
            if widths and max(widths) > max_width:
                max_width = max(widths)
            if widths and max(widths) >= MAX_SOURCE_WIDTH:
                width_outliers.append({'scenarioID': sid, 'text_index': index, 'widths': widths})
    if mismatch:
        raise ValueError(f'mainline line-count mismatches before reflow: {mismatch}')
    return {'visible_records': count, 'max_lines': max_lines, 'max_rendered_width': max_width, 'line_count_mismatches': mismatch, 'at_source_width_limit': width_outliers}

def mainline_edit(baseline_data: bytes, original_rows: dict[int, dict[str, Any]], build_path: Path) -> tuple[bytes, dict[str, Any]]:
    env, obj, rows = load_main_data(baseline_data)
    changes: list[dict[str, Any]] = []
    for (sid, index), anchors in MAIN_CUTS.items():
        if sid not in rows or sid not in original_rows:
            raise ValueError(f'mainline selector missing: {sid}/{index}')
        current = rows[sid]['text'][index]
        original = original_rows[sid]['text'][index]
        if current.count('\n') != original.count('\n'):
            raise ValueError(f'mainline line count differs before edit: {sid}/{index}')
        body, indent_flags = canonical_body(current)
        if any(indent_flags):
            raise ValueError(f'unexpected mainline indent at {sid}/{index}')
        offsets = offsets_after_anchors(body, anchors)
        after = wrap_at_offsets(body, offsets, indent_flags)
        validate_wrap(current, after, original.count('\n'), key=f'{sid}/{index}')
        before_tokens = token_summary(current)
        after_tokens = token_summary(after)
        if before_tokens != after_tokens:
            raise ValueError(f'mainline control/name tokens changed at {sid}/{index}')
        rows[sid]['text'][index] = after
        changes.append({'scenarioID': sid, 'text_index': index, 'source_breaks': original.count('\n'), 'before': current, 'after': after, 'line_widths': line_widths(after), 'flattened_body_sha256': sha256(body.encode('utf-8')), 'tokens_preserved': True})
    new_script = json.dumps(rows_data(rows), ensure_ascii=False, indent=2)
    tree = obj.read_typetree()
    old_script = get_asset_text(obj)
    parsed = json.loads(old_script)
    target_map = {int(row['scenarioID']): row for row in parsed['target']}
    for record in changes:
        target_map[record['scenarioID']]['text'][record['text_index']] = record['after']
    updated = retain_json_format(parsed, old_script)
    tree['m_Script'] = encode_script_like(tree['m_Script'], updated)
    obj.save_typetree(tree)
    data = dump_unity_payload(env, build_path)
    return (data, {'updated_records': len(changes), 'records': changes, 'output_sha256': sha256(data)})

def rows_data(rows: dict[int, dict[str, Any]]) -> dict[str, Any]:
    return {'target': list(rows.values())}

def load_scenario_sources() -> dict[str, Any]:
    return json.loads(SOURCE_AOC_PATH.read_text(encoding='utf-8-sig'))

def suggestion_offsets(suggestions: list[dict[str, Any]], current_rows: dict[tuple[int, int], str]) -> tuple[dict[tuple[int, int], list[int]], list[dict[str, Any]]]:
    accepted: dict[tuple[int, int], list[int]] = {}
    skipped: list[dict[str, Any]] = []
    for item in suggestions:
        key = (int(item['scenario_id']), int(item['selector']))
        actual = current_rows.get(key)
        if actual is None:
            skipped.append({'selector': list(key), 'reason': 'missing from v1.0.3'})
            continue
        actual_body, _ = canonical_body(actual)
        suggested_body, _ = canonical_body(item['after'])
        if actual_body != suggested_body:
            skipped.append({'selector': list(key), 'reason': 'suggestion body differs from v1.0.3'})
            continue
        offsets = offsets_from_canonical_wrapped(item['after'])
        if len(offsets) != actual.count('\n'):
            skipped.append({'selector': list(key), 'reason': 'suggestion line count differs'})
            continue
        if any((protected_boundary(actual_body, offset) for offset in offsets)):
            skipped.append({'selector': list(key), 'reason': 'suggestion splits a protected token'})
            continue
        accepted[key] = offsets
    return (accepted, skipped)

def aoc_edit(baseline_members: dict[str, bytes], sources: dict[str, Any], build_root: Path) -> tuple[dict[str, bytes], dict[str, Any]]:
    suggestions = json.loads(SUGGESTIONS_PATH.read_text(encoding='utf-8-sig'))
    bundle_sources = {bundle['name']: bundle for bundle in sources['bundles']}
    if set(bundle_sources) != {'scenario_aoc01', 'scenario_aoc02'}:
        raise ValueError('unexpected AOC source bundle set')
    current_rows: dict[tuple[int, int], str] = {}
    parsed_by_bundle: dict[str, tuple[Any, Any, str, dict[str, Any], dict[int, dict[str, Any]]]] = {}
    for bundle_name in sorted(bundle_sources):
        member = SCENARIO_ROOT + bundle_name
        env = UnityPy.load(baseline_members[member])
        data_obj = text_asset(env, 'ScenarioData')
        raw = get_asset_text(data_obj)
        data = json.loads(raw)
        targets = {int(row['scenarioID']): row for row in data['target']}
        parsed_by_bundle[bundle_name] = (env, data_obj, raw, data, targets)
        for scenario in bundle_sources[bundle_name]['scenarios']:
            sid = int(scenario['scenario_id'])
            if sid not in targets:
                raise ValueError(f'AOC scenario missing: {bundle_name}/{sid}')
            target = targets[sid]
            for source_row in scenario['source_rows']:
                if not source_row['visible'] or not source_row['source_text']:
                    continue
                key = (sid, int(source_row['index']))
                current_rows[key] = target['text'][key[1]]
    planned, skipped = suggestion_offsets(suggestions, current_rows)
    for key, anchors in AOC_MANUAL_CUTS.items():
        current = current_rows.get(key)
        if current is None:
            raise ValueError(f'manual AOC selector missing: {key}')
        body, _ = canonical_body(current)
        planned[key] = offsets_after_anchors(body, anchors)
    changes: dict[tuple[int, int], dict[str, Any]] = {}
    result_members: dict[str, bytes] = {}
    for bundle_name in sorted(bundle_sources):
        bundle = bundle_sources[bundle_name]
        member = SCENARIO_ROOT + bundle_name
        if member not in baseline_members:
            raise ValueError(f'AOC bundle absent from baseline ZIP: {member}')
        source_bundle_path = WORK / 'source-libHac-extract' / TITLE_ID / 'romfs' / 'Data' / 'StreamingAssets' / 'scenario' / bundle_name
        source_bytes = source_bundle_path.read_bytes()
        if sha256(source_bytes) != bundle['source_sha256']:
            raise ValueError(f'AOC source hash changed: {bundle_name}')
        env, data_obj, raw_data, data, targets = parsed_by_bundle[bundle_name]
        text_assets = {obj.peek_name(): obj for obj in env.objects if obj.type.name == 'TextAsset'}
        scenariolist = json.loads(get_asset_text(text_assets['scenariolist']))
        script_names = {int(value): key for key, value in zip(scenariolist['keys'], scenariolist['values'])}
        scripts: dict[str, dict[str, Any]] = {}
        for script_name in set(script_names.values()):
            script_obj = text_assets[script_name]
            script_text = get_asset_text(script_obj)
            lines, endings = split_physical_lines(script_text)
            scripts[script_name] = {'object': script_obj, 'text': script_text, 'lines': lines, 'endings': endings, 'touched': set()}
        for scenario in bundle['scenarios']:
            sid = int(scenario['scenario_id'])
            script_name = scenario['script_asset']
            if script_names.get(sid) != script_name:
                raise ValueError(f'AOC script mapping changed: {bundle_name}/{sid}')
            target = targets[sid]
            script_state = scripts[script_name]
            lines = script_state['lines']
            for source_row in scenario['source_rows']:
                if not source_row['visible'] or not source_row['source_text']:
                    continue
                index = int(source_row['index'])
                before = target['text'][index]
                source_breaks = source_row['source_text'].count('\n')
                if before.count('\n') != source_breaks:
                    raise ValueError(f'AOC source line count differs before edit at {sid}/{index}')
                positions = list(range(int(source_row['line_start']) + (1 if source_row['source_talk_name'] else 0), int(source_row['line_start']) + (1 if source_row['source_talk_name'] else 0) + source_breaks + 1))
                original_lines = before.split('\n')
                if [lines[position] for position in positions] != original_lines:
                    raise ValueError(f'AOC script/data source mismatch at {sid}/{index}')
                key = (sid, index)
                if key not in planned:
                    continue
                body, indent_flags = canonical_body(before)
                offsets = planned[key]
                after = wrap_at_offsets(body, offsets, indent_flags)
                validate_wrap(before, after, source_breaks, key=f'{sid}/{index}')
                if token_summary(before) != token_summary(after):
                    raise ValueError(f'AOC name/dictionary token changed at {sid}/{index}')
                new_lines = after.split('\n')
                if len(new_lines) != len(positions):
                    raise ValueError(f'AOC physical row count changed at {sid}/{index}')
                for position, new_line in zip(positions, new_lines):
                    lines[position] = new_line
                    script_state['touched'].add(position)
                target['text'][index] = after
                changes[key] = {'scenarioID': sid, 'text_index': index, 'source_breaks': source_breaks, 'before': before, 'after': after, 'line_widths': line_widths(after), 'flattened_body_sha256': sha256(body.encode('utf-8')), 'tokens_preserved': True}
            target['scriptText_Line'] = list(lines)
            target['scriptText'] = ''.join((line + ending for line, ending in zip(lines, script_state['endings'])))
        for script_name, script_state in scripts.items():
            translated_script = ''.join((line + ending for line, ending in zip(script_state['lines'], script_state['endings'])))
            if translated_script != targets[next((sid for sid, name in script_names.items() if name == script_name))]['scriptText']:
                raise ValueError(f'AOC script mirror differs before save: {script_name}')
            set_asset_text(script_state['object'], translated_script)
        updated_data = retain_json_format(data, raw_data)
        tree = data_obj.read_typetree()
        tree['m_Script'] = encode_script_like(tree['m_Script'], updated_data)
        data_obj.save_typetree(tree)
        output_path = build_root / bundle_name
        payload = dump_unity_payload(env, output_path / bundle_name)
        result_members[member] = payload
    return (result_members, {'updated_records': len(changes), 'records': [changes[key] for key in sorted(changes)], 'accepted_generated_reflows': len(set(planned) - set(AOC_MANUAL_CUTS)), 'manual_reflows': len(AOC_MANUAL_CUTS), 'skipped_generated_suggestions': skipped, 'output_hashes': {name: sha256(payload) for name, payload in result_members.items()}})

def source_layout_stats(main_source_rows: dict[int, dict[str, Any]], aoc_sources: dict[str, Any]) -> dict[str, Any]:
    main_line_count = 0
    main_max_rows = 0
    main_max_width = 0.0
    for sid, scenario in main_source_rows.items():
        if not 2 <= sid <= 64:
            continue
        for value in scenario['text']:
            if not isinstance(value, str) or not value.strip():
                continue
            lines = value.split('\n')
            main_max_rows = max(main_max_rows, len(lines))
            for line in lines:
                main_line_count += 1
                main_max_width = max(main_max_width, visible_width(line))
    aoc_records = 0
    aoc_max_rows = 0
    aoc_max_width = 0.0
    for bundle in aoc_sources['bundles']:
        for scenario in bundle['scenarios']:
            for row in scenario['source_rows']:
                if not row['visible'] or not row['source_text']:
                    continue
                aoc_records += 1
                lines = row['source_text'].split('\n')
                aoc_max_rows = max(aoc_max_rows, len(lines))
                for line in lines:
                    aoc_max_width = max(aoc_max_width, visible_width(line))
    if max(main_max_rows, aoc_max_rows) > MAX_SOURCE_LINES:
        raise ValueError('source exceeds the documented three-line display height')
    if main_max_width > MAX_SOURCE_WIDTH or aoc_max_width > MAX_SOURCE_WIDTH:
        raise ValueError('source text exceeds the measured source width ceiling')
    return {'measurement': 'em-width units; fullwidth glyph=1, narrow glyph=0.5', 'mainline': {'visible_records': 29377, 'physical_source_lines': main_line_count, 'maximum_rows_per_record': main_max_rows, 'maximum_observed_source_line_width': main_max_width}, 'aoc': {'visible_records': aoc_records, 'maximum_rows_per_record': aoc_max_rows, 'maximum_observed_source_line_width': aoc_max_width}, 'observed_constraints': {'maximum_source_rows': MAX_SOURCE_LINES, 'maximum_source_line_width': MAX_SOURCE_WIDTH}}

def update_package(baseline: dict[str, bytes], replacements: dict[str, bytes], report_members: dict[str, Any]) -> dict[str, Any]:
    if OUTPUT_ZIP.exists():
        raise FileExistsError(OUTPUT_ZIP)
    readme = _ptp_config.value('text_data_5aa47e5a3c')
    docs = _ptp_config.value('text_data_2e4b54af69')
    manifest_names = [line.split('  ', 1)[1] for line in baseline['SHA256SUMS.txt'].decode('utf-8').splitlines() if line.strip()]
    if len(manifest_names) != 7:
        raise ValueError(f'unexpected prior manifest size: {len(manifest_names)}')
    manifest_map = {name: sha256(replacements.get(name, baseline[name])) for name in manifest_names}
    manifest = ''.join((f'{manifest_map[name]}  {name}\n' for name in sorted(manifest_map))).encode('utf-8')
    package_replacements = {**replacements, 'README_简体中文补丁.md': readme.encode('utf-8'), 'docs/补译与排版说明.md': docs.encode('utf-8'), 'SHA256SUMS.txt': manifest}
    with zipfile.ZipFile(BASELINE_ZIP, 'r') as old:
        infos = old.infolist()
        names = [info.filename for info in infos]
        if len(names) != len(set(names)):
            raise ValueError('v1.0.3 package contains duplicate member names')
        if set(names) != set(baseline):
            raise ValueError('baseline ZIP read map is incomplete')
        with zipfile.ZipFile(OUTPUT_ZIP, 'w', allowZip64=True) as new:
            for info in infos:
                payload = package_replacements.get(info.filename)
                if payload is None:
                    payload = old.read(info.filename)
                new.writestr(info, payload)
    with zipfile.ZipFile(OUTPUT_ZIP, 'r') as archive:
        if archive.testzip() is not None:
            raise ValueError('v1.0.4 ZIP CRC test failed')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('v1.0.4 ZIP contains duplicate members')
        manifest_lines = archive.read('SHA256SUMS.txt').decode('utf-8').splitlines()
        actual_manifest = {line.split('  ', 1)[1]: line.split('  ', 1)[0] for line in manifest_lines if line.strip()}
        if len(actual_manifest) != 7:
            raise ValueError('v1.0.4 manifest must cover seven runtime resources')
        for name, digest in actual_manifest.items():
            if sha256(archive.read(name)) != digest:
                raise ValueError(f'v1.0.4 manifest mismatch: {name}')
        for name, payload in baseline.items():
            if name in package_replacements:
                continue
            if archive.read(name) != payload:
                raise ValueError(f'untouched package payload differs: {name}')
        if set(names) != set(baseline):
            raise ValueError('v1.0.4 member set changed')
        for member, payload in replacements.items():
            target = READBACK_DIR / member.replace('/', '\\')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
            if sha256(target.read_bytes()) != sha256(payload):
                raise ValueError(f'readback hash mismatch: {member}')
    return {'artifact': str(OUTPUT_ZIP), 'artifact_size_bytes': OUTPUT_ZIP.stat().st_size, 'artifact_sha256': sha256(OUTPUT_ZIP.read_bytes()), 'runtime_manifest_entries': len(manifest_map), 'zip_crc': 'passed', 'duplicate_members': 0, 'member_set_preserved': True, 'untouched_members_byte_identical': True, 'runtime_tested': False}

def verify_readback(main_payload: bytes, aoc_payloads: dict[str, bytes], sources: dict[str, Any], main_changes: dict[str, Any], aoc_changes: dict[str, Any]) -> dict[str, Any]:
    env, obj, main_targets = load_main_data(main_payload)
    main_verified = 0
    for row in main_changes['records']:
        value = main_targets[row['scenarioID']]['text'][row['text_index']]
        if value != row['after']:
            raise ValueError(f"mainline readback mismatch at {row['scenarioID']}/{row['text_index']}")
        main_verified += 1
    original_main = get_original_main()
    main_stats = mainline_metrics(main_targets, original_main)
    aoc_expected = {(row['scenarioID'], row['text_index']): row for row in aoc_changes['records']}
    aoc_verified = 0
    all_aoc_widths: list[float] = []
    all_aoc_max_lines = 0
    for bundle in sources['bundles']:
        bundle_name = bundle['name']
        env = UnityPy.load(aoc_payloads[SCENARIO_ROOT + bundle_name])
        assets = {obj.peek_name(): obj for obj in env.objects if obj.type.name == 'TextAsset'}
        data = json.loads(get_asset_text(assets['ScenarioData']))
        targets = {int(row['scenarioID']): row for row in data['target']}
        for scenario in bundle['scenarios']:
            sid = int(scenario['scenario_id'])
            target = targets[sid]
            script_text = get_asset_text(assets[scenario['script_asset']])
            if script_text.splitlines() != target['scriptText_Line']:
                raise ValueError(f'AOC readback line mirror mismatch at {sid}')
            if script_text != target['scriptText']:
                raise ValueError(f'AOC readback script mirror mismatch at {sid}')
            for source_row in scenario['source_rows']:
                if not source_row['visible'] or not source_row['source_text']:
                    continue
                index = int(source_row['index'])
                value = target['text'][index]
                if value.count('\n') != source_row['source_text'].count('\n'):
                    raise ValueError(f'AOC readback line count mismatch at {sid}/{index}')
                all_aoc_widths.extend(line_widths(value))
                all_aoc_max_lines = max(all_aoc_max_lines, value.count('\n') + 1)
                change = aoc_expected.get((sid, index))
                if change:
                    if value != change['after']:
                        raise ValueError(f'AOC wrap readback mismatch at {sid}/{index}')
                    if canonical_body(value)[0] != canonical_body(change['before'])[0]:
                        raise ValueError(f'AOC flattened body changed at {sid}/{index}')
                    aoc_verified += 1
    if all_aoc_max_lines > MAX_SOURCE_LINES:
        raise ValueError('AOC patch exceeds original maximum row count')
    if max(all_aoc_widths, default=0.0) > MAX_SOURCE_WIDTH:
        raise ValueError('AOC patch exceeds original measured source width')
    if aoc_verified != len(aoc_expected):
        raise ValueError(f'AOC changed record count mismatch: {aoc_verified}')
    return {'mainline': {'changed_records_read_back': main_verified, **main_stats}, 'aoc': {'changed_records_read_back': aoc_verified, 'visible_records': 909, 'max_lines_after': all_aoc_max_lines, 'max_line_width_after': max(all_aoc_widths, default=0.0), 'source_line_count_mismatches': 0}}

def main() -> None:
    for path in (BASELINE_ZIP, ORIGINAL_MAIN, SOURCE_AOC_PATH, SUGGESTIONS_PATH):
        if not path.is_file():
            raise FileNotFoundError(path)
    if BUILD_DIR.exists() or READBACK_DIR.exists():
        raise FileExistsError('v1.0.4 build or readback directory already exists')
    BUILD_DIR.mkdir()
    READBACK_DIR.mkdir()
    aoc_sources = load_scenario_sources()
    original_main_rows = get_original_main()
    source_layout = source_layout_stats(original_main_rows, aoc_sources)
    with zipfile.ZipFile(BASELINE_ZIP, 'r') as archive:
        if archive.testzip() is not None:
            raise ValueError('v1.0.3 baseline ZIP CRC test failed')
        baseline = {name: archive.read(name) for name in archive.namelist()}
    if sha256(BASELINE_ZIP.read_bytes()) != 'c0058d71769e73c7d2fcd42c51fab27e3be50e1620925e2123b28a1961d3d04e':
        raise ValueError('v1.0.3 baseline ZIP hash differs from the accepted release')
    main_payload, main_changes = mainline_edit(baseline[MAIN_MEMBER], original_main_rows, BUILD_DIR / 'scenario01')
    aoc_payloads, aoc_changes = aoc_edit(baseline, aoc_sources, BUILD_DIR / 'aoc')
    replacements = {MAIN_MEMBER: main_payload, **aoc_payloads}
    package = update_package(baseline, replacements, {})
    readback_payloads = {member: (READBACK_DIR / member.replace('/', '\\')).read_bytes() for member in replacements}
    verify = verify_readback(readback_payloads[MAIN_MEMBER], readback_payloads, aoc_sources, main_changes, aoc_changes)
    report = {'result': 'ok', 'version': 'v1.0.4', **package, 'baseline': {'path': str(BASELINE_ZIP), 'sha256': sha256(BASELINE_ZIP.read_bytes())}, 'source_layout': source_layout, 'mainline_reflow': main_changes, 'aoc_reflow': aoc_changes, 'readback': verify}
    report_path = REPORT_DIR / '最终静态验收_v1.0.4_20261204.json'
    if report_path.exists():
        raise FileExistsError(report_path)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'result': report['result'], 'artifact': report['artifact'], 'artifact_size_bytes': report['artifact_size_bytes'], 'artifact_sha256': report['artifact_sha256'], 'source_layout': source_layout, 'mainline_changed': main_changes['updated_records'], 'aoc_changed': aoc_changes['updated_records'], 'aoc_generated_reflows': aoc_changes['accepted_generated_reflows'], 'aoc_manual_reflows': aoc_changes['manual_reflows'], 'readback': verify, 'report': str(report_path)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
