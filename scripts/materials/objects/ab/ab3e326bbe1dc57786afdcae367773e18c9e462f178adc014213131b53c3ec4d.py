from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import csv
import json
import re
from collections import Counter
from pathlib import Path
ROOT = Path(_ptp_config.value('input_1d5aaf4f38'))
SOURCE_PATH = ROOT / 'aoc_translation_sources_20261204.json'
BASE_OVERLAY = ROOT / 'aoc_translation_overlay_20261204.json'
WORKING_OVERLAY = ROOT / 'aoc_translation_overlay_qa_20261204.json'
QA_PATH = ROOT / 'aoc_translation_overlay_qa_20261204_report.json'
LEDGER_PATH = ROOT / 'aoc_translation_provenance_20261204.csv'
WRAP_SUGGESTIONS = ROOT / 'aoc_translation_wrap_suggestions_20261204.json'
MANUAL_WRAP_OVERRIDES = ROOT / 'aoc_translation_wrap_manual_20261204.json'
FRAGMENTS = sorted(ROOT.glob('aoc_translation_entries_*_20261204.json'))
NAME_TOKEN = '阿莉亚'
MACRO_RE = re.compile('\\[主人公\\]')
HIDDEN_TOKEN_RE = re.compile('\\{\\{[^{}]+\\}\\}')

def main() -> None:
    source = json.loads(SOURCE_PATH.read_text(encoding='utf-8'))
    overlay = json.loads(BASE_OVERLAY.read_text(encoding='utf-8'))
    entries: dict[str, dict[str, str]] = {sid: dict(values) for sid, values in overlay['entries'].items()}
    fragment_entries = []
    for path in FRAGMENTS:
        fragment = json.loads(path.read_text(encoding='utf-8'))
        if len(fragment) != 1:
            raise ValueError(f'translation fragment must contain one scenario: {path}')
        scenario_id, values = next(iter(fragment.items()))
        if not isinstance(values, dict):
            raise TypeError(f'translation map is not an object: {path}')
        fragment_entries.append((path, scenario_id, values))
        destination = entries.setdefault(scenario_id, {})
        duplicates = set(destination) & set(values)
        if duplicates:
            raise ValueError(f'duplicate translation selectors in {path}: {scenario_id}/{sorted(duplicates, key=int)}')
        destination.update(values)
    wrap_suggestions = json.loads(WRAP_SUGGESTIONS.read_text(encoding='utf-8'))
    for item in wrap_suggestions:
        entries[str(item['scenario_id'])][str(item['selector'])] = item['after']
    manual_wraps = json.loads(MANUAL_WRAP_OVERRIDES.read_text(encoding='utf-8'))
    for scenario_id, values in manual_wraps.items():
        entries[scenario_id].update(values)
    source_by_id = {}
    for bundle in source['bundles']:
        for scenario in bundle['scenarios']:
            source_by_id[str(scenario['scenario_id'])] = (bundle['name'], scenario)
    missing = []
    extra = []
    newline_mismatches = []
    macro_mismatches = []
    unknown_tokens = []
    japanese_residue = []
    translated_count = 0
    provenance_rows = []
    for scenario_id, (bundle_name, scenario) in source_by_id.items():
        expected = {str(row['index']): row for row in scenario['source_rows'] if row['visible'] and row['source_text']}
        translated = entries.get(scenario_id, {})
        for selector in sorted(expected.keys() - translated.keys(), key=int):
            missing.append({'bundle': bundle_name, 'scenario_id': int(scenario_id), 'selector': int(selector), 'source_text': expected[selector]['source_text']})
        for selector in sorted(translated.keys() - expected.keys(), key=int):
            extra.append({'scenario_id': int(scenario_id), 'selector': selector, 'translation': translated[selector]})
        for selector, row in expected.items():
            target = translated.get(selector)
            if target is None:
                continue
            translated_count += 1
            source_text = row['source_text']
            source_breaks = source_text.count('\n')
            target_breaks = target.count('\n')
            if source_breaks != target_breaks:
                newline_mismatches.append({'bundle': bundle_name, 'scenario_id': int(scenario_id), 'selector': int(selector), 'source_breaks': source_breaks, 'target_breaks': target_breaks, 'source_text': source_text, 'target_text': target})
            source_macros = Counter(MACRO_RE.findall(source_text))
            target_macros = Counter(MACRO_RE.findall(target))
            if source_macros != target_macros:
                macro_mismatches.append({'scenario_id': int(scenario_id), 'selector': int(selector), 'source_macros': dict(source_macros), 'target_macros': dict(target_macros), 'source_text': source_text, 'target_text': target})
            for token in HIDDEN_TOKEN_RE.findall(target):
                if token != NAME_TOKEN:
                    unknown_tokens.append({'scenario_id': int(scenario_id), 'selector': int(selector), 'token': token, 'target_text': target})
            provenance_rows.append([bundle_name, scenario['script_asset'], scenario['source_sha256'] if 'source_sha256' in scenario else scenario['source_script_sha256'], int(scenario_id), int(selector), row['source_text'], target, '已有草稿' if int(scenario_id) <= 1002 else '直接补译；译库候选已核对，无适用译文'])
    if not missing and (not extra):
        WORKING_OVERLAY.write_text(json.dumps(overlay | {'entries': entries}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with LEDGER_PATH.open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['bundle', 'script_asset', 'source_script_sha256', 'scenario_id', 'selector', 'japanese_source', 'chinese_translation', 'provenance'])
        writer.writerows(provenance_rows)
    report = {'source_sha256': source['bundles'][0]['source_sha256'], 'source_row_count': source['summary']['display_record_count'], 'visible_source_count': source['summary']['visible_nonempty_record_count'], 'nonvisible_metadata_count': source['summary']['nonvisible_metadata_record_count'], 'translation_fragment_count': len(FRAGMENTS), 'fragment_translation_count': sum((len(values) for _, _, values in fragment_entries)), 'automatic_wrap_count': len(wrap_suggestions), 'manual_wrap_count': sum((len(values) for values in manual_wraps.values())), 'total_merged_translation_count': translated_count, 'missing_count': len(missing), 'extra_selector_count': len(extra), 'newline_mismatch_count': len(newline_mismatches), 'dynamic_macro_mismatch_count': len(macro_mismatches), 'unknown_placeholder_count': len(unknown_tokens), 'speaker_names': overlay.get('speaker_names', {}), 'missing': missing, 'extra': extra, 'newline_mismatches': newline_mismatches, 'dynamic_macro_mismatches': macro_mismatches, 'unknown_placeholders': unknown_tokens}
    QA_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('source_row_count', 'visible_source_count', 'nonvisible_metadata_count', 'translation_fragment_count', 'fragment_translation_count', 'automatic_wrap_count', 'manual_wrap_count', 'total_merged_translation_count', 'missing_count', 'extra_selector_count', 'newline_mismatch_count', 'dynamic_macro_mismatch_count', 'unknown_placeholder_count')}, ensure_ascii=False, indent=2))
    if missing or extra or macro_mismatches or unknown_tokens:
        raise SystemExit(1)
if __name__ == '__main__':
    main()
