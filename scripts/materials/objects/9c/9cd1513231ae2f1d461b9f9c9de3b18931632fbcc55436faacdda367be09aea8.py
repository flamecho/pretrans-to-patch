"""Validate replay wraps against native geometry and repair known word splits."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import json
import re
from pathlib import Path
import plan_story_soft_wraps_20261204 as story
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
INPUT = AUDIT / 'replay_translation_proposals_wrapreviewed_20261204.json'
OUTPUT = AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r2.json'
REPORT = AUDIT / 'replay_wrap_geometry_review_20261204.json'
CUTS = _ptp_config.value('cuts_2af630e83b')

def main():
    document = story.read_json(INPUT)
    original = story.read_json(AUDIT / 'replay_translation_proposals.json')
    geometry_path = WORK / 'plain/config_psb/kaifukuro.json'
    geometry = story.read_json(geometry_path)
    width = geometry['coord']['text']['w']
    height = geometry['coord']['text']['h']
    size = geometry['font_info']
    metrics = story.Metrics()
    all_reports = []
    overflow = []
    original_by_location = {x['location']: x for x in original['items']}
    changed = []
    for item in document['items']:
        baseline = original_by_location[item['location']]
        if item['surface'] != 'replay_summary_synopsis':
            if item != baseline:
                raise ValueError(f"Out-of-scope title changed: {item['location']}")
            continue
        index = int(re.search('data\\[(\\d+)\\]', item['location'])[1])
        source_lines = item['source'].split('\n')
        indents = [re.match('^[ \\t]*', x)[0] for x in source_lines]
        if index in CUTS:
            lines = CUTS[index]
            if len(lines) != len(source_lines):
                raise ValueError(f'Source line count mismatch: data[{index}]')
            if ''.join(lines) != item['target_unwrapped']:
                raise ValueError(f'Wording changed: data[{index}]')
            item['target'] = '\n'.join((indent + line for indent, line in zip(indents, lines)))
        target_lines = item['target'].split('\n')
        if len(source_lines) != len(target_lines):
            raise ValueError(f'Line count mismatch: data[{index}]')
        content_lines = []
        for indent, line in zip(indents, target_lines):
            if not line.startswith(indent):
                raise ValueError(f'Source indentation changed: data[{index}]')
            content_lines.append(line[len(indent):])
        if ''.join(content_lines) != baseline['target_unwrapped']:
            raise ValueError(f'Flattened body differs from original: data[{index}]')
        widths = [round(metrics.width(line) * size / 16, 5) for line in content_lines]
        if max(widths) > width + 1e-06:
            overflow.append({'index': index, 'lines': content_lines, 'widths': widths})
        unexpected = [k for k in item if k != 'target' and item[k] != baseline.get(k)]
        if unexpected:
            raise ValueError(f'Non-layout field changed: {index}: {unexpected}')
        if item['target'] != baseline['target']:
            changed.append(index)
        all_reports.append({'index': index, 'source_rows': len(source_lines), 'target_rows': len(content_lines), 'lines': content_lines, 'widths': widths})
    if overflow:
        raise ValueError(f'Replay proposal has {len(overflow)} overflow rows: {overflow[:4]}')
    OUTPUT.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'status': 'STATIC_GEOMETRY_PASS_SEMANTIC_REVIEW_REMAINS', 'date': '2026-12-04', 'proposal': str(OUTPUT), 'proposal_sha256': story.sha(OUTPUT), 'input_sha256': story.sha(INPUT), 'source_geometry_sha256': story.sha(geometry_path), 'width': width, 'height': height, 'font_info': size, 'synopses': len(all_reports), 'changed_vs_original': len(changed), 'changed_data_indices': changed, 'geometry_overflows': 0, 'body_changes': 0, 'non_layout_field_changes': 0, 'source_row_count_changes': 0, 'source_indentation_changes': 0, 'limits': ['按最终字体生成器advance计算，未计入原生Console未反查出的内部留白/禁则行为。', '原行数约束下部分条目仍需在宽度允许后复核短语依存；静态不溢出不等于语义审校完成。', '运行时未测试；未改写游戏资源。'], 'runtime_tested': False, 'items': all_reports}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('items', 'limits')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
