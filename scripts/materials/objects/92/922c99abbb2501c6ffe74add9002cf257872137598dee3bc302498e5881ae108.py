from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import json
import re
from pathlib import Path
ROOT = Path(_ptp_config.value('input_2df0056653'))
SOURCE = ROOT / 'aoc_translation_sources_20261204.json'
OUTPUT = ROOT / 'aoc_comment_range_audit_20261204.json'

def main() -> None:
    data = json.loads(SOURCE.read_text(encoding='utf-8'))
    findings = []
    total_rows = 0
    total_visible = 0
    for bundle in data['bundles']:
        for scenario in bundle['scenarios']:
            lines = scenario['script_lines']
            comment_line = []
            in_comment = False
            for line in lines:
                line_is_comment = in_comment
                cursor = 0
                while cursor < len(line):
                    if in_comment:
                        end = line.find('*/', cursor)
                        if end < 0:
                            cursor = len(line)
                        else:
                            in_comment = False
                            cursor = end + 2
                    else:
                        start = line.find('/*', cursor)
                        if start < 0:
                            cursor = len(line)
                        else:
                            line_is_comment = True
                            in_comment = True
                            cursor = start + 2
                comment_line.append(line_is_comment)
            row_findings = []
            for row in scenario['source_rows']:
                total_rows += 1
                start, end = (row['line_start'], row['line_end'])
                flags = comment_line[start:end]
                entirely_comment = bool(flags) and all(flags)
                if row['visible'] and entirely_comment:
                    row_findings.append({'index': row['index'], 'was_visible': True, 'comment_only': True, 'source_text': row['source_text'], 'line_start': start, 'line_end': end})
                elif not row['visible'] and (not entirely_comment):
                    row_findings.append({'index': row['index'], 'was_visible': False, 'comment_only': False, 'source_text': row['source_text'], 'line_start': start, 'line_end': end})
                if row['visible'] and (not entirely_comment):
                    total_visible += 1
            findings.append({'bundle': bundle['name'], 'scenario_id': scenario['scenario_id'], 'script_asset': scenario['script_asset'], 'source_row_count': len(scenario['source_rows']), 'heuristic_visible_count': sum((bool(row['visible']) for row in scenario['source_rows'])), 'comment_only_count': sum((bool(comment_line[row['line_start']:row['line_end']]) and all(comment_line[row['line_start']:row['line_end']]) for row in scenario['source_rows'])), 'classification_issues': row_findings})
    result = {'source_sha256': data['bundles'][0]['source_sha256'], 'source_row_count': total_rows, 'non_comment_visible_count': total_visible, 'scenarios': findings}
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
