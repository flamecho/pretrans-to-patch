from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import itertools
import json
import re
import unicodedata
from pathlib import Path
ROOT = Path(_ptp_config.value('input_804714061b'))
SOURCE_PATH = ROOT / 'aoc_translation_sources_20261204.json'
BASE_OVERLAY = ROOT / 'aoc_translation_overlay_20261204.json'
FRAGMENTS = sorted(ROOT.glob('aoc_translation_entries_*_20261204.json'))
OUTPUT_PATH = ROOT / 'aoc_translation_wrap_suggestions_20261204.json'
REPORT_PATH = ROOT / 'aoc_translation_wrap_suggestions_20261204.txt'
QUOTE_TAIL = '」』”’）】〕］｝〉》'
PUNCTUATION = '，,。；;：:！？!?、—–'

def width(value: str) -> float:
    value = re.sub('\\{\\{[^{}]+\\}\\}', '名', value)
    value = value.replace('[主人公]', '名')
    return sum((2.0 if unicodedata.east_asian_width(char) in {'F', 'W'} else 1.0 if not char.isspace() else 0.0 for char in value))

def punct_class(value: str, position: int) -> float:
    char = value[position - 1]
    if char in '。！？!?；;':
        return 0.0
    if char in '，,：:':
        return 0.1
    if char in '、':
        return 0.8
    return 0.5

def split_after(value: str, position: int) -> int:
    while position < len(value) and value[position] in QUOTE_TAIL:
        position += 1
    return position

def choose_cuts(value: str, count: int) -> list[int] | None:
    candidates = set()
    for i, char in enumerate(value, start=1):
        if char in PUNCTUATION:
            position = split_after(value, i)
            if 0 < position < len(value):
                candidates.add(position)
    candidates = sorted(candidates)
    if len(candidates) < count:
        return None
    total_width = width(value)
    ideal = total_width / (count + 1)
    best = None
    for selected in itertools.combinations(candidates, count):
        bounds = (0, *selected, len(value))
        lengths = [width(value[a:b]) for a, b in zip(bounds, bounds[1:])]
        if min(lengths) <= 0:
            continue
        balance = sum(((length - ideal) ** 2 for length in lengths))
        punctuation = sum((punct_class(value, cut) for cut in selected)) * ideal ** 2 * 0.02
        score = balance + punctuation
        if best is None or score < best[0]:
            best = (score, list(selected))
    return best[1] if best else None

def source_indents(text: str) -> list[str]:
    lines = text.split('\n')
    return ['\u3000' if line.startswith('\u3000') else '' for line in lines[1:]]

def main() -> None:
    source = json.loads(SOURCE_PATH.read_text(encoding='utf-8'))
    overlay = json.loads(BASE_OVERLAY.read_text(encoding='utf-8'))
    entries = {sid: dict(values) for sid, values in overlay['entries'].items()}
    for path in FRAGMENTS:
        fragment = json.loads(path.read_text(encoding='utf-8'))
        sid, values = next(iter(fragment.items()))
        entries.setdefault(sid, {}).update(values)
    replacements = []
    missing_candidates = []
    source_by_id = {}
    for bundle in source['bundles']:
        for scenario in bundle['scenarios']:
            source_by_id[str(scenario['scenario_id'])] = (bundle['name'], scenario)
    for sid, (bundle_name, scenario) in source_by_id.items():
        target_map = entries.get(sid, {})
        for row in scenario['source_rows']:
            key = str(row['index'])
            if not row['visible'] or key not in target_map:
                continue
            original = row['source_text']
            target = target_map[key]
            breaks = original.count('\n')
            if target.count('\n') == breaks:
                continue
            flat = re.sub('\\n\u3000?', '', target)
            cuts = choose_cuts(flat, breaks)
            if cuts is None:
                missing_candidates.append({'scenario_id': int(sid), 'selector': int(key), 'source_breaks': breaks, 'source_text': original, 'target_text': target})
                continue
            indents = source_indents(original)
            parts = []
            last = 0
            for i, cut in enumerate(cuts):
                parts.append(flat[last:cut])
                last = cut
                parts.append('\n' + indents[i])
            parts.append(flat[last:])
            wrapped = ''.join(parts)
            replacements.append({'scenario_id': int(sid), 'selector': int(key), 'source_breaks': breaks, 'source_text': original, 'before': target, 'after': wrapped, 'line_widths': [width(part.lstrip('\u3000')) for part in wrapped.split('\n')]})
    OUTPUT_PATH.write_text(json.dumps(replacements, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with REPORT_PATH.open('w', encoding='utf-8') as file:
        for item in replacements:
            file.write(f"[{item['scenario_id']}:{item['selector']}] widths={item['line_widths']}\n  JP: {item['source_text'].replace(chr(10), ' / ')}\n  ZH: {item['after'].replace(chr(10), ' / ')}\n")
        if missing_candidates:
            file.write('\nNO PUNCTUATION PLAN:\n')
            for item in missing_candidates:
                file.write(f"[{item['scenario_id']}:{item['selector']}] {item['source_text'].replace(chr(10), ' / ')} => {item['target_text'].replace(chr(10), ' / ')}\n")
    print(json.dumps({'wrap_replacements': len(replacements), 'without_punctuation_plan': len(missing_candidates), 'report': str(REPORT_PATH), 'overrides': str(OUTPUT_PATH)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
