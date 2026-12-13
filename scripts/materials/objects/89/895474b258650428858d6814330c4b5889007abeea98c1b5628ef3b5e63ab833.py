"""Measure every translated message against the actual dialogue rectangle."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
import zipfile
import UnityPy
from build_kannagi_zh import tables, patch_script
from build_kannagi_repair import wrap, token_widths
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_32f5b11f7b')

def main():
    native = UnityPy.load(str(WORK / 'data.unity3d'))
    font, = [o.read_typetree() for o in native.objects if o.type.name == 'Font']
    hierarchy = json.loads((WORK / 'dialogue_hierarchy.json').read_text('utf-8'))
    body, panel, parent = [entry[2] for entry in hierarchy[:3]]
    maximum = parent['m_SizeDelta']['x'] + panel['m_SizeDelta']['x'] + body['m_SizeDelta']['x']
    height = parent['m_SizeDelta']['y'] * (panel['m_AnchorMax']['y'] - panel['m_AnchorMin']['y']) + panel['m_SizeDelta']['y']
    height = height * (body['m_AnchorMax']['y'] - body['m_AnchorMin']['y']) + body['m_SizeDelta']['y']
    advance = token_widths(font)
    db = tables(next((WORK / 'db').glob('*.sqlite')))
    env = UnityPy.load(str(WORK / 'script'))
    results = []
    histogram = Counter()
    old_histogram = Counter()
    longest = []
    five_character_histogram = Counter()
    five_character_stored_row_histogram = Counter()
    counts = Counter()
    longest = []
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        asset = obj.read()
        if asset.m_Name.startswith('test'):
            continue
        script = patch_script(asset.m_Script, db, counts, [], asset.m_Name)
        lines = script.splitlines()
        index = 0
        while index < len(lines):
            command = lines[index]
            index += 1
            if not command.strip().startswith('@talk'):
                continue
            start = index
            while index < len(lines) and (not lines[index].strip().startswith('@')):
                index += 1
            source = ''.join((line for line in lines[start:index] if line.strip() and (not line.strip().startswith((';', '*')))))
            if not source:
                continue
            rows = wrap(source, advance, maximum)
            old_histogram[len(rows)] += 1
            max_name_width = 5 * 28 * 52 / font['m_FontSize']
            expanded_width = lambda token: max_name_width if token == '<pf>' else advance(token)
            five_character_rows = wrap(source, expanded_width, maximum)
            five_character_histogram[len(five_character_rows)] += 1
            stored_row_count = sum((len(wrap(row, expanded_width, maximum)) for row in rows))
            five_character_stored_row_histogram[stored_row_count] += 1
            longest.append({'script': asset.m_Name, 'text': source, 'rendered_characters_at_default_name': len(source.replace('<pf>', '瑞希')), 'rows': len(rows), 'rows_with_five_character_name': len(five_character_rows)})
            size = 52
            while size > 1:
                scaled = lambda token: advance(token) * size / 52
                fitted = wrap(source, scaled, maximum)
                first = (font['m_Ascent'] - font['m_Descent']) * size / font['m_FontSize']
                baseline = font['m_LineSpacing'] * size / font['m_FontSize'] * 1.2999999523162842
                if first + (len(fitted) - 1) * baseline <= height + 1e-05:
                    break
                size -= 1
            if len(rows) > 3:
                histogram[size] += 1
                results.append({'script': asset.m_Name, 'line': start, 'source': source, 'old_rows_at_52': len(rows), 'estimated_font_size': size, 'rows_at_estimated_size': len(fitted), 'estimated_height': first + (len(fitted) - 1) * baseline})
    assert counts['dialogue'] == 36676
    results.sort(key=lambda row: (row['estimated_font_size'], -len(row['source'])))
    report = {'dialogue_count': counts['dialogue'], 'width': maximum, 'height': height, 'original_font_size': 52, 'original_row_histogram': dict(sorted(old_histogram.items())), 'five_character_name_row_histogram': dict(sorted(five_character_histogram.items())), 'five_character_name_messages_exceeding_three_lines': sum((n for rows, n in five_character_histogram.items() if rows > 3)), 'five_character_name_with_stored_breaks_row_histogram': dict(sorted(five_character_stored_row_histogram.items())), 'five_character_name_with_stored_breaks_messages_exceeding_three_lines': sum((n for rows, n in five_character_stored_row_histogram.items() if rows > 3)), 'messages_exceeding_three_lines': len(results), 'estimated_size_histogram_for_long_messages': dict(sorted(histogram.items())), 'estimated_minimum_font_size': min(histogram) if histogram else 52, 'method': 'Imported glyph advances and font ascent/descent/line-spacing; default player name 瑞希. Static estimate, not native BestFit execution.', 'runtime_tested': False, 'longest_messages': sorted(longest, key=lambda r: r['rendered_characters_at_default_name'], reverse=True)[:6], 'long_messages': results}
    (WORK / 'single_page_statistics.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('long_messages', 'longest_messages')}, ensure_ascii=False, indent=2))
    print('SMALLEST', json.dumps(results[:3], ensure_ascii=False))
if __name__ == '__main__':
    main()
